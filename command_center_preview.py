from __future__ import annotations

import hmac
import json
import math
import os
from pathlib import Path
from typing import Any

from flask import Flask, jsonify, request, send_file, send_from_directory

try:
    from dotenv import load_dotenv
    load_dotenv()
except Exception:
    pass

app = Flask(__name__)
ROOT = Path(__file__).resolve().parent
DATA_DIR = Path(os.environ.get("DATA_DIR", "python"))
AUTHORITATIVE_DATA = bool(os.environ.get("DATA_DIR")) and DATA_DIR.exists()

# Last known healthy Railway runtime snapshot recovered from the production
# deployment logs on 2026-10-04.  It is a fallback only.  As soon as DATA_DIR
# points at the migrated persistent volume, every route below prefers the
# actual persisted files/modules instead.
RAILWAY_SNAPSHOT_AT = "2026-10-04T13:47:52Z"
RAILWAY_FOUNDRY_CYCLE = 342
RAILWAY_TOP5 = [
    {
        "strategy_id": "candidate_g000007_breakout_0001_f29e14c52754",
        "name": "breakout",
        "status": "VALIDATION",
        "leaderboard_metrics": {
            "executed_trades": 127,
            "wins": 87,
            "losses": 40,
            "breakeven": 0,
            "win_rate_pct": 68.50393700787401,
            "fees_paid_usd": 54.054586205725634,
            "realized_pnl_usd": 601.0928231893407,
            "profit_factor": 1.8265109514790494,
            "expectancy_usd": 4.73301435582158,
        },
        "qualification_metrics": {
            "independent_opportunities": 710,
            "executed_trades": 120,
            "expectancy_usd": 5.362582272985615,
            "profit_factor": 1.9718657906420465,
            "max_drawdown_pct": 50.31927850926411,
            "consistency_score": 0.4776489156231895,
            "walk_forward_pass_rate": 0.1440677966101695,
            "sealed_forward_opportunities": 10,
            "sealed_forward_pass": False,
            "stress_pass_rate": 0.0,
            "parameter_robustness": 0.2,
            "failures": [
                "drawdown", "consistency", "walk_forward",
                "sealed_forward", "stress", "parameter_robustness",
            ],
            "qualified": False,
        },
    },
    {
        "strategy_id": "candidate_g000007_liquidity_0000_919c74be8a1e",
        "name": "liquidity",
        "status": "VALIDATION",
        "leaderboard_metrics": {
            "executed_trades": 126,
            "wins": 65,
            "losses": 61,
            "breakeven": 0,
            "win_rate_pct": 51.587301587301596,
            "fees_paid_usd": 69.5814988226689,
            "realized_pnl_usd": 455.0753874051175,
            "profit_factor": 1.424228391439627,
            "expectancy_usd": 3.611709423850139,
        },
        "qualification_metrics": {
            "independent_opportunities": 710,
            "executed_trades": 120,
            "expectancy_usd": 4.246328966164056,
            "profit_factor": 1.5152925516331637,
            "max_drawdown_pct": 48.44328822625742,
            "consistency_score": 0.4296532020135767,
            "walk_forward_pass_rate": 0.1440677966101695,
            "sealed_forward_opportunities": 10,
            "sealed_forward_pass": False,
            "stress_pass_rate": 0.0,
            "parameter_robustness": 0.2,
            "failures": [
                "drawdown", "consistency", "walk_forward",
                "sealed_forward", "stress", "parameter_robustness",
            ],
            "qualified": False,
        },
    },
    {
        "strategy_id": "candidate_g000007_regime_adaptive_0000_e2abcd22309a",
        "name": "regime_adaptive",
        "status": "VALIDATION",
        "leaderboard_metrics": {
            "executed_trades": 13,
            "wins": 10,
            "losses": 3,
            "breakeven": 0,
            "win_rate_pct": 76.92307692307693,
            "fees_paid_usd": 9.706359024441703,
            "realized_pnl_usd": 228.58521792712716,
            "profit_factor": 2.1975952440035273,
            "expectancy_usd": 17.583478302086704,
        },
        "qualification_metrics": {
            "independent_opportunities": 710,
            "executed_trades": 12,
            "expectancy_usd": 21.370658030961234,
            "profit_factor": 2.573227589966933,
            "max_drawdown_pct": 112.12398523500843,
            "consistency_score": 0.2814767648758799,
            "walk_forward_pass_rate": 0.03389830508474576,
            "sealed_forward_opportunities": 10,
            "sealed_forward_pass": False,
            "stress_pass_rate": 0.0,
            "parameter_robustness": 0.2,
            "failures": [
                "drawdown", "consistency", "walk_forward",
                "sealed_forward", "stress", "parameter_robustness",
            ],
            "qualified": False,
        },
    },
    {
        "strategy_id": "candidate_g000007_momentum_0000_44d0f1821ae7",
        "name": "momentum",
        "status": "VALIDATION",
        "leaderboard_metrics": {
            "executed_trades": 14,
            "wins": 12,
            "losses": 2,
            "breakeven": 0,
            "win_rate_pct": 85.71428571428571,
            "fees_paid_usd": 6.986545277742288,
            "realized_pnl_usd": 121.75499598830335,
            "profit_factor": 5.0484619079981465,
            "expectancy_usd": 8.696785427735954,
        },
        "qualification_metrics": {
            "independent_opportunities": 200,
            "executed_trades": 13,
            "expectancy_usd": 10.649250959606231,
            "profit_factor": 11.33976044738457,
            "max_drawdown_pct": 13.389117008982476,
            "consistency_score": 0.8816721667461515,
            "walk_forward_pass_rate": 0.06779661016949153,
            "sealed_forward_opportunities": 10,
            "sealed_forward_pass": False,
            "stress_pass_rate": 0.0,
            "parameter_robustness": 0.4,
            "failures": [
                "walk_forward", "sealed_forward", "stress",
                "parameter_robustness",
            ],
            "qualified": False,
        },
    },
    {
        "strategy_id": "candidate_g000006_dynamic_sizing_0000_debe59d97e63",
        "name": "dynamic_sizing",
        "status": "VALIDATION",
        "leaderboard_metrics": {
            "executed_trades": 8,
            "wins": 8,
            "losses": 0,
            "breakeven": 0,
            "win_rate_pct": 100.0,
            "fees_paid_usd": 4.003377486745761,
            "realized_pnl_usd": 73.24438970345054,
            "profit_factor": 999999.0,
            "expectancy_usd": 9.155548712931317,
        },
        "qualification_metrics": {
            "independent_opportunities": 65,
            "executed_trades": 8,
            "expectancy_usd": 9.155548712931317,
            "profit_factor": 999999.0,
            "max_drawdown_pct": 0.0,
            "consistency_score": 0.9824000695912412,
            "walk_forward_pass_rate": 0.0,
            "sealed_forward_opportunities": 10,
            "sealed_forward_pass": False,
            "stress_pass_rate": 0.0,
            "parameter_robustness": 0.0,
            "failures": [
                "walk_forward", "sealed_forward", "stress",
                "parameter_robustness",
            ],
            "qualified": False,
        },
    },
]

