from __future__ import annotations

import hashlib
import json
import os
import tempfile
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

PHASE18_VERSION = "phase18_execution_interface_v1"
SIMULATION_ONLY = True
REAL_MONEY_EXECUTION_ALLOWED = False
AUTOMATIC_CHAMPION_PROMOTION_ALLOWED = False
LIVE_ORDER_SUBMISSION_ALLOWED = False
WALLET_INTEGRATION_ALLOWED = False

TERMINAL_STATES = {"FILLED", "PARTIALLY_FILLED", "REJECTED", "TIMED_OUT", "CANCELLED"}
ALLOWED_TRANSITIONS = {
    "ACKNOWLEDGED": {"EXECUTING", "CANCELLED"},
    "EXECUTING": {"FILLED", "PARTIALLY_FILLED", "REJECTED", "TIMED_OUT"},
    "FILLED": set(),
    "PARTIALLY_FILLED": set(),
    "REJECTED": set(),
    "TIMED_OUT": set(),
    "CANCELLED": set(),
}


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _finite_positive(value: Any, name: str) -> float:
    number = float(value)
    if not (number > 0.0) or number == float("inf") or number != number:
        raise ValueError(f"{name} must be a finite positive number")
    return number


@dataclass(frozen=True)
class SimulatedOrderRequest:
    token_address: str
    symbol: str
    side: str
    market_price: float
    requested_usd: float
    liquidity_usd: float | None = None
    simulation_seed: int | None = None
    client_order_id: str | None = None
    idempotency_key: str | None = None

    def normalized(self) -> "SimulatedOrderRequest":
        side = str(self.side).strip().lower()
        if side not in {"buy", "sell"}:
            raise ValueError("side must be buy or sell")
        address = str(self.token_address).strip()
        symbol = str(self.symbol).strip()
        if not address or not symbol:
            raise ValueError("token_address and symbol are required")
        liquidity = None if self.liquidity_usd is None else _finite_positive(self.liquidity_usd, "liquidity_usd")
        return SimulatedOrderRequest(
            token_address=address,
            symbol=symbol,
            side=side,
            market_price=_finite_positive(self.market_price, "market_price"),
            requested_usd=_finite_positive(self.requested_usd, "requested_usd"),
            liquidity_usd=liquidity,
            simulation_seed=None if self.simulation_seed is None else int(self.simulation_seed),
            client_order_id=None if self.client_order_id is None else str(self.client_order_id).strip() or None,
            idempotency_key=None if self.idempotency_key is None else str(self.idempotency_key).strip() or None,
        )


@dataclass(frozen=True)
class FaultProfile:
    reject_reason: str | None = None
    timeout: bool = False
    fill_ratio: float = 1.0
    added_latency_ms: int = 0

    def normalized(self) -> "FaultProfile":
        ratio = float(self.fill_ratio)
        if not (0.0 < ratio <= 1.0):
            raise ValueError("fill_ratio must be > 0 and <= 1")
        latency = int(self.added_latency_ms)
        if latency < 0:
            raise ValueError("added_latency_ms cannot be negative")
        return FaultProfile(
            reject_reason=None if self.reject_reason is None else str(self.reject_reason),
            timeout=bool(self.timeout),
            fill_ratio=ratio,
            added_latency_ms=latency,
        )


@dataclass(frozen=True)
class OrderAcknowledgement:
    order_id: str
    state: str
    duplicate: bool
    created_at: str
    simulation_only: bool = True


@dataclass(frozen=True)
class ExecutionReceipt:
    order_id: str
    state: str
    side: str
    requested_usd: float
    filled_usd: float
    execution_price: float | None
    token_amount: float
    trading_fee_usd: float
    network_fee_usd: float
    total_fees_usd: float
    slippage_pct: float
    latency_ms: int
    partial_fill: bool
    failure_reason: str | None
    cash_change_usd: float
    completed_at: str
    simulation_only: bool = True


def request_fingerprint(request: SimulatedOrderRequest) -> str:
    req = request.normalized()
    payload = asdict(req)
    payload.pop("idempotency_key", None)
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def deterministic_order_id(request: SimulatedOrderRequest) -> str:
    req = request.normalized()
    identity = req.idempotency_key or req.client_order_id or request_fingerprint(req)
    digest = hashlib.sha256(("phase18:" + identity).encode("utf-8")).hexdigest()[:24]
    return "simord_" + digest


def _legacy_adapter(request: SimulatedOrderRequest, requested_usd: float):
    from python.execution_simulator import simulate_execution
    return simulate_execution(
        side=request.side,
        market_price=request.market_price,
        requested_usd=requested_usd,
        liquidity_usd=request.liquidity_usd,
        simulation_seed=request.simulation_seed,
        log_execution=False,
    )


