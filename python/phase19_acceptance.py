from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Iterable

from python.phase18_execution_interface import (
    ExecutionInterfaceSimulator,
    FaultProfile,
    SimulatedOrderRequest,
    phase18_contract,
)

PHASE19_VERSION = "phase19_full_system_acceptance_v1"
BASELINE_TAG = "phase18-complete"
SIMULATION_ONLY = True
REAL_MONEY_EXECUTION_ALLOWED = False
LIVE_ORDER_SUBMISSION_ALLOWED = False
WALLET_INTEGRATION_ALLOWED = False
AUTOMATIC_CHAMPION_PROMOTION_ALLOWED = False
PRODUCTION_STATE_MUTATION_ALLOWED = False


@dataclass(frozen=True)
class AcceptanceCheck:
    name: str
    passed: bool
    detail: str = ""


@dataclass(frozen=True)
class AcceptanceReport:
    version: str
    ready: bool
    checks_total: int
    checks_passed: int
    checks_failed: int
    fingerprint: str
    checks: tuple[AcceptanceCheck, ...]
    simulation_only: bool = True
    real_money_execution_allowed: bool = False
    live_order_submission_allowed: bool = False
    wallet_integration_allowed: bool = False
    automatic_champion_promotion_allowed: bool = False
    production_state_mutation_allowed: bool = False

    def public(self) -> dict[str, Any]:
        return {
            "ready": self.ready,
            "status": "accepted" if self.ready else "degraded",
            "version": self.version,
            "checks_total": self.checks_total,
            "checks_passed": self.checks_passed,
            "checks_failed": self.checks_failed,
            "fingerprint": self.fingerprint,
            "simulation_only": self.simulation_only,
            "real_money_execution_allowed": self.real_money_execution_allowed,
            "live_order_submission_allowed": self.live_order_submission_allowed,
            "wallet_integration_allowed": self.wallet_integration_allowed,
            "automatic_champion_promotion_allowed": self.automatic_champion_promotion_allowed,
            "production_state_mutation_allowed": self.production_state_mutation_allowed,
        }


def phase19_contract() -> dict[str, Any]:
    return {
        "version": PHASE19_VERSION,
        "baseline_tag": BASELINE_TAG,
        "simulation_only": SIMULATION_ONLY,
        "real_money_execution_allowed": REAL_MONEY_EXECUTION_ALLOWED,
        "live_order_submission_allowed": LIVE_ORDER_SUBMISSION_ALLOWED,
        "wallet_integration_allowed": WALLET_INTEGRATION_ALLOWED,
        "automatic_champion_promotion_allowed": AUTOMATIC_CHAMPION_PROMOTION_ALLOWED,
        "production_state_mutation_allowed": PRODUCTION_STATE_MUTATION_ALLOWED,
    }