RAILWAY_PORTFOLIO = {
    "starting_balance": 1000.0,
    "virtual_balance": 97.47,
    "portfolio_value": 97.47,
    "realized_pnl_usd": -902.48,
    "total_pnl_usd": -902.53,
    "unrealized_pnl_usd": 0.0,
    "closed_trade_count": 111,
    "win_rate_pct": 54.05,
    "open_positions": [],
    "closed_trades": [],
    "source_snapshot_at": RAILWAY_SNAPSHOT_AT,
}

RAILWAY_SCANNER = {
    "status": "ARCHIVED_RAILWAY_SNAPSHOT",
    "last_scan_at": RAILWAY_SNAPSHOT_AT,
    "tokens": [
        {
            "name": "dogwifcap", "symbol": "cap",
            "price": 0.000005341, "liquidity_usd": 4696.30,
            "volume_24h_usd": 321996.65, "buys_24h": 3906,
            "sells_24h": 3206, "score": 50,
        },
        {
            "name": "Mamesuke", "symbol": "豆助",
            "price": 0.000005888, "liquidity_usd": 4986.22,
            "volume_24h_usd": 13164.03, "buys_24h": 165,
            "sells_24h": 125, "score": 35,
        },
        {
            "name": "Virtualz", "symbol": "VIRTUALZ",
            "price": 0.000008679, "liquidity_usd": 6685.27,
            "volume_24h_usd": 456013.94, "buys_24h": 4095,
            "sells_24h": 4178, "score": 0,
        },
    ],
}