class ExecutionInterfaceSimulator:
    def __init__(self, state_path: str | Path | None = None, adapter: Callable | None = None):
        self.state_path = None if state_path is None else Path(state_path)
        self.adapter = adapter or _legacy_adapter
        self.state = {"version": PHASE18_VERSION, "orders": {}, "idempotency": {}, "updated_at": _utc_now()}
        self._load()

    def _load(self) -> None:
        if self.state_path is None or not self.state_path.exists():
            return
        loaded = json.loads(self.state_path.read_text(encoding="utf-8-sig"))
        if loaded.get("version") != PHASE18_VERSION:
            raise ValueError("unsupported Phase 18 state version")
        self.state = loaded

    def _persist(self) -> None:
        self.state["updated_at"] = _utc_now()
        if self.state_path is None:
            return
        self.state_path.parent.mkdir(parents=True, exist_ok=True)
        payload = json.dumps(self.state, indent=2, sort_keys=True) + "\n"
        fd, temp_name = tempfile.mkstemp(prefix=self.state_path.name + ".", suffix=".tmp", dir=str(self.state_path.parent))
        try:
            with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
                handle.write(payload)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(temp_name, self.state_path)
        finally:
            if os.path.exists(temp_name):
                os.unlink(temp_name)

    def _transition(self, order_id: str, new_state: str) -> None:
        order = self.state["orders"][order_id]
        current = order["state"]
        if new_state not in ALLOWED_TRANSITIONS.get(current, set()):
            raise ValueError(f"invalid execution transition {current} -> {new_state}")
        order["state"] = new_state
        order.setdefault("history", []).append({"state": new_state, "at": _utc_now()})
        self._persist()

    def submit(self, request: SimulatedOrderRequest) -> OrderAcknowledgement:
        req = request.normalized()
        fingerprint = request_fingerprint(req)
        key = req.idempotency_key or req.client_order_id or fingerprint
        existing_id = self.state["idempotency"].get(key)
        if existing_id is not None:
            existing = self.state["orders"][existing_id]
            if existing["fingerprint"] != fingerprint:
                raise ValueError("idempotency key conflicts with a different simulated order")
            return OrderAcknowledgement(existing_id, existing["state"], True, existing["created_at"])
        order_id = deterministic_order_id(req)
        if order_id in self.state["orders"]:
            raise ValueError("deterministic simulated order collision")
        created_at = _utc_now()
        self.state["orders"][order_id] = {
            "order_id": order_id,
            "fingerprint": fingerprint,
            "idempotency_key": key,
            "request": asdict(req),
            "state": "ACKNOWLEDGED",
            "created_at": created_at,
            "history": [{"state": "ACKNOWLEDGED", "at": created_at}],
            "receipt": None,
            "simulation_only": True,
        }
        self.state["idempotency"][key] = order_id
        self._persist()
        return OrderAcknowledgement(order_id, "ACKNOWLEDGED", False, created_at)

    def cancel(self, order_id: str) -> OrderAcknowledgement:
        order = self.state["orders"][order_id]
        if order["state"] == "CANCELLED":
            return OrderAcknowledgement(order_id, "CANCELLED", True, order["created_at"])
        self._transition(order_id, "CANCELLED")
        return OrderAcknowledgement(order_id, "CANCELLED", False, order["created_at"])

    def execute(self, order_id: str, fault: FaultProfile | None = None) -> ExecutionReceipt:
        order = self.state["orders"][order_id]
        if order["receipt"] is not None:
            return ExecutionReceipt(**order["receipt"])
        if order["state"] == "CANCELLED":
            raise ValueError("cancelled simulated order cannot execute")
        if order["state"] != "ACKNOWLEDGED":
            raise ValueError("simulated order is not executable")
        self._transition(order_id, "EXECUTING")
        req = SimulatedOrderRequest(**order["request"]).normalized()
        profile = (fault or FaultProfile()).normalized()
        if profile.reject_reason:
            receipt = self._terminal_receipt(order_id, req, "REJECTED", 0.0, None, 0.0, 0.0, 0.0, 0.0, profile.added_latency_ms, False, profile.reject_reason, 0.0)
        elif profile.timeout:
            receipt = self._terminal_receipt(order_id, req, "TIMED_OUT", 0.0, None, 0.0, 0.0, 0.0, 0.0, profile.added_latency_ms, False, "simulated_timeout", 0.0)
        else:
            requested_for_adapter = req.requested_usd * profile.fill_ratio
            result = self.adapter(req, requested_for_adapter)
            success = bool(getattr(result, "success", False))
            filled = float(getattr(result, "filled_usd", 0.0) or 0.0)
            legacy_partial = bool(getattr(result, "partial_fill", False))
            partial = profile.fill_ratio < 1.0 or legacy_partial or (success and filled + 1e-12 < req.requested_usd)
            if success:
                state = "PARTIALLY_FILLED" if partial else "FILLED"
                failure = None
            else:
                state = "REJECTED"
                failure = str(getattr(result, "failure_reason", None) or "simulated_execution_failed")
            receipt = self._terminal_receipt(
                order_id, req, state, filled,
                getattr(result, "execution_price", None),
                float(getattr(result, "token_amount", 0.0) or 0.0),
                float(getattr(result, "trading_fee_usd", 0.0) or 0.0),
                float(getattr(result, "network_fee_usd", 0.0) or 0.0),
                float(getattr(result, "slippage_pct", 0.0) or 0.0),
                int(getattr(result, "latency_ms", 0) or 0) + profile.added_latency_ms,
                partial, failure,
                float(getattr(result, "cash_change_usd", 0.0) or 0.0),
            )
        return receipt

    def _terminal_receipt(self, order_id, req, state, filled_usd, execution_price, token_amount, trading_fee_usd, network_fee_usd, slippage_pct, latency_ms, partial_fill, failure_reason, cash_change_usd):
        self._transition(order_id, state)
        receipt = ExecutionReceipt(
            order_id=order_id,
            state=state,
            side=req.side,
            requested_usd=req.requested_usd,
            filled_usd=float(filled_usd),
            execution_price=None if execution_price is None else float(execution_price),
            token_amount=float(token_amount),
            trading_fee_usd=float(trading_fee_usd),
            network_fee_usd=float(network_fee_usd),
            total_fees_usd=float(trading_fee_usd) + float(network_fee_usd),
            slippage_pct=float(slippage_pct),
            latency_ms=int(latency_ms),
            partial_fill=bool(partial_fill),
            failure_reason=failure_reason,
            cash_change_usd=float(cash_change_usd),
            completed_at=_utc_now(),
        )
        self.state["orders"][order_id]["receipt"] = asdict(receipt)
        self._persist()
        return receipt

    def retry(self, request: SimulatedOrderRequest, fault: FaultProfile | None = None) -> tuple[OrderAcknowledgement, ExecutionReceipt | None]:
        ack = self.submit(request)
        order = self.state["orders"][ack.order_id]
        if order["receipt"] is not None:
            return ack, ExecutionReceipt(**order["receipt"])
        if order["state"] in TERMINAL_STATES:
            return ack, None
        return ack, self.execute(ack.order_id, fault=fault)

    def reconcile(self) -> dict[str, Any]:
        orders = list(self.state["orders"].values())
        receipts = [item["receipt"] for item in orders if item.get("receipt") is not None]
        terminal = sum(item["state"] in TERMINAL_STATES for item in orders)
        consistent = all((item["state"] in TERMINAL_STATES) == (item.get("receipt") is not None or item["state"] == "CANCELLED") for item in orders)
        return {
            "orders": len(orders),
            "terminal_orders": terminal,
            "receipts": len(receipts),
            "filled_usd": sum(float(r.get("filled_usd", 0.0)) for r in receipts),
            "fees_usd": sum(float(r.get("total_fees_usd", 0.0)) for r in receipts),
            "consistent": consistent,
            "simulation_only": True,
        }

    def recover_inflight(self) -> int:
        recovered = 0
        for order in self.state["orders"].values():
            if order["state"] == "EXECUTING" and order.get("receipt") is None:
                order["state"] = "TIMED_OUT"
                order.setdefault("history", []).append({"state": "TIMED_OUT", "at": _utc_now(), "reason": "restart_recovery"})
                req = SimulatedOrderRequest(**order["request"]).normalized()
                receipt = ExecutionReceipt(
                    order_id=order["order_id"], state="TIMED_OUT", side=req.side,
                    requested_usd=req.requested_usd, filled_usd=0.0, execution_price=None,
                    token_amount=0.0, trading_fee_usd=0.0, network_fee_usd=0.0,
                    total_fees_usd=0.0, slippage_pct=0.0, latency_ms=0,
                    partial_fill=False, failure_reason="restart_recovery_timeout",
                    cash_change_usd=0.0, completed_at=_utc_now(),
                )
                order["receipt"] = asdict(receipt)
                recovered += 1
        if recovered:
            self._persist()
        return recovered

    def status(self) -> dict[str, Any]:
        recon = self.reconcile()
        return {
            "ready": recon["consistent"],
            "status": "ready" if recon["consistent"] else "degraded",
            "version": PHASE18_VERSION,
            "orders": recon["orders"],
            "terminal_orders": recon["terminal_orders"],
            "simulation_only": True,
            "live_order_submission_allowed": False,
            "wallet_integration_allowed": False,
            "real_money_execution_allowed": False,
            "automatic_champion_promotion_allowed": False,
        }


def phase18_contract() -> dict[str, Any]:
    return {
        "version": PHASE18_VERSION,
        "simulation_only": SIMULATION_ONLY,
        "live_order_submission_allowed": LIVE_ORDER_SUBMISSION_ALLOWED,
        "wallet_integration_allowed": WALLET_INTEGRATION_ALLOWED,
        "real_money_execution_allowed": REAL_MONEY_EXECUTION_ALLOWED,
        "automatic_champion_promotion_allowed": AUTOMATIC_CHAMPION_PROMOTION_ALLOWED,
    }