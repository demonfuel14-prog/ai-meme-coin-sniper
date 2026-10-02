"""Simulation-only portfolio tracking for the Solana scanner."""

from __future__ import annotations

import json
import math
import os
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

try:
    from python.strategy import exit_reason
except ModuleNotFoundError:
    from strategy import exit_reason

try:
    from python.emergency_stop import is_emergency_stop_active
except ModuleNotFoundError:
    from emergency_stop import is_emergency_stop_active

try:
    from python.execution_simulator import (
        simulate_execution,
    )
except ModuleNotFoundError:
    from execution_simulator import (
        simulate_execution,
    )

try:
    from python.daily_limits import (
        calculate_daily_realized_pnl,
        check_daily_limit,
        notify_daily_limit_once,
    )
except ModuleNotFoundError:
    from daily_limits import (
        calculate_daily_realized_pnl,
        check_daily_limit,
        notify_daily_limit_once,
    )


class PaperTradingError(RuntimeError):
    """Raised when paper-trading state cannot be safely loaded or saved."""


def _number(value: Any) -> float | None:
    try:
        parsed = float(value)
    except (TypeError, ValueError):
        return None
    return parsed if math.isfinite(parsed) else None

def _liquidity_usd(
    token: dict[str, Any] | None,
) -> float | None:
    if not token:
        return None

    liquidity = _number(
        token.get("liquidity")
    )

    if liquidity is None or liquidity <= 0:
        return None

    return liquidity


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