RAILWAY_DAILY = {
    # Runtime logs prove the daily stop-loss condition was active at -$211.80,
    # but they do not expose the persisted configured TP/SL values themselves.
    # Keep those unknown rather than inventing values from source defaults.
    "daily_pnl": -211.80,
    "take_profit": None,
    "stop_loss": None,
    "active_limit": "stop_loss",
    "source_snapshot_at": RAILWAY_SNAPSHOT_AT,
}

_preview_limits: dict[str, float] | None = None
_preview_emergency = False


def _path(name: str) -> Path:
    return DATA_DIR / name


def _load_json(path: Path, default: Any = None) -> Any:
    try:
        if path.exists():
            with path.open("r", encoding="utf-8") as handle:
                return json.load(handle)
    except (OSError, json.JSONDecodeError):
        pass
    return {} if default is None else default


def _control_password() -> str | None:
    override = app.config.get("CONTROL_PASSWORD_OVERRIDE")
    if isinstance(override, str) and override:
        return override
    value = os.environ.get("CONTROL_PASSWORD")
    return value if value else None


def verify_control_password(candidate: Any) -> bool:
    expected = _control_password()
    return bool(
        expected
        and isinstance(candidate, str)
        and hmac.compare_digest(candidate, expected)
    )


def _require_password(payload: dict[str, Any]):
    if _control_password() is None:
        return jsonify({
            "ok": False,
            "error": "CONTROL_PASSWORD is not configured on this host.",
        }), 503
    if not verify_control_password(payload.get("password")):
        return jsonify({"ok": False, "error": "Unauthorized"}), 401
    return None


def _portfolio() -> dict[str, Any]:
    if AUTHORITATIVE_DATA:
        payload = _load_json(_path("paper_trade_history.json"), {})
        if isinstance(payload, dict) and payload:
            return payload
    return dict(RAILWAY_PORTFOLIO)


def _scanner() -> dict[str, Any]:
    if AUTHORITATIVE_DATA:
        payload = _load_json(_path("scanner_state.json"), {})
        if isinstance(payload, dict) and payload:
            return payload
    return dict(RAILWAY_SCANNER)


def _closed_trades() -> list[dict[str, Any]]:
    portfolio = _portfolio()
    value = portfolio.get("closed_trades")
    return value if isinstance(value, list) else []


def _money_metric_summary() -> dict[str, Any]:
    portfolio = _portfolio()
    closed = _closed_trades()
    pnl = [
        float(x.get("realized_pnl_usd") or x.get("pnl_usd") or 0.0)
        for x in closed if isinstance(x, dict)
    ]
    wins = [v for v in pnl if v > 0]
    losses = [v for v in pnl if v < 0]
    realized = sum(pnl)
    if not closed:
        realized = float(
            portfolio.get("realized_pnl_usd")
            or portfolio.get("total_realized_pnl")
            or 0.0
        )
    win_rate = (
        len(wins) / (len(wins) + len(losses)) * 100.0
        if wins or losses
        else float(portfolio.get("win_rate_pct") or 0.0)
    )
    gross_profit = sum(wins)
    gross_loss = abs(sum(losses))
    profit_factor = (
        gross_profit / gross_loss
        if gross_loss > 0
        else (math.inf if gross_profit > 0 else None)
    )
    return {
        "total_trades": int(
            portfolio.get("closed_trade_count")
            or portfolio.get("total_closed_trades")
            or len(closed)
        ),
        "realized_pnl_usd": realized,
        "win_rate": win_rate,
        "profit_factor": profit_factor,
        "best_trade_usd": max(pnl) if pnl else None,
        "worst_trade_usd": min(pnl) if pnl else None,
    }


