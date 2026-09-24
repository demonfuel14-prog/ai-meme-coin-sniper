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
            token = observations.get(position.get("address", ""))
            current_price = _number(token.get("price")) if token else None

            if current_price is None or current_price <= 0:
                remaining_positions.append(position)
                continue

            self._mark_position(position, current_price)

            reason = exit_reason(
                entry_price=position["entry_price"],
                current_price=current_price,
                stop_loss_pct=self.stop_loss_pct,
                take_profit_pct=self.take_profit_pct,
            )

            if reason is None:
                remaining_positions.append(position)
                continue
            if reason == "simulated stop-loss":
                current_price = position["entry_price"] * (
                    1 - self.stop_loss_pct / 100
                )
                self._mark_position(position, current_price)
            if reason == "simulated take-profit":
                current_price = position["entry_price"] * (
                    1 + self.take_profit_pct / 100
                )
                self._mark_position(position, current_price)
            exit_value = position["current_value_usd"]
            realized_pnl = position["pnl_usd"]

            closed_trade = {
                **position,
                "exit_price": current_price,
                "exit_value_usd": exit_value,
                "realized_pnl_usd": realized_pnl,
                "realized_pnl_pct": position["pnl_pct"],
                "exit_reason": reason,
                "closed_at": _now(),
                "status": "closed",
            }

            self.state["closed_trades"].append(closed_trade)
            self.state["virtual_balance"] += exit_value

            activity.append(
                f"Closed {position['symbol']} at ${current_price:,.10f} "
                f"({reason}, P/L ${realized_pnl:+,.2f})"
            )

        self.state["open_positions"] = remaining_positions
        return activity

    def process_scan(
        self,
        tokens: list[dict[str, Any]],
        score_threshold: int,
    ) -> list[str]:
        """Mark positions, close triggered trades, and open new paper positions."""

        observations = {
            token["address"]: token
            for token in tokens
            if token.get("address")
        }

        activity = self._update_open_positions(observations)

        if is_emergency_stop_active():
            activity.append(
                "EMERGENCY STOP ACTIVE: new simulated entries are blocked."
            )
            self._save_state()
            return activity

        daily_limit = check_daily_limit(
            self.state.get("closed_trades", [])
        )

        if daily_limit is not None:
            daily_pnl = calculate_daily_realized_pnl(
                self.state.get("closed_trades", [])
            )

            notify_daily_limit_once(
                daily_limit,
                daily_pnl,
            )

            activity.append(
                f"DAILY LIMIT ACTIVE ({daily_limit}): new simulated entries are blocked."
            )
            self._save_state()
            return activity

        for token in tokens:
            address = token.get("address")

            if not address or token.get("score", 0) < score_threshold:
                continue

            if self._open_position_for(address):
                continue

            current_price = _number(token.get("price"))

            if current_price is None or current_price <= 0:
                activity.append(
                    f"Skipped paper trade for "
                    f"{token.get('symbol', 'Unknown')}: "
                    "current price was unavailable"
                )
                continue

            available_balance = _number(self.state["virtual_balance"]) or 0.0
            investment = min(self.position_size_usd, available_balance)

            if investment <= 0:
                activity.append(
                    f"Skipped paper trade for "
                    f"{token.get('symbol', 'Unknown')}: "
                    "no virtual balance available"
                )
                break

            quantity = investment / current_price

            position = {
                "address": address,
                "name": token.get("name", "Unknown"),
                "symbol": token.get("symbol", "Unknown"),
                "quantity": quantity,
                "invested_usd": investment,
                "entry_price": current_price,
                "current_price": current_price,
                "current_value_usd": investment,
                "pnl_usd": 0.0,
                "pnl_pct": 0.0,
                "score_at_entry": token.get("score", 0),
                "liquidity_at_entry": token.get("liquidity", 0),
                "volume_at_entry": token.get("volume_24h", 0),
                "buys_at_entry": token.get("buys", 0),
                "sells_at_entry": token.get("sells", 0),
                "transactions_at_entry": token.get("transactions", 0),
                "opened_at": _now(),
                "status": "open",
                "strategy_version": self.strategy_version,
            }

            self.state["open_positions"].append(position)
            self.state["virtual_balance"] -= investment

            activity.append(
                f"Opened paper trade: "
                f"{token.get('symbol', 'Unknown')} "
                f"at ${current_price:,.10f} "
                f"for ${investment:,.2f}"
            )

        self._save_state()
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
        }