class PaperTrader:
    """Maintains a persistent, wallet-free paper-trading portfolio."""

    def __init__(
        self,
        history_path: Path,
        starting_balance: float = 1_000.0,
        position_size_usd: float = 100.0,
        stop_loss_pct: float = 10.0,
        take_profit_pct: float = 20.0,
        strategy_version: str = "unknown",
        enforce_daily_limits: bool = False,
    ) -> None:
        if starting_balance <= 0:
            raise PaperTradingError("Starting balance must be greater than zero")
        if position_size_usd <= 0:
            raise PaperTradingError("Position size must be greater than zero")
        if not 0 < stop_loss_pct < 100:
            raise PaperTradingError("Stop-loss percentage must be between 0 and 100")
        if take_profit_pct <= 0:
            raise PaperTradingError("Take-profit percentage must be greater than zero")

        self.history_path = history_path
        self.position_size_usd = position_size_usd
        self.stop_loss_pct = stop_loss_pct
        self.take_profit_pct = take_profit_pct
        self.strategy_version = strategy_version
        self.enforce_daily_limits = enforce_daily_limits
        self.max_open_positions = 10
        self.state = self._load_state(starting_balance)

    def _load_state(self, starting_balance: float) -> dict[str, Any]:
        if not self.history_path.exists():
            return {
                "starting_balance": starting_balance,
                "virtual_balance": starting_balance,
                "open_positions": [],
                "closed_trades": [],
                "created_at": _now(),
                "updated_at": _now(),
            }
        # Empty history files should start a fresh portfolio.
        try:
            with self.history_path.open("r", encoding="utf-8") as history_file:
                state = json.load(history_file)
                if not state:
                    return {
                        "starting_balance": starting_balance,
                        "virtual_balance": starting_balance,
                        "open_positions": [],
                        "closed_trades": [],
                        "created_at": _now(),
                        "updated_at": _now(),
                    }
        except (OSError, json.JSONDecodeError) as exc:
            raise PaperTradingError(
                f"Could not read paper-trade history at {self.history_path}: {exc}"
            ) from exc

        if not isinstance(state, dict):
            raise PaperTradingError("Paper-trade history must contain a JSON object")

        required_keys = {
            "starting_balance",
            "virtual_balance",
            "open_positions",
            "closed_trades",
        }

        missing_keys = required_keys - state.keys()

        if missing_keys:
            missing = ", ".join(sorted(missing_keys))
            raise PaperTradingError(f"Paper-trade history is missing: {missing}")

        if not isinstance(state["open_positions"], list):
            raise PaperTradingError("open_positions must be a JSON list")

        if not isinstance(state["closed_trades"], list):
            raise PaperTradingError("closed_trades must be a JSON list")

        return state

    def _save_state(self) -> None:
        self.history_path.parent.mkdir(parents=True, exist_ok=True)
        self.state["updated_at"] = _now()

        try:
            with tempfile.NamedTemporaryFile(
                "w",
                encoding="utf-8",
                dir=self.history_path.parent,
                prefix=f"{self.history_path.name}.",
                suffix=".tmp",
                delete=False,
            ) as temp_file:
                json.dump(self.state, temp_file, indent=2)
                temp_file.write("\n")
                temp_path = Path(temp_file.name)

            os.replace(temp_path, self.history_path)

        except OSError as exc:
            raise PaperTradingError(
                f"Could not save paper-trade history at {self.history_path}: {exc}"
            ) from exc

    def _open_position_for(self, address: str) -> dict[str, Any] | None:
        for position in self.state["open_positions"]:
            if position.get("address") == address:
                return position
        return None

    @staticmethod
    def _mark_position(
        position: dict[str, Any],
        current_price: float,
    ) -> float:
        position["current_price"] = current_price
        position["current_value_usd"] = current_price * position["quantity"]
        position["pnl_usd"] = (
            position["current_value_usd"] - position["invested_usd"]
        )

        position["pnl_pct"] = (
            position["pnl_usd"] / position["invested_usd"] * 100
            if position["invested_usd"]
            else 0.0
        )

        return position["pnl_usd"]

    def _update_open_positions(
        self,
        observations: dict[str, dict[str, Any]],
    ) -> list[str]:
        activity: list[str] = []
        remaining_positions: list[dict[str, Any]] = []

        for position in self.state["open_positions"]:
            token = observations.get(
                position.get("address", "")
            )

            current_price = (
                _number(token.get("price"))
                if token
                else None
            )

            if current_price is None or current_price <= 0:
                remaining_positions.append(position)
                continue

            self._mark_position(
                position,
                current_price,
            )

            reason = exit_reason(
                entry_price=position["entry_price"],
                current_price=current_price,
                stop_loss_pct=self.stop_loss_pct,
                take_profit_pct=self.take_profit_pct,
            )

            if reason is None:
                remaining_positions.append(position)
                continue

            # Use the exact stop/take-profit trigger price
            # for the simulated exit attempt.
            if reason == "simulated stop-loss":
                current_price = (
                    position["entry_price"]
                    * (1 - self.stop_loss_pct / 100)
                )

                self._mark_position(
                    position,
                    current_price,
                )

            elif reason == "simulated take-profit":
                current_price = (
                    position["entry_price"]
                    * (1 + self.take_profit_pct / 100)
                )

                self._mark_position(
                    position,
                    current_price,
                )

            # Prefer current liquidity when available.
            liquidity_usd = (
                _number(token.get("liquidity"))
                if token
                else None
            )

            if liquidity_usd is None:
                liquidity_usd = _number(
                    position.get("liquidity_at_entry")
                )

            if (
                liquidity_usd is not None
                and liquidity_usd <= 0
            ):
                liquidity_usd = None

            requested_sell_usd = (
                position["quantity"]
                * current_price
            )

            sell_execution = simulate_execution(
                side="sell",
                market_price=current_price,
                requested_usd=requested_sell_usd,
                liquidity_usd=liquidity_usd,
                log_execution=True,
            )

            if not sell_execution.success:
                self.state["virtual_balance"] += (
                    sell_execution.cash_change_usd
                )

                remaining_positions.append(position)

                activity.append(
                    f"Simulated sell failed for "
                    f"{position['symbol']}: "
                    f"{sell_execution.failure_reason}"
                )
                continue

            if sell_execution.execution_price is None:
                remaining_positions.append(position)

                activity.append(
                    f"Could not close "
                    f"{position['symbol']}: "
                    "missing execution price"
                )
                continue

            sold_quantity = min(
                sell_execution.token_amount,
                position["quantity"],
            )

            if sold_quantity <= 0:
                remaining_positions.append(position)

                activity.append(
                    f"Sell produced no fill for "
                    f"{position['symbol']}"
                )
                continue

            original_quantity = position["quantity"]

            remaining_quantity = max(
                original_quantity - sold_quantity,
                0.0,
            )

            # Calculate proceeds from the number of tokens
            # actually sold rather than blindly using the
            # simulator's requested-dollar cash change.
            gross_sale_proceeds = (
                sold_quantity
                * sell_execution.execution_price
            )

            fill_fraction = min(
                sold_quantity / original_quantity,
                1.0,
            )

            allocated_trading_fee = (
                sell_execution.trading_fee_usd
                * fill_fraction
            )

            allocated_network_fee = (
                sell_execution.network_fee_usd
            )

            sale_proceeds = max(
                gross_sale_proceeds
                - allocated_trading_fee
                - allocated_network_fee,
                0.0,
            )

            initial_cost_basis_usd = _number(
                position.get("initial_cost_basis_usd")
            )

            if (
                initial_cost_basis_usd is None
                or initial_cost_basis_usd <= 0
            ):
                entry_filled_usd = (
                    _number(position.get("entry_filled_usd"))
                    or 0.0
                )
                entry_fees_usd = (
                    _number(position.get("entry_fees_usd"))
                    or 0.0
                )

                initial_cost_basis_usd = (
                    entry_filled_usd
                    + entry_fees_usd
                )

            if initial_cost_basis_usd <= 0:
                initial_cost_basis_usd = (
                    _number(position.get("invested_usd"))
                    or 0.0
                )

            position["initial_cost_basis_usd"] = (
                initial_cost_basis_usd
            )

            entry_cost_per_token = (
                position["invested_usd"]
                / original_quantity
            )

            sold_cost_basis = (
                entry_cost_per_token
                * sold_quantity
            )

            realized_pnl = (
                sale_proceeds
                - sold_cost_basis
            )

            self.state["virtual_balance"] += (
                sale_proceeds
            )

            previous_realized_pnl = position.get(
                "realized_pnl_usd",
                0.0,
            )

            total_realized_pnl = (
                previous_realized_pnl
                + realized_pnl
            )

            # Partial simulated exit.
            if remaining_quantity > 1e-12:
                remaining_fraction = (
                    remaining_quantity
                    / original_quantity
                )

                position["quantity"] = (
                    remaining_quantity
                )

                position["invested_usd"] = (
                    position["invested_usd"]
                    * remaining_fraction
                )

                position["last_exit_execution_id"] = (
                    sell_execution.execution_id
                )

                position["partial_exit_count"] = (
                    position.get(
                        "partial_exit_count",
                        0,
                    )
                    + 1
                )

                position["realized_pnl_usd"] = (
                    total_realized_pnl
                )

                self._mark_position(
                    position,
                    current_price,
                )

                remaining_positions.append(position)

                activity.append(
                    f"Partially sold "
                    f"{position['symbol']} "
                    f"at "
                    f"${sell_execution.execution_price:,.10f} "
                    f"({reason}, "
                    f"sold {sold_quantity:,.6f} tokens, "
                    f"P/L ${realized_pnl:+,.2f})"
                )
                continue

            # Full simulated exit.
            closed_trade = {
                **position,
                "exit_price":
                    sell_execution.execution_price,
                "exit_value_usd":
                    sale_proceeds,
                "realized_pnl_usd":
                    total_realized_pnl,
                "realized_pnl_pct": (
                    total_realized_pnl
                    / initial_cost_basis_usd
                    * 100
                    if initial_cost_basis_usd > 0
                    else 0.0
                ),
                "exit_reason": reason,
                "exit_execution_id":
                    sell_execution.execution_id,
                "exit_filled_usd":
                    sell_execution.filled_usd,
                "exit_fees_usd":
                    (
                        allocated_trading_fee
                        + allocated_network_fee
                    ),
                "exit_slippage_pct":
                    sell_execution.slippage_pct,
                "exit_latency_ms":
                    sell_execution.latency_ms,
                "exit_partial_fill":
                    sell_execution.partial_fill,
                "closed_at": _now(),
                "status": "closed",
            }

            self.state["closed_trades"].append(
                closed_trade
            )

            activity.append(
                f"Closed {position['symbol']} "
                f"at "
                f"${sell_execution.execution_price:,.10f} "
                f"({reason}, "
                f"P/L ${total_realized_pnl:+,.2f}, "
                f"fees "
                f"${allocated_trading_fee + allocated_network_fee:,.2f})"
            )

        self.state["open_positions"] = (
            remaining_positions
        )

        return activity

    def process_scan(
        self,
        tokens: list[dict[str, Any]],
        score_threshold: int,
        allowed_entry_addresses: set[str] | None = None,
        allow_new_entries: bool = True,
    ) -> list[str]:
        activity: list[str] = []

        observations: dict[
            str,
            dict[str, Any],
        ] = {}

        for token in tokens:
            address = token.get("address")

            if address:
                observations[address] = token

        _timing_started = __import__("time").monotonic()
        print("[PAPER PROCESS] update_open_positions start", flush=True)
        activity.extend(
            self._update_open_positions(
                observations
            )
        )
        print(f"[PAPER PROCESS] update_open_positions done elapsed={__import__('time').monotonic() - _timing_started:.2f}s", flush=True)

        if self.enforce_daily_limits:
            _timing_started = __import__("time").monotonic()
            print("[PAPER PROCESS] daily_limits start", flush=True)
            closed_trades = self.state["closed_trades"]

            daily_pnl = calculate_daily_realized_pnl(
                closed_trades
            )

            daily_limit = check_daily_limit(
                closed_trades
            )

            print(f"[PAPER PROCESS] daily_limits calculated elapsed={__import__('time').monotonic() - _timing_started:.2f}s", flush=True)

            if daily_limit is not None:
                print("[PAPER PROCESS] daily_limit_notify start", flush=True)
                notify_daily_limit_once(
                    daily_limit,
                    daily_pnl,
                )

                activity.append(
                    "Daily simulation limit reached "
                    f"({daily_limit}) at "
                    f"${daily_pnl:+,.2f}. "
                    "New entries blocked."
                )

                print("[PAPER PROCESS] daily_limit_notify done", flush=True)
                self._save_state()
                return activity

        if not allow_new_entries:
            self._save_state()
            return activity

        open_addresses = {
            position.get("address")
            for position in self.state[
                "open_positions"
            ]
        }

        for token in tokens:
            if len(
                self.state["open_positions"]
            ) >= self.max_open_positions:
                break

            address = token.get("address")

            if not address:
                continue

            if (
                allowed_entry_addresses
                is not None
                and address
                not in allowed_entry_addresses
            ):
                continue

            if address in open_addresses:
                continue

            score = int(
                _number(token.get("score"))
                or 0
            )

            if score < score_threshold:
                continue

            entry_price = _number(
                token.get("price")
            )

            if (
                entry_price is None
                or entry_price <= 0
            ):
                continue

            available_balance = (
                self.state["virtual_balance"]
            )

            investment = min(
                self.position_size_usd,
                available_balance,
            )

            if investment <= 0:
                break

            liquidity_usd = _number(
                token.get("liquidity")
            )

            if (
                liquidity_usd is not None
                and liquidity_usd <= 0
            ):
                liquidity_usd = None

            volume_24h_at_entry = _number(
                token.get("volume_24h")
            )

            buys_at_entry = _number(
                token.get("buys")
            )

            sells_at_entry = _number(
                token.get("sells")
            )

            transactions_at_entry = _number(
                token.get("transactions")
            )

            buy_sell_ratio_at_entry = None

            if (
                buys_at_entry is not None
                and sells_at_entry is not None
                and sells_at_entry > 0
            ):
                buy_sell_ratio_at_entry = (
                    buys_at_entry / sells_at_entry
                )

            print(f"[PAPER PROCESS] buy_execution start address={address}", flush=True)
            buy_execution = simulate_execution(
                side="buy",
                market_price=entry_price,
                requested_usd=investment,
                liquidity_usd=liquidity_usd,
                log_execution=True,
            )

            print(f"[PAPER PROCESS] buy_execution done address={address}", flush=True)

            if not buy_execution.success:
                self.state["virtual_balance"] += (
                    buy_execution.cash_change_usd
                )

                activity.append(
                    f"Simulated buy failed for "
                    f"{token.get('symbol', 'UNKNOWN')}: "
                    f"{buy_execution.failure_reason}"
                )
                continue

            if (
                buy_execution.execution_price is None
                or buy_execution.token_amount <= 0
            ):
                activity.append(
                    f"Simulated buy produced no usable "
                    f"fill for "
                    f"{token.get('symbol', 'UNKNOWN')}"
                )
                continue

            total_entry_cost = (
                -buy_execution.cash_change_usd
            )

            if total_entry_cost <= 0:
                continue

            if total_entry_cost > (
                self.state["virtual_balance"]
            ):
                activity.append(
                    f"Skipped "
                    f"{token.get('symbol', 'UNKNOWN')}: "
                    "simulated execution cost exceeds "
                    "virtual balance"
                )
                continue

            quantity = (
                buy_execution.token_amount
            )

            position = {
                "address": address,
                "symbol": token.get(
                    "symbol",
                    "UNKNOWN",
                ),
                "score": score,
                "strategy_version":
                    self.strategy_version,
                "entry_price":
                    buy_execution.execution_price,
                "market_price_at_signal":
                    entry_price,
                "quantity": quantity,
                "invested_usd":
                    total_entry_cost,
                "initial_cost_basis_usd":
                    total_entry_cost,
                "current_price":
                    buy_execution.execution_price,
                "current_value_usd":
                    quantity
                    * buy_execution.execution_price,
                "pnl_usd": (
                    quantity
                    * buy_execution.execution_price
                    - total_entry_cost
                ),
                "pnl_pct": (
                    (
                        quantity
                        * buy_execution.execution_price
                        - total_entry_cost
                    )
                    / total_entry_cost
                    * 100
                ),
                "entry_execution_id":
                    buy_execution.execution_id,
                "entry_filled_usd":
                    buy_execution.filled_usd,
                "entry_fees_usd":
                    buy_execution.total_fees_usd,
                "entry_slippage_pct":
                    buy_execution.slippage_pct,
                "entry_latency_ms":
                    buy_execution.latency_ms,
                "entry_partial_fill":
                    buy_execution.partial_fill,
                "liquidity_at_entry":
                    liquidity_usd,
                "volume_at_entry": _number(token.get("volume_24h")),
                "volume_24h_at_entry": _number(token.get("volume_24h")),
                "buys_at_entry": _number(token.get("buys")),
                "sells_at_entry": _number(token.get("sells")),
                "transactions_at_entry": _number(token.get("transactions")),
                "buy_sell_ratio_at_entry": (
                    (_number(token.get("buys")) or 0.0)
                    / (_number(token.get("sells")) or 1.0)
                    if (_number(token.get("sells")) or 0.0) > 0
                    else None
                ),
                "momentum_at_entry": (
                    (token.get("phase22_features") or {}).get("price_change_m5_pct")
                ),
                "token_age_at_entry": (
                    (token.get("phase22_features") or {}).get("token_age_minutes")
                ),
                "phase22_features_at_entry": dict(
                    token.get("phase22_features") or {}
                ),
                "volume_24h_at_entry":
                    volume_24h_at_entry,
                "buys_at_entry":
                    buys_at_entry,
                "sells_at_entry":
                    sells_at_entry,
                "transactions_at_entry":
                    transactions_at_entry,
                "buy_sell_ratio_at_entry":
                    buy_sell_ratio_at_entry,
                "momentum_at_entry": None,
                "token_age_at_entry": None,
                "partial_exit_count": 0,
                "realized_pnl_usd": 0.0,
                "opened_at": _now(),
                "status": "open",
            }

            self.state["virtual_balance"] -= (
                total_entry_cost
            )

            self.state[
                "open_positions"
            ].append(position)
            # PHASE24_TRADE_QUALITY_LEARNING_BEGIN
            # Capture only the already-available scanner snapshot here.
            # Expensive intelligence-provider enrichment belongs to the
            # independent research path and must not block the scanner.
            print(f"[PAPER PROCESS] trade_quality_evidence start address={address}", flush=True)
            try:
                from python.trade_quality_learning import (
                    record_entry_evidence_for_history,
                )

                record_entry_evidence_for_history(
                    self.history_path,
                    position,
                    token,
                    provider_payloads={},
                )
            except Exception:
                # Research evidence must never block
                # simulated paper trading.
                pass
            print(f"[PAPER PROCESS] trade_quality_evidence done address={address}", flush=True)
            # PHASE24_TRADE_QUALITY_LEARNING_END

            open_addresses.add(address)

            activity.append(
                f"Opened simulated position in "
                f"{position['symbol']} "
                f"at "
                f"${buy_execution.execution_price:,.10f} "
                f"for ${total_entry_cost:,.2f} "
                f"(fees "
                f"${buy_execution.total_fees_usd:,.2f})"
            )

        _timing_started = __import__("time").monotonic()
        print("[PAPER PROCESS] save_state start", flush=True)
        self._save_state()
        print(f"[PAPER PROCESS] save_state done elapsed={__import__('time').monotonic() - _timing_started:.2f}s", flush=True)

        return activity

    def summary(self) -> dict[str, Any]:
        open_positions = self.state["open_positions"]
        closed_trades = self.state["closed_trades"]

        available_balance = _number(self.state["virtual_balance"]) or 0.0

        open_value = sum(
            _number(position.get("current_value_usd")) or 0.0
            for position in open_positions
        )

        unrealized_pnl = sum(
            _number(position.get("pnl_usd")) or 0.0
            for position in open_positions
        )

        realized_pnl = sum(
            _number(trade.get("realized_pnl_usd")) or 0.0
            for trade in closed_trades
        )

        total_pnl = (
            available_balance
            + open_value
            - self.state["starting_balance"]
        )

        wins = sum(
            1
            for trade in closed_trades
            if (_number(trade.get("realized_pnl_usd")) or 0.0) > 0
        )

        win_rate = (
            wins / len(closed_trades) * 100
            if closed_trades
            else 0.0
        )

        winning_pnls = [
            _number(trade.get("realized_pnl_usd")) or 0.0
            for trade in closed_trades
            if (_number(trade.get("realized_pnl_usd")) or 0.0) > 0
        ]

        losing_pnls = [
            _number(trade.get("realized_pnl_usd")) or 0.0
            for trade in closed_trades
            if (_number(trade.get("realized_pnl_usd")) or 0.0) < 0
        ]

        average_win = (
            sum(winning_pnls) / len(winning_pnls)
            if winning_pnls
            else 0.0
        )

        average_loss = (
            sum(losing_pnls) / len(losing_pnls)
            if losing_pnls
            else 0.0
        )

        gross_profit = sum(winning_pnls)

        gross_loss = abs(sum(losing_pnls))

        profit_factor = (
            gross_profit / gross_loss
            if gross_loss > 0
            else 0.0
        )

        return {
            "starting_balance": self.state["starting_balance"],
            "virtual_balance": available_balance,
            "open_positions": open_positions,
            "closed_trades": closed_trades,
            "open_value": open_value,
            "unrealized_pnl": unrealized_pnl,
            "realized_pnl": realized_pnl,
            "total_pnl": total_pnl,
            "win_rate": win_rate,
            "stop_loss_pct": self.stop_loss_pct,
            "take_profit_pct": self.take_profit_pct,
            "average_win": average_win,
            "average_loss": average_loss,
            "profit_factor": profit_factor,
            "winning_trades": len(winning_pnls),
            "losing_trades": len(losing_pnls),
        }