def _daily_limits_payload() -> dict[str, Any]:
    if AUTHORITATIVE_DATA:
        try:
            from python.daily_limits import (
                calculate_daily_realized_pnl,
                check_daily_limit,
                get_daily_limits,
            )
            closed = _closed_trades()
            limits = get_daily_limits()
            return {
                "success": True,
                "daily_pnl": calculate_daily_realized_pnl(closed),
                "take_profit": float(limits["take_profit"]),
                "stop_loss": float(limits["stop_loss"]),
                "active_limit": check_daily_limit(closed),
                "simulation_only": True,
                "source": "persistent_volume",
            }
        except Exception:
            pass

    base = dict(RAILWAY_DAILY)
    if _preview_limits is not None:
        base.update(_preview_limits)
        if base["daily_pnl"] >= base["take_profit"]:
            base["active_limit"] = "take_profit"
        elif base["daily_pnl"] <= base["stop_loss"]:
            base["active_limit"] = "stop_loss"
        else:
            base["active_limit"] = None
    base.update({
        "success": True,
        "simulation_only": True,
        "source": "railway_history",
    })
    return base


def _emergency_active() -> bool:
    if AUTHORITATIVE_DATA:
        try:
            from python.emergency_stop import is_emergency_stop_active
            return bool(is_emergency_stop_active())
        except Exception:
            return True
    return bool(_preview_emergency)


def _control_state() -> dict[str, Any]:
    emergency = _emergency_active()
    daily = _daily_limits_payload()
    active_limit = daily.get("active_limit")
    if emergency:
        state = "EMERGENCY_STOPPED"
    elif active_limit == "take_profit":
        state = "DAILY_TP_HIT"
    elif active_limit == "stop_loss":
        state = "DAILY_STOP_LOSS_HIT"
    elif AUTHORITATIVE_DATA:
        state = "RUNNING"
    else:
        state = "RAILWAY_HISTORY"
    return {
        "state": state,
        "emergency_stop": emergency,
        "daily_limit": active_limit,
        "daily_pnl": daily.get("daily_pnl"),
        "take_profit": daily.get("take_profit"),
        "stop_loss": daily.get("stop_loss"),
        "password_configured": _control_password() is not None,
        "authoritative_data": AUTHORITATIVE_DATA,
        "data_source": (
            "persistent_volume" if AUTHORITATIVE_DATA
            else "railway_history"
        ),
        "snapshot_at": None if AUTHORITATIVE_DATA else RAILWAY_SNAPSHOT_AT,
    }


def _railway_hq_snapshot() -> dict[str, Any]:
    counts: dict[str, int] = {}
    for row in RAILWAY_TOP5:
        status = str(row.get("status") or "UNKNOWN")
        counts[status] = counts.get(status, 0) + 1
    return {
        "version": "phase24_command_center_railway_history_v1",
        "status": "RAILWAY_HISTORY",
        "research_only": True,
        "automatic_champion_switching": False,
        "current_phase": 24,
        "cycle_count": RAILWAY_FOUNDRY_CYCLE,
        "strategy_count": 20,
        "evolvable_variable_count": 55,
        "lifecycle_counts": counts,
        "top_candidates": RAILWAY_TOP5,
        "top_discoveries": [],
        "source_snapshot_at": RAILWAY_SNAPSHOT_AT,
    }


@app.after_request
def no_store_preview(response):
    # This is an operations dashboard; stale HTML/control state is worse than
    # a tiny cache saving. Keep browser refreshes deterministic during review.
    response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
    response.headers["Pragma"] = "no-cache"
    response.headers["Expires"] = "0"
    return response