def acceptance_fingerprint(checks: Iterable[AcceptanceCheck]) -> str:
    stable = [
        {"name": item.name, "passed": bool(item.passed)}
        for item in checks
    ]
    encoded = json.dumps(stable, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def build_report(checks: Iterable[AcceptanceCheck]) -> AcceptanceReport:
    normalized = tuple(checks)
    passed = sum(item.passed for item in normalized)
    failed = len(normalized) - passed
    return AcceptanceReport(
        version=PHASE19_VERSION,
        ready=failed == 0 and len(normalized) > 0,
        checks_total=len(normalized),
        checks_passed=passed,
        checks_failed=failed,
        fingerprint=acceptance_fingerprint(normalized),
        checks=normalized,
    )


def validate_epoch_snapshot(
    rollover: dict[str, Any],
    lineage: dict[str, Any],
    paper: dict[str, Any],
    expected_epoch: str,
) -> tuple[AcceptanceCheck, ...]:
    archive_dir = rollover.get("archive_dir")
    return (
        AcceptanceCheck("rollover_completed", rollover.get("status") == "COMPLETED"),
        AcceptanceCheck("rollover_epoch", rollover.get("new_epoch_id") == expected_epoch),
        AcceptanceCheck("lineage_epoch", lineage.get("epoch_id") == expected_epoch),
        AcceptanceCheck("lineage_simulation_only", lineage.get("mode") == "simulation_only"),
        AcceptanceCheck("auto_promotion_disabled", lineage.get("automatic_champion_promotion_allowed") is False),
        AcceptanceCheck("starting_balance_1000", float(paper.get("starting_balance", -1)) == 1000.0),
        AcceptanceCheck("archive_recorded", isinstance(archive_dir, str) and bool(archive_dir.strip())),
    )


def validate_runtime_source(source: str) -> tuple[AcceptanceCheck, ...]:
    required = (
        '/phase15/health',
        '/phase16/monitoring',
        '/phase17/security',
        '/phase18/execution',
        'initialize_production_runtime()',
        'initialize_phase16_monitoring(',
        'initialize_phase17_security()',
        'perform_startup_rollover_if_requested',
    )
    checks = [AcceptanceCheck("runtime_" + str(i), item in source, item) for i, item in enumerate(required, 1)]
    checks.extend((
        AcceptanceCheck("phase18_not_submitted_from_runtime", "PHASE18_EXECUTION_INTERFACE.submit(" not in source),
        AcceptanceCheck("phase18_not_executed_from_runtime", "PHASE18_EXECUTION_INTERFACE.execute(" not in source),
    ))
    return tuple(checks)


def _adapter(request: SimulatedOrderRequest, amount: float):
    return SimpleNamespace(
        success=True,
        filled_usd=float(amount),
        execution_price=float(request.market_price),
        token_amount=float(amount) / float(request.market_price),
        trading_fee_usd=float(amount) * 0.001,
        network_fee_usd=0.01,
        slippage_pct=0.002,
        latency_ms=25,
        partial_fill=False,
        failure_reason=None,
        cash_change_usd=-float(amount),
    )


def execution_acceptance_checks() -> tuple[AcceptanceCheck, ...]:
    checks: list[AcceptanceCheck] = []

    full = ExecutionInterfaceSimulator(adapter=_adapter)
    full_ack = full.submit(SimulatedOrderRequest("addr-full", "FULL", "buy", 2.0, 100.0, idempotency_key="phase19-full"))
    full_receipt = full.execute(full_ack.order_id)
    checks.append(AcceptanceCheck("execution_full_fill", full_receipt.state == "FILLED" and full_receipt.filled_usd == 100.0))

    partial = ExecutionInterfaceSimulator(adapter=_adapter)
    partial_ack = partial.submit(SimulatedOrderRequest("addr-partial", "PART", "buy", 2.0, 100.0, idempotency_key="phase19-partial"))
    partial_receipt = partial.execute(partial_ack.order_id, FaultProfile(fill_ratio=0.4))
    checks.append(AcceptanceCheck("execution_partial_fill", partial_receipt.state == "PARTIALLY_FILLED" and partial_receipt.filled_usd == 40.0))

    rejected = ExecutionInterfaceSimulator(adapter=_adapter)
    rejected_ack = rejected.submit(SimulatedOrderRequest("addr-reject", "REJ", "sell", 2.0, 20.0, idempotency_key="phase19-reject"))
    rejected_receipt = rejected.execute(rejected_ack.order_id, FaultProfile(reject_reason="acceptance_reject"))
    checks.append(AcceptanceCheck("execution_rejection", rejected_receipt.state == "REJECTED" and rejected_receipt.filled_usd == 0.0))

    timed = ExecutionInterfaceSimulator(adapter=_adapter)
    timed_ack = timed.submit(SimulatedOrderRequest("addr-timeout", "TIME", "buy", 2.0, 25.0, idempotency_key="phase19-timeout"))
    timed_receipt = timed.execute(timed_ack.order_id, FaultProfile(timeout=True, added_latency_ms=9000))
    checks.append(AcceptanceCheck("execution_timeout", timed_receipt.state == "TIMED_OUT" and timed_receipt.latency_ms == 9000))

    cancelled = ExecutionInterfaceSimulator(adapter=_adapter)
    cancelled_ack = cancelled.submit(SimulatedOrderRequest("addr-cancel", "CAN", "buy", 2.0, 10.0, idempotency_key="phase19-cancel"))
    cancelled_result = cancelled.cancel(cancelled_ack.order_id)
    checks.append(AcceptanceCheck("execution_cancel", cancelled_result.state == "CANCELLED"))

    duplicate = ExecutionInterfaceSimulator(adapter=_adapter)
    request = SimulatedOrderRequest("addr-dup", "DUP", "buy", 2.0, 30.0, idempotency_key="phase19-dup")
    first = duplicate.submit(request)
    second = duplicate.submit(request)
    checks.append(AcceptanceCheck("execution_idempotency", first.order_id == second.order_id and second.duplicate is True))

    recon = full.reconcile()
    checks.append(AcceptanceCheck("execution_reconciliation", recon["consistent"] is True and recon["simulation_only"] is True))

    return tuple(checks)


def full_system_acceptance() -> AcceptanceReport:
    checks: list[AcceptanceCheck] = []
    contract = phase19_contract()
    checks.extend((
        AcceptanceCheck("phase19_simulation_only", contract["simulation_only"] is True),
        AcceptanceCheck("phase19_real_money_disabled", contract["real_money_execution_allowed"] is False),
        AcceptanceCheck("phase19_live_orders_disabled", contract["live_order_submission_allowed"] is False),
        AcceptanceCheck("phase19_wallet_disabled", contract["wallet_integration_allowed"] is False),
        AcceptanceCheck("phase19_auto_promotion_disabled", contract["automatic_champion_promotion_allowed"] is False),
        AcceptanceCheck("phase19_production_mutation_disabled", contract["production_state_mutation_allowed"] is False),
    ))

    p18 = phase18_contract()
    checks.extend((
        AcceptanceCheck("phase18_simulation_only", p18["simulation_only"] is True),
        AcceptanceCheck("phase18_real_money_disabled", p18["real_money_execution_allowed"] is False),
        AcceptanceCheck("phase18_live_orders_disabled", p18["live_order_submission_allowed"] is False),
        AcceptanceCheck("phase18_wallet_disabled", p18["wallet_integration_allowed"] is False),
        AcceptanceCheck("phase18_auto_promotion_disabled", p18["automatic_champion_promotion_allowed"] is False),
    ))

    run_bot = Path("run_bot.py")
    if run_bot.exists():
        source = run_bot.read_text(encoding="utf-8-sig")
        checks.extend(validate_runtime_source(source))
    else:
        checks.append(AcceptanceCheck("run_bot_exists", False))

    checks.extend(execution_acceptance_checks())
    return build_report(checks)


def phase19_status() -> dict[str, Any]:
    return full_system_acceptance().public()