@app.get("/")
def index():
    return send_file(ROOT / "command_center" / "index.html")


@app.get("/command-center/assets/<path:filename>")
def command_center_asset(filename):
    return send_from_directory(ROOT / "command_center" / "assets", filename)


@app.get("/health")
def health():
    return jsonify({
        "status": "healthy",
        "mode": "command_center_preview",
        "simulation_only": True,
        "authoritative_data": AUTHORITATIVE_DATA,
        "data_source": (
            "persistent_volume" if AUTHORITATIVE_DATA
            else "railway_history"
        ),
        "snapshot_at": None if AUTHORITATIVE_DATA else RAILWAY_SNAPSHOT_AT,
    })


@app.get("/api/control-status")
def control_status():
    return jsonify(_control_state())


@app.get("/api/data")
def data():
    return jsonify({
        "scanner": _scanner(),
        "portfolio": _portfolio(),
        "data_source": (
            "persistent_volume" if AUTHORITATIVE_DATA
            else "railway_history"
        ),
    })


@app.get("/api/execution-metrics")
def execution():
    if AUTHORITATIVE_DATA:
        try:
            from python.execution_simulator import summarize_execution_history
            result = summarize_execution_history()
            if isinstance(result, dict):
                result.update(_money_metric_summary())
                return jsonify(result)
        except Exception:
            pass
    return jsonify({
        **_money_metric_summary(),
        "total_fees_usd": None,
        "today_trades": None,
        "source": "railway_history",
    })


@app.get("/api/foundry/strategy-hq")
def strategy_hq():
    if AUTHORITATIVE_DATA:
        try:
            from python.foundry_strategy_hq import build_strategy_hq_snapshot
            payload = build_strategy_hq_snapshot(
                _path("foundry_strategy_store.json")
            )
            if isinstance(payload, dict):
                payload["source"] = "persistent_volume"
                return jsonify(payload)
        except Exception:
            pass
    return jsonify(_railway_hq_snapshot())


@app.get("/api/foundry/strategy/<strategy_id>")
def foundry_strategy_detail(strategy_id):
    if not AUTHORITATIVE_DATA:
        row = next(
            (x for x in RAILWAY_TOP5 if x["strategy_id"] == strategy_id),
            None,
        )
        if row is None:
            return jsonify({"ok": False, "error": "Strategy not found."}), 404
        return jsonify({**row, "source": "railway_history"})
    try:
        from python.foundry_champion_control import view_complete_strategy
        return jsonify(view_complete_strategy(
            _path("foundry_strategy_store.json"),
            strategy_id,
        ))
    except KeyError:
        return jsonify({"ok": False, "error": "Strategy not found."}), 404
    except Exception as exc:
        return jsonify({"ok": False, "error": str(exc)}), 500


@app.post("/api/foundry/activate")
def foundry_strategy_activate():
    payload = request.get_json(silent=True) or {}
    denied = _require_password(payload)
    if denied is not None:
        return denied
    if str(payload.get("confirmation") or "") != "USE THIS STRATEGY":
        return jsonify({
            "ok": False,
            "error": "exact confirmation required: USE THIS STRATEGY",
        }), 400

    strategy_id = str(payload.get("strategy_id") or "").strip()
    if not AUTHORITATIVE_DATA:
        row = next(
            (x for x in RAILWAY_TOP5 if x["strategy_id"] == strategy_id),
            None,
        )
        if row is None:
            return jsonify({"ok": False, "error": "Strategy not found."}), 404
        if row.get("status") != "QUALIFIED":
            return jsonify({
                "ok": False,
                "error": "only QUALIFIED strategies may be activated",
            }), 400
        return jsonify({
            "ok": False,
            "error": (
                "Railway history is read-only. Promotion becomes active after "
                "the persistent /data volume is attached on the target host."
            ),
        }), 409

    try:
        from python.foundry_champion_control import activate_foundry_champion
        result = activate_foundry_champion(
            store_path=_path("foundry_strategy_store.json"),
            strategy_id=strategy_id,
            activation_path=_path("foundry_active_champion.json"),
            password_ok=True,
            confirmation="USE THIS STRATEGY",
        )
        return jsonify({"ok": True, "activation": result})
    except (PermissionError, ValueError, KeyError) as exc:
        return jsonify({"ok": False, "error": str(exc)}), 400
    except Exception as exc:
        return jsonify({"ok": False, "error": str(exc)}), 500


@app.post("/api/foundry/rollback")
def foundry_strategy_rollback():
    payload = request.get_json(silent=True) or {}
    denied = _require_password(payload)
    if denied is not None:
        return denied
    if str(payload.get("confirmation") or "") != "ROLLBACK":
        return jsonify({
            "ok": False,
            "error": "Exact ROLLBACK confirmation is required.",
        }), 400
    if not AUTHORITATIVE_DATA:
        return jsonify({
            "ok": False,
            "error": (
                "Railway history is read-only. Rollback becomes active after "
                "the persistent /data volume is attached on the target host."
            ),
        }), 409
    try:
        from python.foundry_champion_control import rollback_foundry_champion
        result = rollback_foundry_champion(
            activation_path=_path("foundry_active_champion.json"),
            password_ok=True,
            confirmation="ROLLBACK",
        )
        return jsonify({"ok": True, "activation": result})
    except (PermissionError, ValueError, FileNotFoundError, json.JSONDecodeError) as exc:
        return jsonify({"ok": False, "error": str(exc)}), 400
    except Exception as exc:
        return jsonify({"ok": False, "error": str(exc)}), 500


@app.route("/api/daily-limits", methods=["GET", "POST"])
def daily_limits():
    global _preview_limits
    if request.method == "POST":
        payload = request.get_json(silent=True) or {}
        denied = _require_password(payload)
        if denied is not None:
            return denied
        try:
            take_profit = float(payload.get("take_profit"))
            stop_loss = float(payload.get("stop_loss"))
            if not math.isfinite(take_profit) or take_profit <= 0:
                raise ValueError("Daily take profit must be greater than $0.")
            if not math.isfinite(stop_loss) or stop_loss >= 0:
                raise ValueError("Daily stop loss must be below $0.")

            if AUTHORITATIVE_DATA:
                from python.daily_limits import update_daily_limits
                update_daily_limits(take_profit, stop_loss)
            else:
                _preview_limits = {
                    "take_profit": take_profit,
                    "stop_loss": stop_loss,
                }
        except (TypeError, ValueError) as exc:
            return jsonify({"ok": False, "error": str(exc)}), 400
        except Exception as exc:
            return jsonify({"ok": False, "error": str(exc)}), 500

    return jsonify(_daily_limits_payload())


@app.get("/api/emergency-stop/status")
def emergency():
    return jsonify({
        "emergency_stop": _emergency_active(),
        "simulation_only": True,
        "source": (
            "persistent_volume" if AUTHORITATIVE_DATA
            else "preview_control_overlay"
        ),
    })


@app.post("/api/emergency-stop/activate")
def emergency_activate():
    global _preview_emergency
    payload = request.get_json(silent=True) or {}
    denied = _require_password(payload)
    if denied is not None:
        return denied
    try:
        if AUTHORITATIVE_DATA:
            from python.emergency_stop import activate_emergency_stop
            activate_emergency_stop()
        else:
            _preview_emergency = True
        return jsonify({
            "ok": True,
            "emergency_stop": True,
            "simulation_only": True,
        })
    except Exception as exc:
        return jsonify({"ok": False, "error": str(exc)}), 500


@app.post("/api/emergency-stop/resume")
def emergency_resume():
    global _preview_emergency
    payload = request.get_json(silent=True) or {}
    denied = _require_password(payload)
    if denied is not None:
        return denied
    try:
        if AUTHORITATIVE_DATA:
            from python.emergency_stop import deactivate_emergency_stop
            deactivate_emergency_stop()
        else:
            _preview_emergency = False
        return jsonify({
            "ok": True,
            "emergency_stop": False,
            "simulation_only": True,
        })
    except Exception as exc:
        return jsonify({"ok": False, "error": str(exc)}), 500


@app.get("/api/champion-status")
def champion():
    if AUTHORITATIVE_DATA:
        try:
            from python.champion_dashboard_status import build_champion_dashboard_status
            return jsonify(build_champion_dashboard_status())
        except Exception:
            pass
    return jsonify({
        "available": True,
        "read_only": True,
        "champion": {
            "configured": True,
            "champion_version": "strategy_16",
            "parameters": {"score_threshold": 60},
        },
        "safety": {
            "automatic_champion_promotion_allowed": False,
            "unattended_promotion_allowed": False,
            "real_money_execution_allowed": False,
            "automatic_rollback_allowed": False,
            "rollback_requires_manual_approval": True,
        },
        "source": "railway_history",
    })


@app.get("/api/multi-timeframe-momentum")
def momentum():
    if AUTHORITATIVE_DATA:
        try:
            from python.multi_timeframe_momentum import status
            return jsonify(status())
        except Exception:
            pass
    return jsonify({
        "tracked_tokens": 3,
        "market_summary": {"bullish": 0, "bearish": 0, "neutral": 0, "collecting": 3},
        "tokens": [],
        "source": "railway_history",
    })


@app.get("/api/liquidity-quality")
def liquidity():
    if AUTHORITATIVE_DATA:
        try:
            from python.liquidity_quality_intelligence import status
            return jsonify(status(limit=25))
        except Exception:
            pass
    return jsonify({
        "tracked_tokens": 3,
        "grade_summary": {"EXCELLENT": 0, "GOOD": 0, "FAIR": 0, "POOR": 3},
        "tokens": [],
        "source": "railway_history",
    })


@app.get("/api/market-regime-intelligence")
def regime():
    if AUTHORITATIVE_DATA:
        try:
            from python.market_regime_intelligence import status
            return jsonify(status())
        except Exception:
            pass
    return jsonify({
        "current": {"current_regime": "collecting"},
        "source": "railway_history",
    })


@app.get("/api/token-risk-intelligence")
def token_risk():
    if AUTHORITATIVE_DATA:
        try:
            from python.token_risk_intelligence import build_token_risk_intelligence
            return jsonify(build_token_risk_intelligence(DATA_DIR))
        except Exception:
            pass
    return jsonify({
        "tracked_tokens": 3,
        "classification_counts": {"PASS": 0, "WARN": 0, "BLOCK": 0},
        "source": "railway_history",
    })


@app.get("/api/phase21-research")
def research():
    if AUTHORITATIVE_DATA:
        try:
            from python.phase21_overnight_research import status
            return jsonify(status())
        except Exception:
            pass
    return jsonify({
        "status": "ARCHIVED",
        "cycle_count": RAILWAY_FOUNDRY_CYCLE,
        "candidates_evaluated": 20,
        "source": "railway_history",
    })


@app.get("/api/walk-forward-overfitting")
def walk_forward():
    return jsonify({
        "status": "READY" if AUTHORITATIVE_DATA else "ARCHIVED",
        "pass_rate": None,
        "source": (
            "persistent_volume" if AUTHORITATIVE_DATA
            else "railway_history"
        ),
    })


@app.get("/api/experiment-database")
def experiments():
    return jsonify({
        "available": True,
        "status": "READ_ONLY",
        "experiment_revision_count": None,
        "safety": {"real_money_execution_allowed": False},
        "source": (
            "persistent_volume" if AUTHORITATIVE_DATA
            else "railway_history"
        ),
    })


@app.get("/api/historical-data")
def historical():
    if AUTHORITATIVE_DATA:
        try:
            from python.historical_data_status import build_historical_data_status
            return jsonify(build_historical_data_status())
        except Exception:
            pass
    return jsonify({
        "status": "RAILWAY_HISTORY",
        "dataset_count": None,
        "verified_count": None,
        "source_snapshot_at": RAILWAY_SNAPSHOT_AT,
    })


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5050, debug=False)
