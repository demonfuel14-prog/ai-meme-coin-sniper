from flask import Flask, jsonify, make_response, render_template_string, request
from python.phase23_evolution_engine import (
    status as phase23_status,
    promote_top5_strategy as phase23_promote_top5,
)
from pathlib import Path
from python.storage_paths import data_path
import json
import os
import hmac
from dotenv import load_dotenv

from python.execution_simulator import (
    summarize_execution_history,
)

from python.challenger_testing import (
    load_experiment_history,
    compare_final_test_performance,
)

from python.challenger_testing import (
    load_challenger_test_state,
    summarize_experiment_history,
)
from python.experiment_dashboard import (
    build_experiment_dashboard_snapshot,
)

from python.champion_challenger import (
    summarize_shadow_performance,
    get_validation_run_status,
    get_challenger_evaluation_report,
)

load_dotenv()

CONTROL_PASSWORD = os.getenv("CONTROL_PASSWORD")


def verify_control_password(candidate):
    """Validate protected dashboard actions with CONTROL_PASSWORD."""
    if not CONTROL_PASSWORD:
        return False

    if not isinstance(candidate, str):
        return False

    return hmac.compare_digest(
        candidate,
        CONTROL_PASSWORD,
    )


from python.learning_history import (
    LearningHistoryPersistenceError,
    load_learning_history,
)

from python.emergency_stop import (
    activate_emergency_stop,
    deactivate_emergency_stop,
    is_emergency_stop_active,
)

from python.daily_limits import (
    calculate_daily_realized_pnl,
    check_daily_limit,
    get_daily_limits,
    update_daily_limits,
)

from python.experiment_database_dashboard import (
    build_experiment_database_dashboard_status,
)


from python.historical_data_status import build_historical_data_status

from python.phase21_overnight_research import status as phase21_research_status
from python.foundry_strategy_hq import build_strategy_hq_snapshot
from python.foundry_champion_control import (
    view_complete_strategy,
    compare_with_current_champion,
    activate_foundry_champion,
    rollback_foundry_champion,
)

app = Flask(__name__)


# PHASE24_DASHBOARD_STABILITY_BEGIN
# PHASE24_STALE_WHILE_REVALIDATE_V2
#
# Read-only dashboard status cache.
#
# First valid snapshot:
#     calculated synchronously.
#
# Fresh snapshot:
#     returned immediately.
#
# Expired snapshot:
#     stale snapshot returned immediately while a bounded
#     background worker recalculates the next snapshot.
#
# Only two dashboard calculations may run in the background.
#
# This cache has no trading, Champion, promotion, wallet,
# execution, or paper-history authority.

import concurrent.futures as _phase24_concurrent_futures
import functools as _phase24_functools
import threading as _phase24_threading
import time as _phase24_time

from flask import make_response as _phase24_make_response


_PHASE24_DASHBOARD_CACHE_TTL_SECONDS = 180.0

_PHASE24_DASHBOARD_REFRESH_WORKERS = 2

_PHASE24_DASHBOARD_REFRESH_EXECUTOR = (
    _phase24_concurrent_futures.ThreadPoolExecutor(
        max_workers=(
            _PHASE24_DASHBOARD_REFRESH_WORKERS
        ),
        thread_name_prefix=(
            "phase24-dashboard-refresh"
        ),
    )
)


def _phase24_cached_route(
    ttl_seconds=(
        _PHASE24_DASHBOARD_CACHE_TTL_SECONDS
    ),
):
    def decorator(func):

        condition = _phase24_threading.Condition(
            _phase24_threading.RLock()
        )

        state = {
            "response": None,
            "expires_at": 0.0,
            "refreshing": False,
            "last_refresh_error": None,
        }

        def clone_cached_response(
            cached,
            cache_state,
        ):
            body, status, headers = cached

            response = _phase24_make_response(
                body,
                status,
                headers,
            )

            response.headers[
                "X-Phase24-Cache"
            ] = cache_state

            response.headers[
                "Cache-Control"
            ] = "no-store"

            return response

        def calculate_snapshot(
            args,
            kwargs,
        ):
            response = _phase24_make_response(
                func(
                    *args,
                    **kwargs,
                )
            )

            if not (
                200
                <= response.status_code
                < 300
            ):
                raise RuntimeError(
                    "Phase 24 dashboard provider "
                    "returned HTTP "
                    + str(
                        response.status_code
                    )
                )

            headers = [
                (key, value)
                for key, value
                in response.headers.items()
                if key.lower()
                not in {
                    "content-length",
                    "x-phase24-cache",
                }
            ]

            return (
                response.get_data(),
                response.status_code,
                headers,
            )

        def background_refresh(
            args,
            kwargs,
        ):
            try:
                with app.app_context():
                    snapshot = (
                        calculate_snapshot(
                            args,
                            kwargs,
                        )
                    )

                with condition:
                    state[
                        "response"
                    ] = snapshot

                    state[
                        "expires_at"
                    ] = (
                        _phase24_time.monotonic()
                        + float(
                            ttl_seconds
                        )
                    )

                    state[
                        "last_refresh_error"
                    ] = None

            except Exception as exc:
                with condition:
                    state[
                        "last_refresh_error"
                    ] = repr(exc)

            finally:
                with condition:
                    state[
                        "refreshing"
                    ] = False

                    condition.notify_all()

        @_phase24_functools.wraps(func)
        def wrapped(
            *args,
            **kwargs,
        ):
            now = _phase24_time.monotonic()

            with condition:
                cached = state[
                    "response"
                ]

                # Fresh snapshot.
                if (
                    cached is not None
                    and now
                    < state[
                        "expires_at"
                    ]
                ):
                    return clone_cached_response(
                        cached,
                        "HIT",
                    )

                # Expired snapshot.
                #
                # Return stale data immediately. Never make
                # a Waitress request thread wait for the
                # expensive recalculation.
                if cached is not None:
                    if not state[
                        "refreshing"
                    ]:
                        state[
                            "refreshing"
                        ] = True

                        try:
                            _PHASE24_DASHBOARD_REFRESH_EXECUTOR.submit(
                                background_refresh,
                                args,
                                kwargs,
                            )
                        except Exception:
                            state[
                                "refreshing"
                            ] = False

                            raise

                    return clone_cached_response(
                        cached,
                        "STALE",
                    )

                # First-ever snapshot.
                #
                # Single-flight prevents duplicate cold
                # calculations for this route.
                if state[
                    "refreshing"
                ]:
                    deadline = (
                        _phase24_time.monotonic()
                        + 90.0
                    )

                    while (
                        state[
                            "response"
                        ] is None
                        and state[
                            "refreshing"
                        ]
                    ):
                        remaining = (
                            deadline
                            - _phase24_time.monotonic()
                        )

                        if remaining <= 0:
                            break

                        condition.wait(
                            timeout=remaining
                        )

                    cached = state[
                        "response"
                    ]

                    if cached is not None:
                        return clone_cached_response(
                            cached,
                            "COLD-SHARED",
                        )

                    return _phase24_make_response(
                        {
                            "status": "warming",
                            "error": (
                                "Phase 24 dashboard "
                                "snapshot is still warming."
                            ),
                        },
                        503,
                    )

                state[
                    "refreshing"
                ] = True

            # Cold computation happens outside the cache lock.
            try:
                snapshot = calculate_snapshot(
                    args,
                    kwargs,
                )

            except Exception:
                with condition:
                    state[
                        "refreshing"
                    ] = False

                    condition.notify_all()

                raise

            with condition:
                state[
                    "response"
                ] = snapshot

                state[
                    "expires_at"
                ] = (
                    _phase24_time.monotonic()
                    + float(
                        ttl_seconds
                    )
                )

                state[
                    "refreshing"
                ] = False

                state[
                    "last_refresh_error"
                ] = None

                condition.notify_all()

            return clone_cached_response(
                snapshot,
                "MISS",
            )

        wrapped._phase24_cache_state = state
        wrapped._phase24_cache_condition = condition

        return wrapped

    return decorator

# PHASE24_DASHBOARD_STABILITY_END

BASE_DIR = Path(__file__).parent
SCANNER_STATE = data_path(
    "scanner_state.json"
)

PAPER_HISTORY = data_path(
    "paper_trade_history.json"
)


def load_json(path):
    try:
        if path.exists():
            with path.open("r", encoding="utf-8") as file:
                return json.load(file)
    except (OSError, json.JSONDecodeError):
        pass
    return {}


@app.route("/api/data")
def api_data():
    scanner = load_json(SCANNER_STATE)
    portfolio = load_json(PAPER_HISTORY)

    return jsonify({
        "scanner": scanner,
        "portfolio": portfolio,
    })


@app.route("/api/execution-metrics")
def execution_metrics():
    return jsonify(
        summarize_execution_history()
    )


@app.route("/api/champion-status")
def champion_status_data():
    """
    Read-only Phase 5 Champion/promotion/rollback status.

    This endpoint exposes validated status only. It cannot
    promote, roll back, or mutate the canonical Champion.
    """
    from flask import jsonify

    try:
        from python.champion_dashboard_status import (
            build_champion_dashboard_status,
        )

        payload = (
            build_champion_dashboard_status()
        )

        return jsonify(payload)

    except Exception:
        app.logger.exception(
            "Phase 5 Champion status read failed."
        )

        return jsonify(
            {
                "available": False,
                "read_only": True,
                "status": "INTEGRITY_OR_LOAD_ERROR",
                "champion": {
                    "configured": False,
                    "champion_version": None,
                    "parameters": None,
                    "parameters_fingerprint": None,
                },
                "promotion": {
                    "history_count": 0,
                    "latest": None,
                    "recovery": None,
                },
                "rollback": {
                    "snapshot_available": False,
                    "snapshot_count": 0,
                    "latest_snapshot": None,
                    "history_count": 0,
                    "latest": None,
                },
                "safety": {
                    "automatic_champion_promotion_allowed": False,
                    "unattended_promotion_allowed": False,
                    "real_money_execution_allowed": False,
                    "automatic_rollback_allowed": False,
                    "rollback_requires_manual_approval": True,
                },
            }
        ), 503


@app.route("/api/champion-challenger")
def champion_challenger_data():
    history = load_experiment_history()

    if not history:
        return jsonify({
            "available": False,
            "message": (
                "No completed realistic "
                "Champion/Challenger experiment found."
            ),
        })

    latest = history[-1]

    champion = latest.get(
        "test_champion_summary",
        {},
    )
    challenger = latest.get(
        "challenger_summary",
        {},
    )
    comparison = compare_final_test_performance(
        champion,
        challenger
    )
    sample = latest.get(
        "observation_sample",
        {},
    )

    champion_closed = champion.get(
        "closed_trades",
        [],
    )
    challenger_closed = challenger.get(
        "closed_trades",
        [],
    )

    champion_pnl = float(
        champion.get("total_pnl", 0.0)
    )
    challenger_pnl = float(
        challenger.get("total_pnl", 0.0)
    )

    return jsonify({
        "available": True,
        "test_id": latest.get("test_id"),
        "status": latest.get("status"),
        "decision": latest.get("decision"),
        "promotion_status": latest.get(
            "promotion_status"
        ),
        "automatic_promotion_allowed": (
            latest.get(
                "automatic_promotion_allowed",
                False,
            )
        ),
        "champion_version": latest.get(
            "champion_version"
        ),
        "challenger_version": latest.get(
            "challenger_version"
        ),
        "champion": {
            "closed_trades": len(
                champion_closed
            ),
            "total_pnl_usd": champion_pnl,
            "win_rate": float(
                champion.get("win_rate", 0.0)
            ),
            "profit_factor": champion.get(
                "profit_factor"
            ),
        },
        "challenger": {
            "closed_trades": len(
                challenger_closed
            ),
            "total_pnl_usd": challenger_pnl,
            "win_rate": float(
                challenger.get("win_rate", 0.0)
            ),
            "profit_factor": challenger.get(
                "profit_factor"
            ),
        },
        "pnl_delta_usd": (
            challenger_pnl - champion_pnl
        ),
        "observations": sample.get(
            "observations",
            0,
        ),
        "minimum_observations": sample.get(
            "minimum_observations",
            0,
        ),
        "comparison_improvements": (
            comparison.get(
                "improvements",
                0,
            )
        ),
        "required_improvements": (
            comparison.get(
                "required_improvements",
                2,
            )
        ),
        "challenger_passed_rule": (
            comparison.get(
                "challenger_beats_champion",
                False,
            )
        ),
    })

@app.route("/api/learning-engine")
def learning_engine_data():
    """Return a read-only summary of persisted learning history."""

    try:
        history = load_learning_history()
    except LearningHistoryPersistenceError:
        return jsonify({
            "available": False,
            "evaluation_count": 0,
            "message": (
                "Learning Engine history "
                "is unavailable."
            ),
        }), 503

    if not history:
        return jsonify({
            "available": False,
            "evaluation_count": 0,
            "message": (
                "No Learning Engine evaluation "
                "history found."
            ),
        })

    latest = history[-1]

    proposal_evidence = latest.get(
        "proposal_evidence",
        {},
    )

    evidence = {
        "version": proposal_evidence.get(
            "version"
        ),
        "ready": proposal_evidence.get(
            "ready",
            False,
        ),
        "development_rows": proposal_evidence.get(
            "development_rows",
            0,
        ),
        "champion_rows": proposal_evidence.get(
            "champion_rows",
            0,
        ),
        "usable_outcome_rows": proposal_evidence.get(
            "usable_outcome_rows",
            0,
        ),
        "wins": proposal_evidence.get(
            "wins",
            0,
        ),
        "losses": proposal_evidence.get(
            "losses",
            0,
        ),
        "breakevens": proposal_evidence.get(
            "breakevens",
            0,
        ),
        "invalid_outcome_rows": proposal_evidence.get(
            "invalid_outcome_rows",
            0,
        ),
        "minimum_champion_development_rows": (
            proposal_evidence.get(
                "minimum_champion_development_rows",
                0,
            )
        ),
        "minimum_usable_outcome_rows": (
            proposal_evidence.get(
                "minimum_usable_outcome_rows",
                0,
            )
        ),
        "minimum_win_rows": proposal_evidence.get(
            "minimum_win_rows",
            0,
        ),
        "minimum_loss_rows": proposal_evidence.get(
            "minimum_loss_rows",
            0,
        ),
        "blocking_reasons": proposal_evidence.get(
            "blocking_reasons",
            [],
        ),
    }

    return jsonify({
        "available": True,
        "evaluation_count": len(history),
        "history_id": latest.get(
            "history_id"
        ),
        "recorded_at": latest.get(
            "recorded_at"
        ),
        "champion_version": latest.get(
            "champion_version"
        ),
        "current_parameters": latest.get(
            "current_parameters",
            {},
        ),
        "selection_dataset_fingerprint": (
            latest.get(
                "selection_dataset_fingerprint"
            )
        ),
        "result": latest.get(
            "result"
        ),
        "proposal_id": latest.get(
            "proposal_id"
        ),
        "evidence": evidence,
    })



@app.route("/api/experiment-database")
def experiment_database_status():
    return jsonify(
        build_experiment_database_dashboard_status()
    )


@app.route("/api/phase4-experiment")
def phase4_experiment_status():
    state = (
        load_challenger_test_state()
    )

    history = (
        load_experiment_history()
    )

    latest = (
        history[-1]
        if history
        else None
    )

    history_summary = (
        summarize_experiment_history()
    )

    snapshot = (
        build_experiment_dashboard_snapshot(
            state=state,
            history_summary=(
                history_summary
            ),
            latest_result=latest,
        )
    )

    return jsonify(
        snapshot
    )


@app.route("/api/validation-status")
def validation_status():
    return jsonify(get_validation_run_status())

@app.route(
    "/api/daily-limits",
    methods=["GET", "POST"],
)
def daily_limits_status():
    if request.method == "POST":
        data = (
            request.get_json(
                silent=True
            )
            or {}
        )

        if not verify_control_password(
            data.get("password")
        ):
            return jsonify({
                "success": False,
                "error": "Unauthorized",
            }), 401

        try:
            update_daily_limits(
                take_profit=data.get(
                    "take_profit"
                ),
                stop_loss=data.get(
                    "stop_loss"
                ),
            )

        except (
            TypeError,
            ValueError,
        ) as error:
            return jsonify({
                "success": False,
                "error": str(error),
            }), 400

        except OSError:
            return jsonify({
                "success": False,
                "error": (
                    "Daily limits could "
                    "not be saved."
                ),
            }), 500

    portfolio = load_json(
        PAPER_HISTORY
    )

    closed_trades = portfolio.get(
        "closed_trades",
        [],
    )

    limits = get_daily_limits()

    daily_pnl = (
        calculate_daily_realized_pnl(
            closed_trades
        )
    )

    active_limit = check_daily_limit(
        closed_trades
    )

    return jsonify({
        "success": True,
        "daily_pnl": daily_pnl,
        "take_profit": (
            limits["take_profit"]
        ),
        "stop_loss": (
            limits["stop_loss"]
        ),
        "active_limit": active_limit,
        "simulation_only": True,
    })


@app.route("/api/phase21-research")
def phase21_research_dashboard_data():
    return jsonify(phase21_research_status())


@app.route("/phase23/evolution")
def phase23_evolution_status():
    return jsonify(phase23_status())


@app.route("/api/foundry/strategy-hq")
def foundry_strategy_hq_status():
    return jsonify(build_strategy_hq_snapshot())


@app.route("/api/foundry/strategy/<strategy_id>")
def foundry_strategy_detail(strategy_id):
    try:
        return jsonify(view_complete_strategy(data_path("foundry_strategy_store.json"), strategy_id))
    except KeyError:
        return jsonify({"ok": False, "error": "Strategy not found."}), 404

@app.route("/api/foundry/strategy/<strategy_id>/compare")
def foundry_strategy_compare(strategy_id):
    try:
        candidate = view_complete_strategy(data_path("foundry_strategy_store.json"), strategy_id)
    except KeyError:
        return jsonify({"ok": False, "error": "Strategy not found."}), 404
    active_path = data_path("foundry_active_champion.json")
    current = {"strategy_id": "CURRENT_PRODUCTION_CHAMPION", "qualification": {"score": 0.0}}
    if Path(active_path).exists():
        try:
            active = json.loads(Path(active_path).read_text(encoding="utf-8"))
            current = active.get("strategy") or current
        except Exception:
            pass
    return jsonify(compare_with_current_champion(candidate, current))

@app.route("/api/foundry/activate", methods=["POST"])
def foundry_strategy_activate():
    data = request.get_json(silent=True) or {}
    try:
        result = activate_foundry_champion(
            store_path=data_path("foundry_strategy_store.json"),
            strategy_id=str(data.get("strategy_id") or "").strip(),
            activation_path=data_path("foundry_active_champion.json"),
            password_ok=verify_control_password(data.get("password")),
            confirmation=str(data.get("confirmation") or ""),
        )
        return jsonify({"ok": True, "activation": result})
    except (PermissionError, ValueError, KeyError) as exc:
        return jsonify({"ok": False, "error": str(exc)}), 400

@app.route("/api/foundry/rollback", methods=["POST"])
def foundry_strategy_rollback():
    data = request.get_json(silent=True) or {}
    try:
        result = rollback_foundry_champion(
            activation_path=data_path("foundry_active_champion.json"),
            password_ok=verify_control_password(data.get("password")),
            confirmation=str(data.get("confirmation") or ""),
        )
        return jsonify({"ok": True, "activation": result})
    except (PermissionError, ValueError, FileNotFoundError, json.JSONDecodeError) as exc:
        return jsonify({"ok": False, "error": str(exc)}), 400


@app.route("/phase23/evolution/promote", methods=["POST"])
def phase23_evolution_promote():
    data = request.get_json(silent=True) or {}
    if not verify_control_password(data.get("password")):
        return jsonify({"ok": False, "error": "Unauthorized"}), 401

    strategy_id = str(data.get("strategy_id") or "").strip()
    confirmation = str(data.get("confirmation") or "").strip()
    if not strategy_id:
        return jsonify({"ok": False, "error": "strategy_id is required"}), 400
    if confirmation != "PROMOTE":
        return jsonify({
            "ok": False,
            "error": "Explicit PROMOTE confirmation is required.",
        }), 400

    try:
        return jsonify(
            phase23_promote_top5(strategy_id, confirmation)
        ), 200
    except ValueError as exc:
        return jsonify({"ok": False, "error": str(exc)}), 400
    except Exception as exc:
        print(
            "Phase 23 manual promotion failed safely:",
            type(exc).__name__,
            str(exc),
        )
        return jsonify({
            "ok": False,
            "error": "Promotion failed safely.",
        }), 500



@app.route("/api/multi-timeframe-momentum")
@_phase24_cached_route()
def multi_timeframe_momentum_dashboard_data():
    from python.multi_timeframe_momentum import (
        status as mtf_status,
    )
    return jsonify(mtf_status())

@app.route("/api/liquidity-quality")
@_phase24_cached_route()
def liquidity_quality_dashboard_data():
    from flask import jsonify
    from python.liquidity_quality_intelligence import (
        status as liquidity_quality_status,
    )

    return jsonify(
        liquidity_quality_status(
            limit=25
        )
    )

@app.route("/api/entry-confirmation")
@_phase24_cached_route()
def entry_confirmation_dashboard_data():
    from flask import jsonify
    from python.entry_confirmation_engine import (
        status as entry_confirmation_status,
    )

    return jsonify(
        entry_confirmation_status(
            limit=25
        )
    )

@app.route("/api/market-regime-intelligence")
@_phase24_cached_route()
def market_regime_intelligence_dashboard_data():
    from flask import jsonify
    from python.market_regime_intelligence import (
        status as market_regime_intelligence_status,
    )

    return jsonify(
        market_regime_intelligence_status()
    )

@app.route("/api/token-risk-intelligence")
@_phase24_cached_route()
def token_risk_intelligence_api():
    """Read-only Phase 24 token-risk research surface."""
    try:
        from python.token_risk_intelligence import (
            build_token_risk_intelligence,
        )

        return jsonify(
            build_token_risk_intelligence()
        )
    except Exception as exc:
        return jsonify(
            {
                "version": "token_risk_intelligence_v1",
                "status": "error",
                "error": (
                    f"{type(exc).__name__}: {exc}"
                ),
                "tracked_tokens": 0,
                "classification_counts": {
                    "PASS": 0,
                    "WARN": 0,
                    "BLOCK": 0,
                },
                "tokens": [],
                "unavailable_checks": [],
                "safety": {
                    "research_only": True,
                    "simulation_only": True,
                    "controls_entries": False,
                    "production_champion_mutation_allowed": False,
                    "automatic_production_promotion_allowed": False,
                    "live_execution_allowed": False,
                    "fabricates_unavailable_onchain_evidence": False,
                },
            }
        )

@app.route("/api/adaptive-exit-research")
@_phase24_cached_route()
def adaptive_exit_research_dashboard_data():
    from flask import jsonify
    from python.adaptive_exit_research import (
        status as adaptive_exit_research_status,
    )

    return jsonify(
        adaptive_exit_research_status()
    )

@app.route("/api/setup-specific-position-sizing")
@_phase24_cached_route()
def setup_specific_position_sizing_dashboard_data():
    from flask import jsonify
    from python.setup_specific_position_sizing import (
        status as setup_specific_position_sizing_status,
    )

    return jsonify(
        setup_specific_position_sizing_status()
    )

@app.route("/api/trade-quality-learning")
@_phase24_cached_route()
def trade_quality_learning_dashboard_data():
    from python.trade_quality_learning import (
        status as trade_quality_learning_status,
    )

    return trade_quality_learning_status()

@app.route("/api/walk-forward-overfitting")
@_phase24_cached_route()
def walk_forward_overfitting_dashboard_data():
    from python.walk_forward_overfitting_protection import (
        status as walk_forward_status,
    )

    return walk_forward_status()

@app.route("/api/profitability-first-evolution")
@_phase24_cached_route()
def profitability_first_evolution_dashboard_data():
    from python.profitability_first_evolution import (
        status as profitability_first_status,
    )

    return profitability_first_status()

@app.route("/")
def dashboard():
    response = make_response(render_template_string(DASHBOARD_HTML))
    response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
    response.headers["Pragma"] = "no-cache"
    response.headers["Expires"] = "0"
    return response

@app.route("/api/emergency-stop/status")
def emergency_stop_status():
    return jsonify({
        "emergency_stop": is_emergency_stop_active()
    })

@app.route("/api/emergency-stop/activate", methods=["POST"])
def emergency_stop_activate():
    data = request.get_json(silent=True) or {}

    if not verify_control_password(data.get("password")):
        return jsonify({
            "success": False,
            "error": "Unauthorized"
        }), 401

    activate_emergency_stop()

    return jsonify({
        "success": True,
        "emergency_stop": True
    })

@app.route("/api/emergency-stop/resume", methods=["POST"])
def emergency_stop_resume():
    data = request.get_json(silent=True) or {}

    if not verify_control_password(data.get("password")):
        return jsonify({
            "success": False,
            "error": "Unauthorized"
        }), 401

    deactivate_emergency_stop()

    return jsonify({
        "success": True,
        "emergency_stop": False
    })


DASHBOARD_HTML = """
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="utf-8">
    <title>AI Meme Coin Sniper</title>
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <meta name="color-scheme" content="dark">

    <style>
        :root {
            --bg: #060a12;
            --bg-soft: #0a101b;
            --panel: rgba(15, 23, 38, 0.88);
            --panel-strong: #111b2c;
            --panel-hover: #142239;
            --border: rgba(125, 157, 204, 0.16);
            --border-strong: rgba(75, 148, 255, 0.30);
            --text: #f5f8ff;
            --muted: #8d9ab0;
            --blue: #4f94ff;
            --blue-strong: #2f7df6;
            --cyan: #52d5ff;
            --green: #4ade9b;
            --red: #ff667d;
            --yellow: #f8c65a;
            --shadow: 0 18px 50px rgba(0, 0, 0, 0.28);
            --radius: 18px;
            --radius-sm: 12px;
        }

        * {
            box-sizing: border-box;
        }

        html {
            background: var(--bg);
            scroll-behavior: smooth;
        }

        body {
            margin: 0;
            min-width: 320px;
            font-family:
                Inter,
                ui-sans-serif,
                system-ui,
                -apple-system,
                BlinkMacSystemFont,
                "Segoe UI",
                sans-serif;
            color: var(--text);
            background:
                radial-gradient(circle at 12% -10%, rgba(47, 125, 246, 0.20), transparent 34rem),
                radial-gradient(circle at 90% 8%, rgba(82, 213, 255, 0.10), transparent 30rem),
                linear-gradient(180deg, #07101d 0%, var(--bg) 32rem);
            min-height: 100vh;
        }

        button,
        input {
            font: inherit;
        }

        button {
            -webkit-tap-highlight-color: transparent;
        }

        .shell {
            width: min(100%, 1680px);
            margin: 0 auto;
            padding: clamp(14px, 2vw, 28px);
        }

        .topbar {
            position: sticky;
            top: 0;
            z-index: 20;
            border-bottom: 1px solid var(--border);
            background: rgba(6, 10, 18, 0.82);
            backdrop-filter: blur(18px);
        }

        .topbar-inner {
            width: min(100%, 1680px);
            margin: 0 auto;
            padding: 14px clamp(14px, 2vw, 28px);
            display: flex;
            align-items: center;
            justify-content: space-between;
            gap: 18px;
        }

        .brand {
            min-width: 0;
            display: flex;
            align-items: center;
            gap: 12px;
        }

        .brand-mark {
            width: 42px;
            height: 42px;
            flex: 0 0 42px;
            display: grid;
            place-items: center;
            border: 1px solid rgba(79, 148, 255, 0.38);
            border-radius: 13px;
            background:
                linear-gradient(145deg, rgba(79, 148, 255, 0.22), rgba(82, 213, 255, 0.08));
            box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.08);
            font-size: 20px;
        }

        .brand-copy {
            min-width: 0;
        }

        .brand-title {
            margin: 0;
            overflow: hidden;
            text-overflow: ellipsis;
            white-space: nowrap;
            font-size: clamp(16px, 2vw, 20px);
            font-weight: 800;
            letter-spacing: -0.02em;
        }

        .brand-subtitle {
            margin-top: 2px;
            color: var(--muted);
            font-size: 12px;
        }

        .top-status {
            display: flex;
            align-items: center;
            justify-content: flex-end;
            gap: 8px;
            flex-wrap: wrap;
        }

        .pill {
            display: inline-flex;
            align-items: center;
            gap: 7px;
            min-height: 32px;
            padding: 7px 10px;
            border: 1px solid var(--border);
            border-radius: 999px;
            background: rgba(17, 27, 44, 0.72);
            color: #c8d4e8;
            font-size: 12px;
            font-weight: 700;
            white-space: nowrap;
        }

        .status-dot {
            width: 7px;
            height: 7px;
            border-radius: 50%;
            background: var(--green);
            box-shadow: 0 0 14px rgba(74, 222, 155, 0.75);
        }

        .status-dot.loading {
            background: var(--yellow);
            box-shadow: 0 0 14px rgba(248, 198, 90, 0.65);
        }

        .hero {
            padding: clamp(22px, 4vw, 48px) 0 22px;
            display: grid;
            grid-template-columns: minmax(0, 1.5fr) minmax(280px, 0.5fr);
            gap: 20px;
            align-items: end;
        }

        .eyebrow {
            margin-bottom: 9px;
            color: var(--cyan);
            font-size: 12px;
            font-weight: 800;
            letter-spacing: 0.14em;
            text-transform: uppercase;
        }

        .hero h1 {
            margin: 0;
            max-width: 850px;
            font-size: clamp(30px, 5vw, 54px);
            line-height: 1.02;
            letter-spacing: -0.045em;
        }

        .hero p {
            margin: 14px 0 0;
            max-width: 760px;
            color: var(--muted);
            font-size: clamp(14px, 1.5vw, 16px);
            line-height: 1.6;
        }

        .hero-meta {
            display: flex;
            justify-content: flex-end;
            align-items: center;
            gap: 8px;
            flex-wrap: wrap;
        }

        .panel {
            border: 1px solid var(--border);
            border-radius: var(--radius);
            background:
                linear-gradient(180deg, rgba(18, 29, 48, 0.90), rgba(11, 18, 31, 0.92));
            box-shadow: var(--shadow);
            overflow: hidden;
        }

        .control-strip {
            margin-bottom: 18px;
            padding: 14px;
            display: grid;
            grid-template-columns: minmax(0, 1.3fr) minmax(0, 1fr) auto;
            gap: 12px;
            align-items: center;
        }

        .control-block {
            min-width: 0;
            padding: 4px 8px;
        }

        .control-label {
            margin-bottom: 5px;
            color: var(--muted);
            font-size: 11px;
            font-weight: 800;
            letter-spacing: 0.08em;
            text-transform: uppercase;
        }

        .control-value {
            min-width: 0;
            font-size: 14px;
            font-weight: 750;
        }

        .daily-line {
            display: flex;
            gap: 14px;
            flex-wrap: wrap;
        }

        .control-actions {
            display: flex;
            justify-content: flex-end;
            gap: 8px;
            flex-wrap: wrap;
        }

        .btn {
            min-height: 40px;
            padding: 9px 13px;
            border: 1px solid var(--border);
            border-radius: 11px;
            color: var(--text);
            background: #142037;
            cursor: pointer;
            font-size: 12px;
            font-weight: 800;
            transition:
                transform 160ms ease,
                border-color 160ms ease,
                background 160ms ease,
                opacity 160ms ease;
        }

        .btn:hover {
            transform: translateY(-1px);
            border-color: var(--border-strong);
            background: #182a47;
        }

        .btn:active {
            transform: translateY(0);
        }

        .btn-danger {
            border-color: rgba(255, 102, 125, 0.30);
            background: rgba(255, 102, 125, 0.10);
        }

        .btn-danger:hover {
            border-color: rgba(255, 102, 125, 0.55);
            background: rgba(255, 102, 125, 0.16);
        }

        .btn-success {
            border-color: rgba(74, 222, 155, 0.25);
            background: rgba(74, 222, 155, 0.08);
        }

        .btn-success:hover {
            border-color: rgba(74, 222, 155, 0.48);
            background: rgba(74, 222, 155, 0.13);
        }

        .metrics {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(min(100%, 180px), 1fr));
            gap: 12px;
            margin-bottom: 18px;
        }

        .metric {
            position: relative;
            min-width: 0;
            min-height: 116px;
            padding: 17px;
            border: 1px solid var(--border);
            border-radius: 16px;
            background:
                linear-gradient(160deg, rgba(18, 29, 48, 0.94), rgba(10, 17, 29, 0.94));
            box-shadow: 0 12px 34px rgba(0, 0, 0, 0.16);
            overflow: hidden;
            transition:
                transform 180ms ease,
                border-color 180ms ease,
                background 180ms ease;
        }

        .metric::after {
            content: "";
            position: absolute;
            inset: auto -35px -50px auto;
            width: 110px;
            height: 110px;
            border-radius: 50%;
            background: rgba(79, 148, 255, 0.06);
            pointer-events: none;
        }

        .metric:hover {
            transform: translateY(-2px);
            border-color: rgba(79, 148, 255, 0.28);
            background:
                linear-gradient(160deg, rgba(21, 35, 58, 0.98), rgba(11, 19, 33, 0.98));
        }

        .metric.primary {
            border-color: rgba(79, 148, 255, 0.28);
            background:
                linear-gradient(155deg, rgba(38, 92, 170, 0.20), rgba(12, 21, 36, 0.96));
        }

        .metric-label {
            position: relative;
            z-index: 1;
            margin-bottom: 10px;
            color: var(--muted);
            font-size: 11px;
            font-weight: 800;
            letter-spacing: 0.08em;
            text-transform: uppercase;
        }

        .metric-value {
            position: relative;
            z-index: 1;
            overflow: hidden;
            text-overflow: ellipsis;
            white-space: nowrap;
            font-size: clamp(20px, 2.2vw, 28px);
            font-variant-numeric: tabular-nums;
            font-weight: 800;
            letter-spacing: -0.03em;
            transition: color 180ms ease;
        }

        .metric-note {
            position: relative;
            z-index: 1;
            margin-top: 7px;
            color: #6f7f97;
            font-size: 11px;
        }

        .dashboard-grid {
            display: grid;
            grid-template-columns: minmax(0, 1.55fr) minmax(300px, 0.45fr);
            gap: 18px;
            margin-bottom: 18px;
        }

        .panel-header {
            min-height: 64px;
            padding: 15px 18px;
            display: flex;
            align-items: center;
            justify-content: space-between;
            gap: 14px;
            border-bottom: 1px solid var(--border);
        }

        .panel-title {
            min-width: 0;
        }

        .panel-title h2 {
            margin: 0;
            font-size: 16px;
            letter-spacing: -0.015em;
        }

        .panel-title p {
            margin: 5px 0 0;
            color: var(--muted);
            font-size: 12px;
        }

        .range-buttons {
            display: flex;
            gap: 5px;
            flex-wrap: wrap;
            justify-content: flex-end;
        }

        .range-btn {
            min-width: 42px;
            padding: 6px 9px;
            border: 1px solid transparent;
            border-radius: 9px;
            background: transparent;
            color: var(--muted);
            cursor: pointer;
            font-size: 11px;
            font-weight: 800;
            transition: 150ms ease;
        }

        .range-btn:hover,
        .range-btn.active {
            border-color: rgba(79, 148, 255, 0.25);
            background: rgba(79, 148, 255, 0.11);
            color: #dbe9ff;
        }

        .chart-wrap {
            position: relative;
            width: 100%;
            height: clamp(280px, 34vw, 430px);
            padding: 12px 12px 8px;
        }

        #pnlChart {
            display: block;
            width: 100%;
            height: 100%;
        }

        .chart-empty {
            position: absolute;
            inset: 0;
            display: none;
            place-items: center;
            padding: 30px;
            color: var(--muted);
            text-align: center;
            pointer-events: none;
        }

        .chart-stats {
            display: grid;
            grid-template-columns: repeat(3, minmax(0, 1fr));
            border-top: 1px solid var(--border);
        }

        .chart-stat {
            min-width: 0;
            padding: 13px 16px;
            border-right: 1px solid var(--border);
        }

        .chart-stat:last-child {
            border-right: 0;
        }

        .chart-stat-label {
            color: var(--muted);
            font-size: 10px;
            font-weight: 800;
            letter-spacing: 0.08em;
            text-transform: uppercase;
        }

        .chart-stat-value {
            margin-top: 5px;
            overflow: hidden;
            text-overflow: ellipsis;
            white-space: nowrap;
            font-size: 15px;
            font-weight: 800;
            font-variant-numeric: tabular-nums;
        }

        .status-list {
            padding: 7px 18px 14px;
        }

        .status-row {
            padding: 12px 0;
            display: flex;
            justify-content: space-between;
            align-items: center;
            gap: 14px;
            border-bottom: 1px solid rgba(125, 157, 204, 0.09);
        }

        .status-row:last-child {
            border-bottom: 0;
        }

        .status-row span:first-child {
            color: var(--muted);
            font-size: 12px;
        }

        .status-row strong,
        .status-row span:last-child {
            text-align: right;
            font-size: 12px;
            font-weight: 800;
        }

        .split-grid {
            display: grid;
            grid-template-columns: repeat(2, minmax(0, 1fr));
            gap: 18px;
            margin-bottom: 18px;
        }

        .mini-grid {
            padding: 14px;
            display: grid;
            grid-template-columns: repeat(2, minmax(0, 1fr));
            gap: 10px;
        }

        .mini-card {
            min-width: 0;
            padding: 13px;
            border: 1px solid rgba(125, 157, 204, 0.11);
            border-radius: 13px;
            background: rgba(8, 14, 24, 0.48);
        }

        .mini-label {
            color: var(--muted);
            font-size: 10px;
            font-weight: 800;
            letter-spacing: 0.06em;
            text-transform: uppercase;
        }

        .mini-value {
            margin-top: 6px;
            overflow: hidden;
            text-overflow: ellipsis;
            white-space: nowrap;
            font-size: 15px;
            font-weight: 800;
            font-variant-numeric: tabular-nums;
        }

        .strategy-columns {
            padding: 14px;
            display: grid;
            grid-template-columns: repeat(2, minmax(0, 1fr));
            gap: 10px;
        }

        .strategy-card {
            min-width: 0;
            padding: 14px;
            border: 1px solid rgba(125, 157, 204, 0.12);
            border-radius: 14px;
            background: rgba(8, 14, 24, 0.48);
        }

        .strategy-card.champion {
            border-color: rgba(79, 148, 255, 0.24);
        }

        .strategy-name {
            margin-bottom: 10px;
            color: #dce8fb;
            font-size: 12px;
            font-weight: 850;
            letter-spacing: 0.04em;
            text-transform: uppercase;
        }

        .strategy-line {
            margin-top: 7px;
            display: flex;
            justify-content: space-between;
            gap: 12px;
            color: var(--muted);
            font-size: 12px;
        }

        .strategy-line strong {
            color: var(--text);
            font-variant-numeric: tabular-nums;
        }

        .table-panel {
            margin-bottom: 18px;
        }

        .table-wrapper {
            width: 100%;
            max-height: min(66vh, 720px);
            overflow: auto;
            scrollbar-color: #273a59 transparent;
            scrollbar-width: thin;
        }

        table {
            width: 100%;
            border-collapse: separate;
            border-spacing: 0;
            min-width: 860px;
        }

        th,
        td {
            padding: 12px 15px;
            border-bottom: 1px solid rgba(125, 157, 204, 0.09);
            text-align: left;
            white-space: nowrap;
            font-size: 12px;
            font-variant-numeric: tabular-nums;
        }

        th {
            position: sticky;
            top: 0;
            z-index: 2;
            background: #101a2a;
            color: #7889a3;
            font-size: 10px;
            font-weight: 850;
            letter-spacing: 0.07em;
            text-transform: uppercase;
        }

        tbody tr {
            transition: background 140ms ease;
        }

        tbody tr:hover {
            background: rgba(79, 148, 255, 0.055);
        }

        tbody tr:last-child td {
            border-bottom: 0;
        }

        .token-cell {
            max-width: 240px;
            overflow: hidden;
            text-overflow: ellipsis;
            color: #eaf2ff;
            font-weight: 750;
        }

        .symbol {
            color: #9fb4d2;
            font-weight: 750;
        }

        .badge {
            display: inline-flex;
            align-items: center;
            min-height: 24px;
            padding: 4px 8px;
            border: 1px solid var(--border);
            border-radius: 999px;
            background: rgba(125, 157, 204, 0.06);
            font-size: 10px;
            font-weight: 850;
            letter-spacing: 0.03em;
        }

        .badge-pass {
            border-color: rgba(74, 222, 155, 0.22);
            background: rgba(74, 222, 155, 0.08);
            color: var(--green);
        }

        .badge-fail {
            border-color: rgba(255, 102, 125, 0.20);
            background: rgba(255, 102, 125, 0.07);
            color: var(--red);
        }

        .badge-blocked {
            border-color: rgba(248, 198, 90, 0.22);
            background: rgba(248, 198, 90, 0.08);
            color: var(--yellow);
        }

        .positive {
            color: var(--green) !important;
        }

        .negative {
            color: var(--red) !important;
        }

        .blocked {
            color: var(--yellow) !important;
        }

        .muted {
            color: var(--muted) !important;
        }

        .score {
            color: #cfe0ff;
            font-weight: 800;
        }

        .empty-row td {
            padding: 28px 15px;
            color: var(--muted);
            text-align: center;
        }

        .footer {
            padding: 18px 0 34px;
            display: flex;
            justify-content: space-between;
            gap: 12px;
            flex-wrap: wrap;
            color: #64738b;
            font-size: 11px;
        }

        .value-flash {
            animation: valueFlash 420ms ease;
        }

        @keyframes valueFlash {
            0% {
                opacity: 0.55;
                transform: translateY(2px);
            }
            100% {
                opacity: 1;
                transform: translateY(0);
            }
        }

        @media (max-width: 1080px) {
            .hero,
            .dashboard-grid {
                grid-template-columns: 1fr;
            }

            .hero-meta {
                justify-content: flex-start;
            }

            .control-strip {
                grid-template-columns: 1fr 1fr;
            }

            .control-actions {
                grid-column: 1 / -1;
                justify-content: flex-start;
            }
        }

        @media (max-width: 760px) {
            .topbar-inner {
                align-items: flex-start;
            }

            .brand-subtitle {
                display: none;
            }

            .top-status .pill:last-child {
                display: none;
            }

            .hero {
                padding-top: 26px;
            }

            .control-strip,
            .split-grid {
                grid-template-columns: 1fr;
            }

            .control-actions {
                grid-column: auto;
            }

            .control-actions .btn {
                flex: 1 1 140px;
            }

            .chart-stats,
            .mini-grid,
            .strategy-columns {
                grid-template-columns: 1fr;
            }

            .chart-stat {
                border-right: 0;
                border-bottom: 1px solid var(--border);
            }

            .chart-stat:last-child {
                border-bottom: 0;
            }

            .panel-header {
                align-items: flex-start;
                flex-direction: column;
            }

            .range-buttons {
                justify-content: flex-start;
            }
        }

        @media (max-width: 520px) {
            .shell {
                padding: 12px;
            }

            .topbar-inner {
                padding: 11px 12px;
            }

            .top-status {
                display: none;
            }

            .metrics {
                grid-template-columns: repeat(2, minmax(0, 1fr));
                gap: 8px;
            }

            .metric {
                min-height: 100px;
                padding: 13px;
            }

            .metric-label {
                font-size: 9px;
            }

            .metric-value {
                font-size: clamp(17px, 6vw, 23px);
            }

            .metric-note {
                display: none;
            }

            .chart-wrap {
                height: 300px;
                padding: 8px 5px 5px;
            }

            th,
            td {
                padding: 10px 12px;
            }
        }

        @media (prefers-reduced-motion: reduce) {
            *,
            *::before,
            *::after {
                scroll-behavior: auto !important;
                animation-duration: 0.01ms !important;
                transition-duration: 0.01ms !important;
            }
        }
        /* =========================================================
           DASHBOARD FORMAT GALLERY
           Blue Command is the original redesigned appearance.
           ========================================================= */

        .theme-picker {
            display: inline-flex;
            align-items: center;
            gap: 7px;
            min-height: 32px;
            padding: 4px 5px 4px 10px;
            border: 1px solid var(--border);
            border-radius: 999px;
            background: rgba(17, 27, 44, 0.72);
            color: var(--muted);
            font-size: 11px;
            font-weight: 800;
            white-space: nowrap;
        }

        .theme-picker select {
            max-width: 150px;
            min-height: 24px;
            padding: 2px 25px 2px 7px;
            border: 0;
            border-radius: 999px;
            outline: none;
            color: var(--text);
            background: var(--panel-strong);
            cursor: pointer;
            font-size: 11px;
            font-weight: 800;
        }

        html[data-theme="midnight"] {
            --bg: #04050a;
            --bg-soft: #090b12;
            --panel: rgba(15, 17, 27, 0.66);
            --panel-strong: #121522;
            --panel-hover: #191d2e;
            --border: rgba(183, 194, 255, 0.13);
            --border-strong: rgba(139, 155, 255, 0.38);
            --text: #f7f8ff;
            --muted: #8f96ad;
            --blue: #8b9bff;
            --blue-strong: #7184ff;
            --cyan: #79e6ff;
            --green: #59e6aa;
            --red: #ff7188;
            --yellow: #ffd36a;
            --shadow: 0 24px 80px rgba(0, 0, 0, 0.48);
            --radius: 24px;
            --radius-sm: 15px;
        }

        html[data-theme="midnight"] body {
            background:
                radial-gradient(circle at 20% -5%, rgba(113, 132, 255, 0.20), transparent 31rem),
                radial-gradient(circle at 88% 12%, rgba(121, 230, 255, 0.10), transparent 29rem),
                radial-gradient(circle at 52% 72%, rgba(106, 77, 255, 0.08), transparent 35rem),
                linear-gradient(180deg, #080912 0%, #04050a 42rem);
        }

        html[data-theme="midnight"] .topbar {
            background: rgba(4, 5, 10, 0.70);
            backdrop-filter: blur(28px) saturate(135%);
        }

        html[data-theme="midnight"] .panel,
        html[data-theme="midnight"] .metric {
            background:
                linear-gradient(145deg, rgba(25, 28, 45, 0.76), rgba(8, 10, 18, 0.68));
            backdrop-filter: blur(22px) saturate(120%);
            box-shadow:
                0 24px 70px rgba(0, 0, 0, 0.34),
                inset 0 1px 0 rgba(255, 255, 255, 0.045);
        }

        html[data-theme="midnight"] .metric.primary {
            background:
                linear-gradient(145deg, rgba(93, 105, 224, 0.22), rgba(12, 14, 24, 0.72));
        }

        html[data-theme="midnight"] .brand-mark {
            border-radius: 50%;
            background:
                radial-gradient(circle at 35% 25%, rgba(255,255,255,0.16), transparent 35%),
                linear-gradient(145deg, rgba(113,132,255,0.28), rgba(121,230,255,0.08));
        }

        html[data-theme="midnight"] th {
            background: rgba(14, 16, 26, 0.94);
        }

        html[data-theme="terminal"] {
            --bg: #050806;
            --bg-soft: #080d09;
            --panel: #0a100c;
            --panel-strong: #0d1510;
            --panel-hover: #111c15;
            --border: rgba(91, 255, 155, 0.16);
            --border-strong: rgba(91, 255, 155, 0.40);
            --text: #e8fff0;
            --muted: #789485;
            --blue: #5bff9b;
            --blue-strong: #39df7e;
            --cyan: #80ffd1;
            --green: #5bff9b;
            --red: #ff667a;
            --yellow: #e7d76c;
            --shadow: 0 10px 28px rgba(0, 0, 0, 0.32);
            --radius: 5px;
            --radius-sm: 3px;
        }

        html[data-theme="terminal"] body {
            font-family:
                "Cascadia Code",
                "SFMono-Regular",
                Consolas,
                "Liberation Mono",
                monospace;
            background:
                linear-gradient(rgba(91,255,155,0.022) 1px, transparent 1px),
                linear-gradient(90deg, rgba(91,255,155,0.018) 1px, transparent 1px),
                #050806;
            background-size: 28px 28px;
        }

        html[data-theme="terminal"] .shell,
        html[data-theme="terminal"] .topbar-inner {
            width: min(100%, 1900px);
        }

        html[data-theme="terminal"] .shell {
            padding: clamp(10px, 1.2vw, 18px);
        }

        html[data-theme="terminal"] .topbar-inner {
            padding: 9px clamp(10px, 1.2vw, 18px);
        }

        html[data-theme="terminal"] .topbar {
            background: rgba(5, 8, 6, 0.96);
            backdrop-filter: none;
        }

        html[data-theme="terminal"] .brand-mark {
            width: 34px;
            height: 34px;
            flex-basis: 34px;
            border-radius: 3px;
            font-size: 16px;
            background: rgba(91, 255, 155, 0.06);
        }

        html[data-theme="terminal"] .brand-title {
            font-size: 15px;
            letter-spacing: 0.02em;
        }

        html[data-theme="terminal"] .brand-subtitle {
            font-size: 10px;
        }

        html[data-theme="terminal"] .hero {
            padding: 18px 0 12px;
            grid-template-columns: minmax(0, 1fr) auto;
        }

        html[data-theme="terminal"] .hero h1 {
            font-size: clamp(24px, 3vw, 38px);
            letter-spacing: -0.025em;
        }

        html[data-theme="terminal"] .hero p {
            margin-top: 8px;
            font-size: 12px;
        }

        html[data-theme="terminal"] .panel,
        html[data-theme="terminal"] .metric,
        html[data-theme="terminal"] .mini-card,
        html[data-theme="terminal"] .strategy-card {
            background: rgba(8, 13, 9, 0.96);
            box-shadow: none;
        }

        html[data-theme="terminal"] .metrics {
            grid-template-columns: repeat(auto-fit, minmax(min(100%, 145px), 1fr));
            gap: 7px;
            margin-bottom: 10px;
        }

        html[data-theme="terminal"] .metric {
            min-height: 88px;
            padding: 11px;
            border-radius: 4px;
        }

        html[data-theme="terminal"] .metric::after {
            display: none;
        }

        html[data-theme="terminal"] .metric-value {
            font-size: clamp(17px, 1.7vw, 22px);
        }

        html[data-theme="terminal"] .dashboard-grid,
        html[data-theme="terminal"] .split-grid {
            gap: 10px;
            margin-bottom: 10px;
        }

        html[data-theme="terminal"] .control-strip,
        html[data-theme="terminal"] .table-panel {
            margin-bottom: 10px;
        }

        html[data-theme="terminal"] .panel-header {
            min-height: 48px;
            padding: 9px 12px;
        }

        html[data-theme="terminal"] .chart-wrap {
            height: clamp(250px, 28vw, 370px);
        }

        html[data-theme="terminal"] th,
        html[data-theme="terminal"] td {
            padding: 8px 10px;
            font-size: 11px;
        }

        html[data-theme="terminal"] th {
            background: #0b120d;
            color: #6d9b7d;
        }

        html[data-theme="terminal"] .pill,
        html[data-theme="terminal"] .theme-picker,
        html[data-theme="terminal"] .theme-picker select,
        html[data-theme="terminal"] .badge {
            border-radius: 3px;
        }

        html[data-theme="terminal"] .btn,
        html[data-theme="terminal"] .range-btn {
            border-radius: 3px;
        }

        html[data-theme="light"] {
            color-scheme: light;
            --bg: #eef3f9;
            --bg-soft: #f6f8fc;
            --panel: rgba(255, 255, 255, 0.94);
            --panel-strong: #ffffff;
            --panel-hover: #f5f8fd;
            --border: rgba(40, 61, 94, 0.13);
            --border-strong: rgba(40, 108, 235, 0.30);
            --text: #152033;
            --muted: #69778d;
            --blue: #286ceb;
            --blue-strong: #1f5ed4;
            --cyan: #087ea4;
            --green: #0d9b62;
            --red: #d53f57;
            --yellow: #b37b0d;
            --shadow: 0 14px 42px rgba(43, 61, 89, 0.10);
            --radius: 16px;
            --radius-sm: 10px;
        }

        html[data-theme="light"] body {
            color: var(--text);
            background:
                radial-gradient(circle at 10% -10%, rgba(40, 108, 235, 0.10), transparent 34rem),
                radial-gradient(circle at 92% 4%, rgba(8, 126, 164, 0.07), transparent 28rem),
                linear-gradient(180deg, #f7f9fd 0%, #eef3f9 35rem);
        }

        html[data-theme="light"] .topbar {
            border-bottom-color: rgba(40, 61, 94, 0.10);
            background: rgba(248, 250, 253, 0.86);
            backdrop-filter: blur(18px);
        }

        html[data-theme="light"] .panel,
        html[data-theme="light"] .metric {
            background: rgba(255, 255, 255, 0.94);
            box-shadow: var(--shadow);
        }

        html[data-theme="light"] .metric.primary {
            background:
                linear-gradient(155deg, rgba(40, 108, 235, 0.10), rgba(255,255,255,0.97));
        }

        html[data-theme="light"] .pill,
        html[data-theme="light"] .theme-picker {
            background: rgba(255, 255, 255, 0.86);
            color: #53647d;
        }

        html[data-theme="light"] .theme-picker select {
            background: #edf3fc;
            color: #1e2b40;
        }

        html[data-theme="light"] .btn {
            color: #1d2b40;
            background: #eef3fb;
        }

        html[data-theme="light"] .btn:hover {
            background: #e3ecfa;
        }

        html[data-theme="light"] .btn-danger {
            color: #b82f47;
            background: rgba(213, 63, 87, 0.07);
        }

        html[data-theme="light"] .btn-success {
            color: #087c4c;
            background: rgba(13, 155, 98, 0.07);
        }

        html[data-theme="light"] .mini-card,
        html[data-theme="light"] .strategy-card {
            background: #f8fafd;
        }

        html[data-theme="light"] th {
            background: #f0f4f9;
            color: #69778d;
        }

        html[data-theme="light"] tbody tr:hover {
            background: rgba(40, 108, 235, 0.045);
        }

        html[data-theme="light"] .token-cell,
        html[data-theme="light"] .strategy-name {
            color: #1c2a40;
        }

        html[data-theme="light"] .symbol {
            color: #65758e;
        }

        html[data-theme="light"] .metric-note {
            color: #8490a2;
        }

        @media (max-width: 860px) {
            .theme-picker > span {
                display: none;
            }

            .theme-picker {
                padding-left: 5px;
            }

            .theme-picker select {
                max-width: 120px;
            }
        }

        /* =========================================================
           SMOOTH MOTION SYSTEM
           Subtle motion only; respects reduced-motion preferences.
           ========================================================= */

        html { scroll-behavior: smooth; }

        body, .topbar, .panel, .metric, .mini-card, .strategy-card,
        .pill, .badge, .btn, .range-btn, .theme-picker,
        .theme-picker select, th, td, .chart-stat, .control-strip {
            transition:
                background-color 320ms cubic-bezier(.22,.61,.36,1),
                background 320ms cubic-bezier(.22,.61,.36,1),
                border-color 320ms cubic-bezier(.22,.61,.36,1),
                color 260ms ease,
                box-shadow 320ms ease,
                transform 260ms cubic-bezier(.22,.61,.36,1),
                opacity 260ms ease;
        }

        .panel, .metric { will-change: transform; }

        @media (hover: hover) and (pointer: fine) {
            .panel:hover { transform: translateY(-1px); }
            .metric:hover { transform: translateY(-2px); }
            .btn:hover, .range-btn:hover { transform: translateY(-1px); }
        }

        .value-flash {
            animation: smoothValueIn 520ms cubic-bezier(.22,.61,.36,1);
        }

        @keyframes smoothValueIn {
            0% {
                opacity: 0.58;
                transform: translateY(3px) scale(0.992);
                filter: blur(0.4px);
            }
            55% { opacity: 1; }
            100% {
                opacity: 1;
                transform: translateY(0) scale(1);
                filter: blur(0);
            }
        }

        tbody tr {
            animation: smoothRowIn 300ms cubic-bezier(.22,.61,.36,1) both;
        }

        tbody tr:nth-child(2) { animation-delay: 18ms; }
        tbody tr:nth-child(3) { animation-delay: 36ms; }
        tbody tr:nth-child(4) { animation-delay: 54ms; }
        tbody tr:nth-child(5) { animation-delay: 72ms; }
        tbody tr:nth-child(6) { animation-delay: 90ms; }
        tbody tr:nth-child(7) { animation-delay: 108ms; }
        tbody tr:nth-child(8) { animation-delay: 126ms; }

        @keyframes smoothRowIn {
            from { opacity: 0.55; transform: translateY(3px); }
            to { opacity: 1; transform: translateY(0); }
        }

        .refresh-progress {
            position: fixed;
            z-index: 1000;
            top: 0;
            left: 0;
            width: 100%;
            height: 2px;
            pointer-events: none;
            overflow: hidden;
            opacity: 0.72;
        }

        .refresh-progress::after {
            content: "";
            display: block;
            width: 100%;
            height: 100%;
            transform: scaleX(0);
            transform-origin: left center;
            background: linear-gradient(90deg, var(--blue), var(--cyan));
            box-shadow: 0 0 12px rgba(79, 148, 255, 0.30);
        }

        .refresh-progress.running::after {
            animation: refreshSweep 15s linear forwards;
        }

        @keyframes refreshSweep {
            from { transform: scaleX(0); }
            to { transform: scaleX(1); }
        }

        .topbar {
            transition:
                background 360ms cubic-bezier(.22,.61,.36,1),
                border-color 320ms ease,
                backdrop-filter 320ms ease;
        }

        #pnlChart { transition: opacity 260ms ease; }

        @media (prefers-reduced-motion: reduce) {
            html { scroll-behavior: auto; }
            *, *::before, *::after {
                animation-duration: 0.001ms !important;
                animation-iteration-count: 1 !important;
                transition-duration: 0.001ms !important;
                scroll-behavior: auto !important;
            }
            .panel:hover, .metric:hover, .btn:hover, .range-btn:hover {
                transform: none !important;
            }
        }

        /* =========================================================
           PRO TRADER FINAL POLISH
           Dense, high-contrast terminal presentation.
           ========================================================= */

        html[data-theme="terminal"] {
            --chart-grid: rgba(91, 255, 155, 0.075);
            --chart-zero: rgba(232, 255, 240, 0.20);
            --chart-fill-positive: rgba(91, 255, 155, 0.16);
            --chart-fill-negative: rgba(255, 102, 122, 0.17);
            --chart-fill-fade: rgba(5, 8, 6, 0);
        }

        html[data-theme="terminal"] body {
            position: relative;
            background:
                radial-gradient(circle at 52% -18%, rgba(91,255,155,0.055), transparent 30rem),
                linear-gradient(rgba(91,255,155,0.020) 1px, transparent 1px),
                linear-gradient(90deg, rgba(91,255,155,0.016) 1px, transparent 1px),
                #050806;
            background-size: auto, 28px 28px, 28px 28px, auto;
        }

        html[data-theme="terminal"] body::before {
            content: "";
            position: fixed;
            z-index: 999;
            inset: 0;
            pointer-events: none;
            opacity: 0.055;
            background: repeating-linear-gradient(
                180deg,
                rgba(255,255,255,0.05) 0,
                rgba(255,255,255,0.05) 1px,
                transparent 1px,
                transparent 4px
            );
        }

        html[data-theme="terminal"] ::selection {
            color: #041108;
            background: #5bff9b;
        }

        html[data-theme="terminal"] .topbar {
            border-bottom-color: rgba(91, 255, 155, 0.22);
            box-shadow: 0 8px 28px rgba(0,0,0,0.22);
        }

        html[data-theme="terminal"] .brand-mark {
            position: relative;
            border-color: rgba(91, 255, 155, 0.34);
            box-shadow: inset 0 0 18px rgba(91,255,155,0.035);
        }

        html[data-theme="terminal"] .brand-mark::after {
            content: "";
            position: absolute;
            right: 3px;
            bottom: 3px;
            width: 4px;
            height: 4px;
            background: var(--green);
            box-shadow: 0 0 8px rgba(91,255,155,0.75);
        }

        html[data-theme="terminal"] .brand-subtitle,
        html[data-theme="terminal"] .eyebrow,
        html[data-theme="terminal"] .control-label,
        html[data-theme="terminal"] .metric-label,
        html[data-theme="terminal"] .mini-label,
        html[data-theme="terminal"] .chart-stat-label {
            letter-spacing: 0.10em;
        }

        html[data-theme="terminal"] .hero {
            border-bottom: 1px solid rgba(91,255,155,0.08);
            margin-bottom: 10px;
        }

        html[data-theme="terminal"] .hero h1 {
            max-width: none;
            font-weight: 760;
        }

        html[data-theme="terminal"] .hero p {
            max-width: 920px;
            color: #6f8b79;
        }

        html[data-theme="terminal"] .pill,
        html[data-theme="terminal"] .theme-picker {
            border-color: rgba(91,255,155,0.18);
            background: rgba(8,16,11,0.92);
        }

        html[data-theme="terminal"] .theme-picker select {
            color: #baffd0;
            background: #0a120d;
        }

        html[data-theme="terminal"] .control-strip {
            border-left: 2px solid rgba(91,255,155,0.46);
            background: linear-gradient(90deg, rgba(91,255,155,0.025), rgba(8,13,9,0.96) 28%);
        }

        html[data-theme="terminal"] .metrics {
            grid-template-columns: repeat(auto-fit, minmax(min(100%, 135px), 1fr));
            gap: 6px;
        }

        html[data-theme="terminal"] .metric {
            min-height: 82px;
            padding: 10px 11px 9px;
            border-color: rgba(91,255,155,0.13);
        }

        html[data-theme="terminal"] .metric.primary {
            border-color: rgba(91,255,155,0.30);
            border-left: 2px solid var(--green);
            background: linear-gradient(100deg, rgba(91,255,155,0.055), rgba(8,13,9,0.98) 52%);
        }

        html[data-theme="terminal"] .metric-label {
            margin-bottom: 7px;
            font-size: 9px;
        }

        html[data-theme="terminal"] .metric-value {
            font-size: clamp(17px, 1.55vw, 21px);
            letter-spacing: -0.02em;
            text-shadow: 0 0 16px rgba(91,255,155,0.035);
        }

        html[data-theme="terminal"] .metric-note {
            margin-top: 5px;
            color: #52685a;
            font-size: 9px;
        }

        html[data-theme="terminal"] .positive {
            text-shadow: 0 0 12px rgba(91,255,155,0.13);
        }

        html[data-theme="terminal"] .negative {
            text-shadow: 0 0 12px rgba(255,102,122,0.10);
        }

        html[data-theme="terminal"] .panel {
            border-color: rgba(91,255,155,0.13);
        }

        html[data-theme="terminal"] .panel-header {
            min-height: 43px;
            padding: 8px 11px;
            background: linear-gradient(90deg, rgba(91,255,155,0.026), transparent 58%);
            border-bottom-color: rgba(91,255,155,0.12);
        }

        html[data-theme="terminal"] .panel-title h2 {
            color: #c9ffda;
            font-size: 11px;
            font-weight: 850;
            letter-spacing: 0.085em;
            text-transform: uppercase;
        }

        html[data-theme="terminal"] .panel-title p {
            margin-top: 3px;
            color: #5e7868;
            font-size: 9px;
        }

        html[data-theme="terminal"] .dashboard-grid {
            grid-template-columns: minmax(0, 1.7fr) minmax(285px, 0.3fr);
        }

        html[data-theme="terminal"] .chart-wrap {
            height: clamp(275px, 29vw, 390px);
            padding: 10px 10px 6px;
            background:
                linear-gradient(rgba(91,255,155,0.020) 1px, transparent 1px),
                linear-gradient(90deg, rgba(91,255,155,0.014) 1px, transparent 1px);
            background-size: 32px 32px;
        }

        html[data-theme="terminal"] .chart-stats {
            background: #080d09;
        }

        html[data-theme="terminal"] .chart-stat {
            padding: 10px 12px;
            border-right-color: rgba(91,255,155,0.10);
        }

        html[data-theme="terminal"] .chart-stat-label {
            font-size: 8px;
        }

        html[data-theme="terminal"] .chart-stat-value {
            margin-top: 3px;
            font-size: 13px;
        }

        html[data-theme="terminal"] .range-btn {
            min-width: 36px;
            padding: 5px 7px;
            color: #63816e;
        }

        html[data-theme="terminal"] .range-btn:hover,
        html[data-theme="terminal"] .range-btn.active {
            border-color: rgba(91,255,155,0.28);
            background: rgba(91,255,155,0.075);
            color: #baffd0;
        }

        html[data-theme="terminal"] .status-list {
            padding: 5px 12px 10px;
        }

        html[data-theme="terminal"] .status-row {
            padding: 9px 0;
            border-bottom-color: rgba(91,255,155,0.075);
        }

        html[data-theme="terminal"] .status-row span:first-child {
            color: #607c69;
            font-size: 10px;
        }

        html[data-theme="terminal"] .status-row strong,
        html[data-theme="terminal"] .status-row span:last-child {
            font-size: 10px;
        }

        html[data-theme="terminal"] .mini-grid,
        html[data-theme="terminal"] .strategy-columns {
            padding: 10px;
            gap: 7px;
        }

        html[data-theme="terminal"] .mini-card,
        html[data-theme="terminal"] .strategy-card {
            padding: 10px;
            border-color: rgba(91,255,155,0.10);
        }

        html[data-theme="terminal"] .strategy-card.champion {
            border-color: rgba(91,255,155,0.28);
            box-shadow: inset 2px 0 0 rgba(91,255,155,0.55);
        }

        html[data-theme="terminal"] .strategy-name {
            color: #baffd0;
            font-size: 10px;
        }

        html[data-theme="terminal"] .strategy-line {
            margin-top: 6px;
            font-size: 10px;
        }

        html[data-theme="terminal"] .table-wrapper {
            max-height: min(70vh, 780px);
            scrollbar-color: rgba(91,255,155,0.22) transparent;
        }

        html[data-theme="terminal"] th,
        html[data-theme="terminal"] td {
            padding: 7px 9px;
            border-bottom-color: rgba(91,255,155,0.07);
            font-size: 10px;
        }

        html[data-theme="terminal"] th {
            color: #63866f;
            font-size: 9px;
            letter-spacing: 0.085em;
            box-shadow: 0 1px 0 rgba(91,255,155,0.10);
        }

        html[data-theme="terminal"] tbody tr:hover {
            background: rgba(91,255,155,0.035);
        }

        html[data-theme="terminal"] .token-cell,
        html[data-theme="terminal"] .strategy-name {
            color: #d9ffe5;
        }

        html[data-theme="terminal"] .symbol {
            color: #7fa98c;
        }

        html[data-theme="terminal"] .badge {
            min-height: 20px;
            padding: 3px 6px;
            font-size: 8px;
        }

        html[data-theme="terminal"] .btn {
            min-height: 34px;
            padding: 7px 10px;
            font-size: 10px;
        }

        html[data-theme="terminal"] .footer {
            color: #415548;
            font-size: 9px;
        }

        html[data-theme="terminal"] .refresh-progress {
            opacity: 0.88;
        }

        html[data-theme="terminal"] .refresh-progress::after {
            background: linear-gradient(90deg, #286b43, #5bff9b, #80ffd1);
            box-shadow: 0 0 10px rgba(91,255,155,0.24);
        }

        @media (max-width: 980px) {
            html[data-theme="terminal"] .dashboard-grid {
                grid-template-columns: 1fr;
            }
        }



        /* =========================================================
           PRODUCTION DASHBOARD COMPATIBILITY SURFACES
           Restores Phase 3/4/5/6/21 read-only panels inside the
           Pro Trader visual system without changing their contracts.
           ========================================================= */

        .advanced-surfaces {
            display: grid;
            gap: 10px;
            margin: 10px 0;
        }

        .advanced-surfaces > .advanced-heading {
            display: flex;
            align-items: end;
            justify-content: space-between;
            gap: 12px;
            padding: 10px 2px 4px;
        }

        .advanced-surfaces > .advanced-heading h2 {
            margin: 0;
            color: var(--text);
            font-size: 13px;
            letter-spacing: 0.08em;
            text-transform: uppercase;
        }

        .advanced-surfaces > .advanced-heading p {
            margin: 3px 0 0;
            color: var(--muted);
            font-size: 10px;
        }

        .advanced-surfaces .card,
        .advanced-surfaces section,
        .advanced-surfaces article {
            min-width: 0;
            padding: 14px;
            border: 1px solid var(--border);
            border-radius: var(--radius-sm);
            background: var(--panel);
            box-shadow: var(--shadow);
            overflow: hidden;
        }

        .advanced-surfaces .card h2,
        .advanced-surfaces .card h3,
        .advanced-surfaces section h2,
        .advanced-surfaces section h3,
        .advanced-surfaces article h2,
        .advanced-surfaces article h3 {
            margin: 0 0 10px;
            color: var(--text);
            font-size: 12px;
            letter-spacing: 0.055em;
        }

        .advanced-surfaces .grid {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(min(100%, 220px), 1fr));
            gap: 8px;
        }

        .advanced-surfaces .grid > div,
        .advanced-surfaces .status-box,
        .advanced-surfaces .metric-box {
            min-width: 0;
            padding: 10px;
            border: 1px solid var(--border);
            border-radius: 6px;
            background: color-mix(in srgb, var(--panel-strong) 86%, transparent);
        }

        .advanced-surfaces table {
            width: 100%;
        }

        .advanced-surfaces .muted {
            color: var(--muted);
        }

        html[data-theme="terminal"] .advanced-surfaces .card,
        html[data-theme="terminal"] .advanced-surfaces section,
        html[data-theme="terminal"] .advanced-surfaces article {
            border-color: rgba(91,255,155,0.14);
            border-radius: 4px;
            background: linear-gradient(110deg, rgba(91,255,155,0.025), rgba(7,12,8,0.98) 34%);
            box-shadow: inset 0 1px 0 rgba(91,255,155,0.025);
        }

        html[data-theme="terminal"] .advanced-surfaces .grid > div,
        html[data-theme="terminal"] .advanced-surfaces .status-box,
        html[data-theme="terminal"] .advanced-surfaces .metric-box {
            border-color: rgba(91,255,155,0.10);
            background: #081009;
        }

        html[data-theme="terminal"] .advanced-surfaces strong {
            color: #caffda;
        }

        @media (max-width: 720px) {
            .advanced-surfaces > .advanced-heading {
                align-items: flex-start;
                flex-direction: column;
            }
        }




        /* =========================================================
           FOUNDRY LIVE DASHBOARD V2
           Dedicated Strategy HQ surface. Real data only.
           ========================================================= */
        .foundry-live-page { width: 100%; }
        .foundry-live-panel {
            --fhq-green:#33f28b; --fhq-cyan:#18d8ff; --fhq-blue:#168cff;
            --fhq-purple:#9c4dff; --fhq-gold:#ffb51b; --fhq-red:#ff5364;
            padding: 14px; border: 1px solid rgba(39,218,141,.20); border-radius: 14px;
            background: radial-gradient(circle at 80% 0%,rgba(20,139,255,.08),transparent 30%), linear-gradient(180deg,rgba(3,15,20,.98),rgba(2,10,14,.99));
            box-shadow: 0 20px 60px rgba(0,0,0,.28); color:#e8f4ff;
        }
        .foundry-hero-row,.foundry-title-line,.foundry-box-head,.foundry-promotion-controls,.foundry-step,.foundry-safety-strip>div { display:flex; align-items:center; }
        .foundry-hero-row { justify-content:space-between; gap:18px; padding:8px 4px 16px; }
        .foundry-title-wrap { display:flex; align-items:center; gap:14px; min-width:0; }
        .foundry-flask { display:grid; place-items:center; width:58px; height:58px; border-radius:14px; font-size:30px; color:var(--fhq-cyan); background:linear-gradient(145deg,rgba(16,109,255,.28),rgba(20,221,255,.08)); border:1px solid rgba(24,216,255,.18); }
        .foundry-title-line { gap:12px; flex-wrap:wrap; }
        .foundry-title-line h2 { margin:0; font-size:clamp(24px,3vw,38px); letter-spacing:-.04em; color:#f3f8ff; }
        .foundry-live-badge { color:var(--fhq-green); font-weight:900; font-size:12px; letter-spacing:.03em; }
        .foundry-pulse { display:inline-block; width:9px; height:9px; margin-right:6px; border-radius:50%; background:var(--fhq-green); box-shadow:0 0 0 0 rgba(51,242,139,.55); animation:foundryPulse 1.7s infinite; }
        @keyframes foundryPulse { 70%{box-shadow:0 0 0 8px rgba(51,242,139,0)} 100%{box-shadow:0 0 0 0 rgba(51,242,139,0)} }
        .foundry-flow { margin-top:5px; color:#b7c9db; font-size:13px; font-weight:700; }
        .foundry-subtitle { margin-top:4px; color:#6f8799; font-size:11px; }
        .foundry-runtime-chip { min-width:180px; padding:10px 13px; border:1px solid rgba(24,216,255,.18); border-radius:10px; background:rgba(7,22,30,.82); text-align:right; }
        .foundry-runtime-chip span,.foundry-runtime-chip strong { display:block; }
        .foundry-runtime-label { color:#7890a3; font-size:10px; text-transform:uppercase; letter-spacing:.08em; }
        .foundry-runtime-chip strong { color:var(--fhq-green); margin:2px 0; }
        #foundryHQLastCycle { color:#8da2b5; font-size:10px; }
        .foundry-kpis { display:grid; grid-template-columns:repeat(5,minmax(0,1fr)); gap:10px; margin-bottom:10px; }
        .foundry-kpi { display:flex; gap:12px; align-items:center; min-height:92px; padding:14px; border-radius:10px; border:1px solid rgba(116,169,207,.15); background:rgba(6,20,28,.88); }
        .foundry-kpi>span { display:grid; place-items:center; width:48px; height:48px; flex:0 0 48px; border-radius:12px; font-size:22px; }
        .foundry-kpi small,.foundry-kpi strong,.foundry-kpi em { display:block; }
        .foundry-kpi small { color:#9fb2c3; font-size:11px; }
        .foundry-kpi strong { margin:2px 0; color:#f7fbff; font-size:24px; }
        .foundry-kpi em { color:#6d8496; font-size:10px; font-style:normal; }
        .foundry-kpi-purple>span{color:var(--fhq-purple);background:rgba(156,77,255,.12)}\n        .foundry-kpi-blue>span { color:var(--fhq-blue); background:rgba(22,140,255,.14); }.foundry-kpi-cyan>span{color:var(--fhq-cyan);background:rgba(24,216,255,.12)}.foundry-kpi-green>span{color:var(--fhq-green);background:rgba(51,242,139,.12)}.foundry-kpi-gold>span{color:var(--fhq-gold);background:rgba(255,181,27,.12)}
        .foundry-main-grid { display:grid; grid-template-columns:1.02fr 1.22fr 1fr; gap:10px; }
        .foundry-bottom-grid { display:grid; grid-template-columns:.8fr 1.5fr; gap:10px; margin-top:10px; }
        .foundry-box { border:1px solid rgba(81,153,190,.16); border-radius:10px; background:rgba(4,17,24,.92); overflow:hidden; }
        .foundry-box-head { justify-content:space-between; gap:10px; min-height:46px; padding:10px 13px; border-bottom:1px solid rgba(81,153,190,.12); }
        .foundry-box-head h3 { margin:0; font-size:14px; color:#eef8ff; }.foundry-box-head>span{color:#8299ab;font-size:10px;font-weight:800}
        .foundry-live-mini { padding:4px 7px; border-radius:5px; color:var(--fhq-green)!important; background:rgba(51,242,139,.09); }
        .foundry-activity-list { min-height:260px; max-height:310px; overflow:auto; padding:7px 12px; }
        .foundry-activity-item { display:grid; grid-template-columns:72px 1fr auto; gap:8px; align-items:center; padding:8px 0; border-bottom:1px solid rgba(105,159,190,.08); font-size:11px; }
        .foundry-activity-time { color:#718a9c; font-variant-numeric:tabular-nums; }.foundry-activity-text{color:#c4d5e3}.foundry-activity-tag{padding:3px 6px;border-radius:4px;background:rgba(24,216,255,.10);color:var(--fhq-cyan);font-weight:900;font-size:9px}.foundry-activity-tag.good{background:rgba(51,242,139,.10);color:var(--fhq-green)}.foundry-activity-tag.wait{background:rgba(255,181,27,.10);color:var(--fhq-gold)}
        .foundry-empty { padding:22px 8px; color:#7790a2; line-height:1.6; }
        .foundry-table-wrap { overflow:auto; max-height:310px; }.foundry-table{width:100%;border-collapse:collapse;font-size:11px}.foundry-table th,.foundry-table td{padding:9px 10px;border-bottom:1px solid rgba(93,151,185,.09);text-align:left;white-space:nowrap}.foundry-table th{color:#8fa6b7;font-size:9px;text-transform:uppercase;letter-spacing:.06em}.foundry-table td{color:#d7e4ee}.foundry-stage{display:inline-block;padding:3px 6px;border-radius:4px;color:var(--fhq-green);background:rgba(51,242,139,.10);font-size:9px;font-weight:900}.foundry-table button{padding:5px 8px;font-size:9px}
        .foundry-progress-list { padding:10px 14px 14px; }.foundry-progress-row{margin:9px 0 14px}.foundry-progress-row>div:first-child{display:grid;grid-template-columns:24px 1fr auto;gap:7px;align-items:center}.foundry-progress-row b{display:grid;place-items:center;width:22px;height:22px;border-radius:50%;background:rgba(22,140,255,.18);color:#8cc8ff}.foundry-progress-row span{font-size:11px;color:#c6d6e2}.foundry-progress-row strong{font-size:10px;color:#91a8ba}.foundry-track{height:7px;margin:7px 0 0 31px;border-radius:6px;background:#142431;overflow:hidden}.foundry-track i{display:block;height:100%;width:0;border-radius:inherit;background:linear-gradient(90deg,var(--fhq-blue),var(--fhq-cyan));transition:width .4s ease}.foundry-progress-row:nth-child(3) .foundry-track i{background:linear-gradient(90deg,var(--fhq-purple),#d94cff)}.foundry-progress-row:nth-child(4) .foundry-track i{background:linear-gradient(90deg,var(--fhq-gold),#ff7b19)}.foundry-progress-row:nth-child(5) .foundry-track i{background:linear-gradient(90deg,#f2b533,var(--fhq-green))}
        .foundry-champion-box { border-color:rgba(255,181,27,.28); }.foundry-gold-pill{padding:4px 7px;border-radius:5px!important;color:var(--fhq-gold)!important;background:rgba(255,181,27,.10)}.foundry-champion-name{padding:14px 14px 6px;color:#fff;font-size:24px;font-weight:900}.foundry-champion-stats{display:grid;grid-template-columns:repeat(3,1fr);gap:6px;padding:8px 14px}.foundry-champion-stats div{padding:9px;border-radius:7px;background:rgba(255,255,255,.025)}.foundry-champion-stats small,.foundry-champion-stats strong{display:block}.foundry-champion-stats small{color:#7f96a8;font-size:9px}.foundry-champion-stats strong{margin-top:3px;color:#dce9f2}.foundry-champion-params{padding:8px 14px 14px;color:#8298a8;font-size:10px;line-height:1.5}
        .foundry-promotion-steps{display:grid;grid-template-columns:repeat(3,1fr);gap:8px;padding:12px}.foundry-step{gap:8px;padding:9px;border-radius:7px;background:rgba(255,255,255,.025)}.foundry-step>b{display:grid;place-items:center;width:25px;height:25px;flex:0 0 25px;border-radius:50%;background:var(--fhq-blue);color:white}.foundry-step strong,.foundry-step span{display:block}.foundry-step strong{font-size:11px}.foundry-step span{margin-top:2px;color:#7f96a8;font-size:9px}.foundry-promotion-controls{gap:8px;padding:0 12px 10px;flex-wrap:wrap}.foundry-promotion-controls select{flex:1 1 240px;min-height:38px;background:#081722;color:#dceaf4;border:1px solid rgba(81,153,190,.25);border-radius:7px;padding:0 10px}.foundry-promotion-controls button{min-height:38px}.foundry-action-primary{background:linear-gradient(90deg,#2bea78,#4cff91)!important;color:#03210f!important;border-color:#57ff9a!important;font-weight:900}.foundry-production-warning{margin:0 12px 9px;padding:9px 10px;border:1px solid rgba(255,181,27,.20);border-radius:7px;background:rgba(255,181,27,.045);color:#9fb0bd;font-size:10px;line-height:1.5}.foundry-production-warning strong{color:var(--fhq-gold)}.foundry-disabled-production,.foundry-rollback{margin:0 12px 10px;min-height:34px}.foundry-disabled-production{opacity:.48;cursor:not-allowed}.foundry-rollback{background:transparent!important;color:#9fb0bd!important}
        .foundry-safety-strip{display:grid;grid-template-columns:repeat(7,minmax(0,1fr));gap:8px;margin-top:10px;padding:10px 12px;border:1px solid rgba(51,242,139,.13);border-radius:10px;background:rgba(4,17,24,.92)}.foundry-safety-strip>div{gap:7px;min-width:0}.foundry-safety-strip small,.foundry-safety-strip strong{display:block}.foundry-safety-strip small{color:#748b9c;font-size:8px}.foundry-safety-strip strong{color:#cfe0eb;font-size:9px}.foundry-safe-dot,.foundry-block-dot{width:9px;height:9px;flex:0 0 9px;border-radius:50%}.foundry-safe-dot{background:var(--fhq-green);box-shadow:0 0 10px rgba(51,242,139,.35)}.foundry-block-dot{border:2px solid var(--fhq-red);position:relative}.foundry-block-dot:after{content:"";position:absolute;width:8px;height:2px;background:var(--fhq-red);transform:rotate(-45deg);left:-1px;top:2px}
        @media(max-width:1200px){.foundry-main-grid{grid-template-columns:1fr 1fr}.foundry-progress-box{grid-column:1/-1}.foundry-safety-strip{grid-template-columns:repeat(4,1fr)}}
        @media(max-width:820px){.foundry-kpis,.foundry-main-grid,.foundry-bottom-grid{grid-template-columns:1fr 1fr}.foundry-activity-box,.foundry-candidate-box,.foundry-progress-box,.foundry-promotion-box{grid-column:1/-1}.foundry-promotion-steps{grid-template-columns:1fr}.foundry-safety-strip{grid-template-columns:repeat(2,1fr)}.foundry-hero-row{align-items:flex-start;flex-direction:column}.foundry-runtime-chip{text-align:left;width:100%}}
        @media(max-width:560px){.foundry-kpis,.foundry-main-grid,.foundry-bottom-grid{grid-template-columns:1fr}.foundry-safety-strip{grid-template-columns:1fr 1fr}.foundry-live-panel{padding:9px}.foundry-flask{width:46px;height:46px;flex-basis:46px}.foundry-title-line h2{font-size:25px}}

        /* =========================================================
           MULTI-PAGE DASHBOARD NAVIGATION
           Presentation only. Existing API/update logic is shared.
           ========================================================= */

        .dashboard-tabs {
            position: sticky;
            top: 72px;
            z-index: 18;
            display: flex;
            gap: 8px;
            margin: 0 0 16px;
            padding: 8px;
            overflow-x: auto;
            border: 1px solid var(--border);
            border-radius: 14px;
            background: rgba(6, 10, 18, 0.92);
            backdrop-filter: blur(18px);
            box-shadow: 0 10px 32px rgba(0, 0, 0, 0.20);
            scrollbar-width: thin;
        }

        .dashboard-tab {
            flex: 0 0 auto;
            min-height: 38px;
            padding: 8px 14px;
            border: 1px solid transparent;
            border-radius: 10px;
            color: var(--muted);
            background: transparent;
            cursor: pointer;
            font-size: 12px;
            font-weight: 800;
            letter-spacing: 0.02em;
            transition:
                color 180ms ease,
                background 180ms ease,
                border-color 180ms ease,
                transform 180ms ease;
        }

        .dashboard-tab:hover {
            color: var(--text);
            border-color: var(--border-strong);
            background: rgba(79, 148, 255, 0.08);
        }

        .dashboard-tab.active {
            color: var(--text);
            border-color: var(--border-strong);
            background:
                linear-gradient(
                    145deg,
                    rgba(79, 148, 255, 0.20),
                    rgba(82, 213, 255, 0.08)
                );
        }

        .dashboard-page-hidden {
            display: none !important;
        }

        .dashboard-page-heading {
            display: none;
            align-items: flex-end;
            justify-content: space-between;
            gap: 20px;
            margin: 8px 0 18px;
            padding: 18px 4px 4px;
        }

        .dashboard-page-heading h1 {
            margin: 3px 0 5px;
            font-size: clamp(25px, 4vw, 40px);
            letter-spacing: -0.035em;
        }

        .dashboard-page-heading p {
            margin: 0;
            color: var(--muted);
            max-width: 780px;
            line-height: 1.6;
        }

        .dashboard-page-safety {
            flex: 0 0 auto;
            color: var(--green);
            font-size: 11px;
            font-weight: 800;
            letter-spacing: 0.08em;
            text-transform: uppercase;
        }

        .dashboard-single-panel {
            grid-template-columns: 1fr !important;
        }

        html[data-theme="terminal"] .dashboard-tabs {
            border-color: rgba(91, 255, 155, 0.20);
            background: rgba(5, 8, 6, 0.94);
            box-shadow: 0 8px 28px rgba(0, 0, 0, 0.26);
        }

        html[data-theme="terminal"] .dashboard-tab:hover {
            color: #baffd0;
            border-color: rgba(91, 255, 155, 0.24);
            background: rgba(91, 255, 155, 0.05);
        }

        html[data-theme="terminal"] .dashboard-tab.active {
            color: #d7ffe3;
            border-color: rgba(91, 255, 155, 0.36);
            background: rgba(91, 255, 155, 0.09);
        }

        @media (max-width: 760px) {
            .dashboard-tabs {
                top: 62px;
                margin-bottom: 12px;
                padding: 6px;
            }

            .dashboard-tab {
                min-height: 36px;
                padding: 7px 11px;
                font-size: 11px;
            }

            .dashboard-page-heading {
                align-items: flex-start;
                flex-direction: column;
            }
        }

        @media (max-width: 520px) {
            .dashboard-tabs {
                position: relative;
                top: auto;
            }
        }

    </style>
</head>

<body>
    <div class="refresh-progress" id="refreshProgress" aria-hidden="true"></div>

    <div class="topbar">
        <div class="topbar-inner">
            <div class="brand">
                <div class="brand-mark">◈</div>
                <div class="brand-copy">
                    <div class="brand-title">AI Meme Coin Sniper</div>
                    <div class="brand-subtitle">Solana research & paper-trading command center</div>
                </div>
            </div>

            <div class="top-status">

                <label class="theme-picker" title="Compare dashboard formats">
                    <span>FORMAT</span>
                    <select id="themeSelector" aria-label="Dashboard format">
                        <option value="blue">Blue Command</option>
                        <option value="midnight">Midnight Glass</option>
                        <option value="terminal">Pro Trader</option><!-- Pro Terminal legacy label -->
                        <option value="light">Modern Light</option>
                    </select>
                </label>

                <div class="pill">
                    <span class="status-dot" id="liveDot"></span>
                    <span id="liveStatus">LIVE DATA</span>
                </div>
                <div class="pill">PAPER / SIMULATION ONLY</div>
                <div class="pill" id="lastUpdatedPill">Updated —</div>
            </div>
        </div>
    </div>

    <main class="shell">

        <nav
            class="dashboard-tabs"
            id="dashboardPageNav"
            aria-label="Dashboard pages"
        >
            <button
                class="dashboard-tab active"
                type="button"
                data-page-target="overview"
            >Overview</button>

            <button
                class="dashboard-tab"
                type="button"
                data-page-target="trading"
            >Live Trading</button>

            <button
                class="dashboard-tab"
                type="button"
                data-page-target="legacy"
            >Legacy Research</button>

            <button
                class="dashboard-tab"
                type="button"
                data-page-target="strategy"
            >Strategy HQ</button>

            <button
                class="dashboard-tab"
                type="button"
                data-page-target="champion"
            >Champion &amp; Validation</button>

            <button
                class="dashboard-tab"
                type="button"
                data-page-target="history"
            >Learning &amp; History</button>
        </nav>

        <section
            class="dashboard-page-heading"
            id="dashboardPageHeading"
        >
            <div>
                <div class="eyebrow">Command center</div>
                <h1 id="dashboardPageTitle">Overview</h1>
                <p id="dashboardPageDescription"></p>
            </div>

            <div class="dashboard-page-safety">
                Paper / simulation only
            </div>
        </section>

        <section class="hero">
            <div>
                <div class="eyebrow">Performance intelligence</div>
                <h1>One view of the bot’s paper performance.</h1>
                <p>
                    Live scanner activity, portfolio performance, validation,
                    Champion/Challenger research, and safety controls in one responsive dashboard.
                </p>
            </div>

            <div class="hero-meta">
                <span class="pill">Auto refresh <strong>15s</strong></span>
                <span class="pill">No wallet</span>
                <span class="pill">No real trades</span>
            </div>
        </section>

        <section class="panel control-strip">
            <div class="control-block">
                <div class="control-label">Trading control</div>
                <div class="control-value">
                    <span id="emergencyStopStatus">Checking...</span>
                </div>
            </div>

            <div class="control-block">
                <div class="control-label">Daily simulation limits</div>
                <div class="daily-line">
                    <span>P/L <strong id="dailyPnl">$0.00</strong></span>
                    <span>TP <strong id="dailyTakeProfit">+$0.00</strong></span>
                    <span>SL <strong id="dailyStopLoss">$0.00</strong></span>
                    <span id="dailyLimitStatus">Checking...</span>
                </div>
            </div>

            <div class="control-actions">
                <button class="btn btn-danger" id="emergencyStopButton">
                    Emergency stop
                </button>
                <button class="btn btn-success" id="resumeTradingButton">
                    Resume simulation
                </button>
            </div>

            <div
                style="
                    margin-top:18px;
                    padding-top:16px;
                    border-top:1px solid var(--border);
                "
            >
                <div class="panel-title">
                    <h2 style="margin:0 0 4px 0;">
                        Daily paper limits
                    </h2>
                </div>

                <div class="metric-note" style="margin-bottom:14px;">
                    Runtime controls for the whole normal paper bot.
                    Existing positions continue exit management after a limit is hit.
                </div>

                <div class="status-list" style="margin-bottom:14px;">
                    <div class="status-row">
                        <span>Today's realized P/L</span>
                        <strong id="dailyLimitTodayPnl">
                            Checking...
                        </strong>
                    </div>

                    <div class="status-row">
                        <span>Daily limit status</span>
                        <strong id="dailyLimitRuntimeStatus">
                            Checking...
                        </strong>
                    </div>
                </div>

                <div
                    style="
                        display:grid;
                        grid-template-columns:
                            repeat(auto-fit,minmax(170px,1fr));
                        gap:12px;
                        align-items:end;
                    "
                >
                    <label>
                        <span class="metric-label">
                            Daily stop loss ($)
                        </span>

                        <input
                            id="dailyStopLossInput"
                            type="number"
                            min="0.01"
                            step="0.01"
                            inputmode="decimal"
                            style="
                                width:100%;
                                box-sizing:border-box;
                                margin-top:7px;
                                padding:10px 12px;
                                border-radius:8px;
                                border:1px solid var(--border);
                                background:transparent;
                                color:inherit;
                                font:inherit;
                            "
                        >
                    </label>

                    <label>
                        <span class="metric-label">
                            Daily take profit ($)
                        </span>

                        <input
                            id="dailyTakeProfitInput"
                            type="number"
                            min="0.01"
                            step="0.01"
                            inputmode="decimal"
                            style="
                                width:100%;
                                box-sizing:border-box;
                                margin-top:7px;
                                padding:10px 12px;
                                border-radius:8px;
                                border:1px solid var(--border);
                                background:transparent;
                                color:inherit;
                                font:inherit;
                            "
                        >
                    </label>

                    <button
                        class="btn btn-success"
                        id="saveDailyLimitsButton"
                        type="button"
                    >
                        Save daily limits
                    </button>
                </div>

                <div
                    class="metric-note"
                    id="dailyLimitEditorMessage"
                    style="margin-top:10px;"
                >
                    Simulation only ? password protected
                </div>
            </div>
        </section>

        <section class="metrics" aria-label="Portfolio metrics">
            <article class="metric primary">
                <div class="metric-label">Portfolio value</div>
                <div class="metric-value" id="portfolioValue">$0.00</div>
                <div class="metric-note">Cash + open position value</div>
            </article>

            <article class="metric primary">
                <div class="metric-label">Total P/L</div>
                <div class="metric-value" id="totalPnl">$0.00</div>
                <div class="metric-note">Current paper portfolio</div>
            </article>

            <article class="metric">
                <div class="metric-label">Realized P/L</div>
                <div class="metric-value" id="realizedPnl">$0.00</div>
                <div class="metric-note">Closed positions</div>
            </article>

            <article class="metric">
                <div class="metric-label">Unrealized P/L</div>
                <div class="metric-value" id="unrealizedPnl">$0.00</div>
                <div class="metric-note">Open positions</div>
            </article>

            <article class="metric">
                <div class="metric-label">Win rate</div>
                <div class="metric-value" id="winRate">0.00%</div>
                <div class="metric-note">Closed paper trades</div>
            </article>

            <article class="metric">
                <div class="metric-label">Profit factor</div>
                <div class="metric-value" id="profitFactor">0.00</div>
                <div class="metric-note">Gross wins / gross losses</div>
            </article>

            <article class="metric">
                <div class="metric-label">Total return</div>
                <div class="metric-value" id="totalReturn">0.00%</div>
                <div class="metric-note">Vs. starting balance</div>
            </article>

            <article class="metric">
                <div class="metric-label">Closed trades</div>
                <div class="metric-value" id="closedTrades">0</div>
                <div class="metric-note">Recorded outcomes</div>
            </article>

            <article class="metric">
                <div class="metric-label">Total fees paid</div>
                <div class="metric-value" id="totalFeesPaid">$0.00</div>
                <div class="metric-note">Simulated execution fees</div>
            </article>

            <article class="metric">
                <div class="metric-label">Active strategy</div>
                <div class="metric-value" id="activeStrategy">Checking...</div>
                <div class="metric-note" id="activeStrategyParameters">Canonical paper Champion</div>
            </article>
        </section>

        <section class="dashboard-grid">
            <article class="panel">
                <div class="panel-header">
                    <div class="panel-title">
                        <h2>Total P/L history</h2>
                        <p>
                            Cumulative realized P/L from closed trades.
                            The final “Now” point includes current unrealized P/L.
                        </p>
                    </div>

                    <div class="range-buttons" aria-label="P/L chart range">
                        <button class="range-btn" data-range="50">50</button>
                        <button class="range-btn" data-range="100">100</button>
                        <button class="range-btn" data-range="250">250</button>
                        <button class="range-btn active" data-range="all">All</button>
                    </div>
                </div>

                <div class="chart-wrap" id="pnlChartWrap">
                    <canvas id="pnlChart"></canvas>
                    <div class="chart-empty" id="pnlChartEmpty">
                        Closed trades will build the P/L curve automatically.
                    </div>
                </div>

                <div class="chart-stats">
                    <div class="chart-stat">
                        <div class="chart-stat-label">Chart end</div>
                        <div class="chart-stat-value" id="chartEndPnl">$0.00</div>
                    </div>
                    <div class="chart-stat">
                        <div class="chart-stat-label">Peak cumulative P/L</div>
                        <div class="chart-stat-value" id="chartPeakPnl">$0.00</div>
                    </div>
                    <div class="chart-stat">
                        <div class="chart-stat-label">Max realized drawdown</div>
                        <div class="chart-stat-value" id="chartDrawdown">$0.00</div>
                    </div>
                </div>
            </article>

            <aside class="panel">
                <div class="panel-header">
                    <div class="panel-title">
                        <h2>Portfolio snapshot</h2>
                        <p>Current paper account state</p>
                    </div>
                </div>

                <div class="status-list">
                    <div class="status-row">
                        <span>Starting balance</span>
                        <strong id="startingBalance">$0.00</strong>
                    </div>
                    <div class="status-row">
                        <span>Virtual cash</span>
                        <strong id="virtualBalance">$0.00</strong>
                    </div>
                    <div class="status-row">
                        <span>Open position value</span>
                        <strong id="openValue">$0.00</strong>
                    </div>
                    <div class="status-row">
                        <span>Winning trades</span>
                        <strong id="winningTrades">0</strong>
                    </div>
                    <div class="status-row">
                        <span>Losing trades</span>
                        <strong id="losingTrades">0</strong>
                    </div>
                    <div class="status-row">
                        <span>Average win</span>
                        <strong id="averageWin">$0.00</strong>
                    </div>
                    <div class="status-row">
                        <span>Average loss</span>
                        <strong id="averageLoss">$0.00</strong>
                    </div>
                    <div class="status-row">
                        <span>Best trade</span>
                        <strong id="bestTrade">$0.00</strong>
                    </div>
                    <div class="status-row">
                        <span>Worst trade</span>
                        <strong id="worstTrade">$0.00</strong>
                    </div>
                </div>
            </aside>
        </section>

        <section class="split-grid">
            <article class="panel">
                <div class="panel-header">
                    <div class="panel-title">
                        <h2>Held-out validation</h2>
                        <p>Fresh observations isolated by validation run ID</p>
                    </div>
                </div>

                <div class="mini-grid">
                    <div class="mini-card">
                        <div class="mini-label">Active run</div>
                        <div class="mini-value" id="validationRunId">validation_1</div>
                    </div>
                    <div class="mini-card">
                        <div class="mini-label">Progress</div>
                        <div class="mini-value">
                            <span id="validationObservations">0</span>
                            /
                            <span id="validationMinimum">100</span>
                        </div>
                    </div>
                    <div class="mini-card">
                        <div class="mini-label">Remaining</div>
                        <div class="mini-value" id="validationRemaining">100</div>
                    </div>
                    <div class="mini-card">
                        <div class="mini-label">Status</div>
                        <div class="mini-value" id="validationStatus">COLLECTING</div>
                    </div>
                </div>
            </article>

            <article class="panel">
                <div class="panel-header">
                    <div class="panel-title">
                        <h2>Scanner health</h2>
                        <p>Latest scanner cycle</p>
                    </div>
                </div>

                <div class="mini-grid">
                    <div class="mini-card">
                        <div class="mini-label">Last scan</div>
                        <div class="mini-value" id="lastScan">N/A</div>
                    </div>
                    <div class="mini-card">
                        <div class="mini-label">Scanned</div>
                        <div class="mini-value" id="scanned">0</div>
                    </div>
                    <div class="mini-card">
                        <div class="mini-label">Passing</div>
                        <div class="mini-value positive" id="passing">0</div>
                    </div>
                    <div class="mini-card">
                        <div class="mini-label">Failing</div>
                        <div class="mini-value" id="failing">0</div>
                    </div>
                </div>
            </article>
        </section>

        <section class="panel table-panel">
            <div class="panel-header">
                <div class="panel-title">
                    <h2>Champion vs. Challenger</h2>
                    <p>Shadow simulation only — no automatic production promotion</p>
                </div>
                <span class="badge" id="ccAutoPromotion">Checking...</span>
            </div>

            <div class="strategy-columns">
                <div class="strategy-card champion">
                    <div class="strategy-name">Champion — Strategy 14</div>
                    <div class="strategy-line">
                        <span>Closed trades</span>
                        <strong id="championTrades">0</strong>
                    </div>
                    <div class="strategy-line">
                        <span>Win rate</span>
                        <strong id="championWinRate">0.00%</strong>
                    </div>
                    <div class="strategy-line">
                        <span>Simulated P/L</span>
                        <strong id="championPnl">$0.00</strong>
                    </div>
                    <div class="strategy-line">
                        <span>Profit factor</span>
                        <strong id="championPf">N/A</strong>
                    </div>
                </div>

                <div class="strategy-card">
                    <div class="strategy-name">Challenger — Challenger 1</div>
                    <div class="strategy-line">
                        <span>Closed trades</span>
                        <strong id="challengerTrades">0</strong>
                    </div>
                    <div class="strategy-line">
                        <span>Win rate</span>
                        <strong id="challengerWinRate">0.00%</strong>
                    </div>
                    <div class="strategy-line">
                        <span>Simulated P/L</span>
                        <strong id="challengerPnl">$0.00</strong>
                    </div>
                    <div class="strategy-line">
                        <span>Profit factor</span>
                        <strong id="challengerPf">N/A</strong>
                    </div>
                </div>
            </div>

            <div class="status-list">
                <div class="status-row">
                    <span>Validation</span>
                    <strong id="ccValidationReady">Checking...</strong>
                </div>
                <div class="status-row">
                    <span>Shadow sample</span>
                    <strong id="ccShadowReady">Checking...</strong>
                </div>
                <div class="status-row">
                    <span>Final evaluation</span>
                    <strong id="ccFinalReady">Checking...</strong>
                </div>
                <div class="status-row">
                    <span>Challenger result</span>
                    <strong id="ccChallengerResult">Checking...</strong>
                </div>
            </div>
        </section>


        <section class="advanced-surfaces" id="productionAdvancedSurfaces">
            <div class="advanced-heading">
                <div>
                    <h2>Strategy intelligence & safety</h2>
                    <p>Production read-only research, Champion, experiment, and historical-memory surfaces.</p>
                </div>
                <span class="badge">READ ONLY</span>
            </div>
<section>
    <h2>?? Learning Engine</h2>

    <div class="muted">
        Read-only summary of the latest persisted
        Phase 3 Learning Engine evaluation.
    </div>

    <div class="grid">
        <div class="card">
            <div class="label">Evaluations</div>
            <div
                class="value"
                id="learningEvaluationCount"
            >0</div>
        </div>

        <div class="card">
            <div class="label">Latest Result</div>
            <div
                class="value"
                id="learningResult"
            >WAITING FOR DATA</div>
        </div>

        <div class="card">
            <div class="label">Champion</div>
            <div
                class="value"
                id="learningChampionVersion"
            >UNKNOWN</div>
        </div>

        <div class="card">
            <div class="label">Recorded At</div>
            <div
                class="value"
                id="learningRecordedAt"
            >N/A</div>
        </div>

        <div class="card">
            <div class="label">Proposal</div>
            <div
                class="value"
                id="learningProposalId"
            >NONE</div>
        </div>

        <div class="card">
            <div class="label">Evidence Ready</div>
            <div
                class="value"
                id="learningEvidenceReady"
            >NO</div>
        </div>

        <div class="card">
            <div class="label">Development Rows</div>
            <div
                class="value"
                id="learningDevelopmentRows"
            >0</div>
        </div>

        <div class="card">
            <div class="label">Usable Outcomes</div>
            <div
                class="value"
                id="learningUsableOutcomes"
            >0</div>
        </div>

        <div class="card">
            <div class="label">Wins</div>
            <div
                class="value"
                id="learningWins"
            >0</div>
        </div>

        <div class="card">
            <div class="label">Losses</div>
            <div
                class="value"
                id="learningLosses"
            >0</div>
        </div>

        <div class="card">
            <div class="label">Breakevens</div>
            <div
                class="value"
                id="learningBreakevens"
            >0</div>
        </div>

        <div class="card">
            <div class="label">Score Threshold</div>
            <div
                class="value"
                id="learningScoreThreshold"
            >N/A</div>
        </div>

        <div class="card">
            <div class="label">Stop Loss</div>
            <div
                class="value"
                id="learningStopLoss"
            >N/A</div>
        </div>

        <div class="card">
            <div class="label">Take Profit</div>
            <div
                class="value"
                id="learningTakeProfit"
            >N/A</div>
        </div>
    </div>

    <div class="muted">
        <strong>Blocking Reasons:</strong>
        <span id="learningBlockingReasons">NONE</span>
    </div>

    <div
        class="muted"
        style="overflow-wrap: anywhere;"
    >
        <strong>Dataset Fingerprint:</strong>
        <code id="learningFingerprint">N/A</code>
    </div>
</section>

<div
    id="phase4ExperimentPanel"
    style="
        margin: 20px 0;
        padding: 18px;
        border: 1px solid #444;
        border-radius: 12px;
    "
>
    <h2>
        Phase 4 Challenger Experiment Engine
    </h2>

    <div
        style="
            display: grid;
            grid-template-columns:
                repeat(auto-fit, minmax(180px, 1fr));
            gap: 12px;
        "
    >
        <div>
            <strong>Status</strong><br>
            <span id="phase4Status">-</span>
        </div>

        <div>
            <strong>Decision</strong><br>
            <span id="phase4Decision">-</span>
        </div>

        <div>
            <strong>Champion</strong><br>
            <span id="phase4Champion">-</span>
        </div>

        <div>
            <strong>Challenger</strong><br>
            <span id="phase4Challenger">-</span>
        </div>

        <div>
            <strong>Observations</strong><br>
            <span id="phase4Observations">-</span>
        </div>

        <div>
            <strong>Evidence Ready</strong><br>
            <span id="phase4EvidenceReady">-</span>
        </div>

        <div>
            <strong>Champion Closed Trades</strong><br>
            <span id="phase4ChampionTrades">-</span>
        </div>

        <div>
            <strong>Challenger Closed Trades</strong><br>
            <span id="phase4ChallengerTrades">-</span>
        </div>

        <div>
            <strong>Promotion Status</strong><br>
            <span id="phase4PromotionStatus">-</span>
        </div>

        <div>
            <strong>Completed Experiments</strong><br>
            <span id="phase4HistoryTotal">-</span>
        </div>
    </div>

    <div style="margin-top: 14px;">
        <strong>Evidence Blockers</strong><br>
        <span id="phase4EvidenceBlockers">
            -
        </span>
    </div>

    <div style="margin-top: 10px;">
        <strong>Decision Reasons</strong><br>
        <span id="phase4DecisionReasons">
            -
        </span>
    </div>

    <div style="margin-top: 10px;">
        <strong>Rejection Reasons</strong><br>
        <span id="phase4RejectionReasons">
            -
        </span>
    </div>

    <div style="margin-top: 14px;">
        <strong>Safety:</strong>
        <span id="phase4Safety">
            automatic promotion disabled /
            Champion mutation disabled /
            real-money execution disabled
        </span>
    </div>
</div>

<div
        class="card"
        id="phase5ChampionControlPlane"
        style="margin-bottom: 18px;"
    >
        <h3>🛡️ Phase 5 Champion Control Plane</h3>

        <div class="grid">
            <div>
                <strong>Canonical Champion</strong><br>

                Version:
                <span id="phase5ChampionVersion">
                    Checking...
                </span><br>

                Fingerprint:
                <span id="phase5ChampionFingerprint">
                    Checking...
                </span><br>

                Parameters:
                <span id="phase5ChampionParameters">
                    Checking...
                </span>
            </div>

            <div>
                <strong>Promotion Status</strong><br>

                History:
                <span id="phase5PromotionHistory">
                    Checking...
                </span><br>

                Recovery:
                <span id="phase5PromotionRecovery">
                    Checking...
                </span>
            </div>

            <div>
                <strong>Rollback Status</strong><br>

                Snapshots:
                <span id="phase5RollbackSnapshots">
                    Checking...
                </span><br>

                History:
                <span id="phase5RollbackHistory">
                    Checking...
                </span>
            </div>
        </div>

        <div style="margin-top: 12px;">
            <strong>Safety Controls</strong><br>

            Automatic promotion:
            <span id="phase5PromotionSafety">
                Checking...
            </span><br>

            Automatic rollback:
            <span id="phase5RollbackSafety">
                Checking...
            </span><br>

            Manual rollback:
            <span id="phase5ManualRollbackSafety">
                Checking...
            </span><br>

            Real-money execution:
            <span id="phase5RealMoneySafety">
                Checking...
            </span>
        </div>

        <div class="muted" style="margin-top: 10px;">
            Read-only status only. This dashboard cannot
            promote or roll back the Champion.
        </div>
    </div>

<section class="foundry-live-panel" id="foundryStrategyHQPanel" aria-label="Phase 24 Strategy HQ">
  <div class="foundry-hero-row">
    <div class="foundry-title-wrap">
      <div class="foundry-flask" aria-hidden="true">⚗</div>
      <div>
        <div class="foundry-title-line">
          <h2>Strategy HQ</h2>
          <span class="foundry-live-badge"><span class="foundry-pulse"></span> AUTONOMOUS STRATEGY FOUNDRY RUNNING 24/7</span>
        </div>
        <div class="foundry-flow">Research → Evidence → Validate → Store → Manual Review</div>
        <div class="foundry-subtitle">Real Foundry state only. No fake P/L, win rate, or testing activity is displayed.</div>
      </div>
    </div>
    <div class="foundry-runtime-chip">
      <span class="foundry-runtime-label">Runtime</span>
      <strong id="foundryHQStatus">LOADING</strong>
      <span id="foundryHQLastCycle">Waiting for first status…</span>
    </div>
  </div>

  <div class="foundry-kpis">
    <article class="foundry-kpi foundry-kpi-blue"><span>⚙</span><div><small>Current Cycle</small><strong id="foundryHQCycle">—</strong><em>5-minute research orchestration</em></div></article>
    <article class="foundry-kpi foundry-kpi-cyan"><span>◫</span><div><small>Strategies in Store</small><strong id="foundryHQStrategies">0</strong><em>Persistent Foundry candidates</em></div></article>
    <article class="foundry-kpi foundry-kpi-green"><span>↗</span><div><small>Promising</small><strong id="foundryHQPromising">0</strong><em>Awaiting / gathering evidence</em></div></article>
    <article class="foundry-kpi foundry-kpi-gold"><span>✓</span><div><small>Qualified</small><strong id="foundryHQQualified">0</strong><em>Passed every qualification gate</em></div></article>\n    <article class="foundry-kpi foundry-kpi-purple"><span>🧬</span><div><small>Evolvable Variables</small><strong id="foundryHQVariables">55</strong><em>Entry → execution research genome</em></div></article>
  </div>

  <div class="foundry-main-grid">
    <article class="foundry-box foundry-activity-box">
      <div class="foundry-box-head"><h3>⌁ Live Research Activity</h3><span class="foundry-live-mini" id="foundryHQWorkerBadge">CHECKING</span></div>
      <div id="foundryHQActivity" class="foundry-activity-list"><div class="foundry-empty">Loading real Foundry runtime state…</div></div>
    </article>

    <article class="foundry-box foundry-candidate-box">
      <div class="foundry-box-head"><h3>↗ Top 5 Strategy Candidates</h3><span id="foundryHQCandidateCount">0 tracked</span></div>
      <div class="foundry-table-wrap">
        <table class="foundry-table">
          <thead><tr><th>Strategy</th><th>Stage</th><th>Trades</th><th>Win Rate</th><th>Fees Paid</th><th>Realized P&amp;L</th><th>PF</th></tr></thead>
          <tbody id="foundryHQCandidateRows"><tr><td colspan="7">Waiting for Strategy Store…</td></tr></tbody>
        </table>
      </div>
    </article>

    <article class="foundry-box foundry-progress-box">
      <div class="foundry-box-head"><h3>⟳ Foundry Progress</h3><span id="foundryHQProgressCycle">Cycle —</span></div>
      <div class="foundry-progress-list">
        <div class="foundry-progress-row"><div><b>1</b><span>Research swarm</span><strong id="foundryProgressResearchText">0/240</strong></div><div class="foundry-track"><i id="foundryProgressResearch"></i></div></div>
        <div class="foundry-progress-row"><div><b>2</b><span>Persistent Strategy Store</span><strong id="foundryProgressStoreText">0/240</strong></div><div class="foundry-track"><i id="foundryProgressStore"></i></div></div>
        <div class="foundry-progress-row"><div><b>3</b><span>Validation</span><strong id="foundryProgressValidationText">0</strong></div><div class="foundry-track"><i id="foundryProgressValidation"></i></div></div>
        <div class="foundry-progress-row"><div><b>4</b><span>Sealed testing</span><strong id="foundryProgressSealedText">0</strong></div><div class="foundry-track"><i id="foundryProgressSealed"></i></div></div>
        <div class="foundry-progress-row"><div><b>5</b><span>Qualified for review</span><strong id="foundryProgressQualifiedText">0</strong></div><div class="foundry-track"><i id="foundryProgressQualified"></i></div></div>
      </div>
    </article>
  </div>

  <div class="foundry-bottom-grid">
    <article class="foundry-box foundry-champion-box">
      <div class="foundry-box-head"><h3>🏆 Current Paper-Bot Champion</h3><span class="foundry-gold-pill">ACTIVE</span></div>
      <div class="foundry-champion-name" id="foundryCurrentChampion">Loading…</div>
      <div class="foundry-champion-stats">
        <div><small>Paper Balance</small><strong id="foundryPaperBalance">—</strong></div>
        <div><small>Closed Trades</small><strong id="foundryPaperClosed">—</strong></div>
        <div><small>Open Positions</small><strong id="foundryPaperOpen">—</strong></div>
      </div>
      <div class="foundry-champion-params" id="foundryChampionParams">Loading Champion parameters…</div>
    </article>

    <article class="foundry-box foundry-promotion-box">
      <div class="foundry-box-head"><h3>⚡ Promote a Strategy — Simple 3-Step Process</h3><span>MANUAL ONLY</span></div>
      <div class="foundry-promotion-steps">
        <div class="foundry-step"><b>1</b><div><strong>Select</strong><span>Only QUALIFIED strategies appear here.</span></div></div>
        <div class="foundry-step"><b>2</b><div><strong>Review</strong><span>View the full genome and compare evidence.</span></div></div>
        <div class="foundry-step"><b>3</b><div><strong>Activate</strong><span>Set the selected strategy as Foundry Champion.</span></div></div>
      </div>
      <div class="foundry-promotion-controls">
        <select id="foundryPromotionSelect" aria-label="Qualified Foundry strategy"><option value="">No qualified strategies yet</option></select>
        <button type="button" id="foundryReviewButton" title="VIEW COMPLETE STRATEGY / COMPARE WITH CURRENT CHAMPION" onclick="reviewSelectedFoundryStrategy()" disabled>REVIEW</button>
        <button type="button" id="foundryActivateButton" class="foundry-action-primary" onclick="activateSelectedFoundryStrategy()" disabled>SET AS FOUNDRY CHAMPION</button>
      </div>
      <div class="foundry-production-warning"><strong>Paper-bot activation is NOT connected yet.</strong> This button does not replace <span id="foundryProductionChampionInline">strategy_16</span>. The production bridge remains intentionally disabled until we build and verify it separately.</div>
      <button type="button" class="foundry-disabled-production" disabled title="Production activation bridge is intentionally disconnected">PROMOTE TO PAPER BOT — NOT CONNECTED</button>
      <button id="foundryHQRollbackButton" class="foundry-rollback" type="button" onclick="rollbackFoundryChampion()">ROLL BACK FOUNDRY CHAMPION</button>
    </article>
  </div>

  <article class="foundry-safety-strip">
    <div><span class="foundry-safe-dot"></span><small>Simulation Mode</small><strong>ACTIVE</strong></div>
    <div><span class="foundry-block-dot"></span><small>Auto Promotion</small><strong>DISABLED</strong></div>
    <div><span class="foundry-block-dot"></span><small>Real-Money Trading</small><strong>DISABLED</strong></div>
    <div><span class="foundry-block-dot"></span><small>Wallet Authority</small><strong>NONE</strong></div>
    <div><span class="foundry-safe-dot"></span><small>Research Only</small><strong>ENABLED</strong></div>
    <div><span class="foundry-block-dot"></span><small>Production Connected</small><strong id="foundryProductionConnected">DISABLED</strong></div>
    <div><span class="foundry-safe-dot"></span><small>System</small><strong id="foundrySystemHealth">CHECKING</strong></div>
  </article>
</section>




<section id="experimentDatabasePanel">
    <h2>🧠 Experiment Database — Historical Memory</h2>

    <div class="muted">
        READ-ONLY HISTORICAL MEMORY — this panel can inspect prior
        experiments and evidence only. It has no Champion or execution
        authority.
    </div>

    <div class="grid">
        <div class="card">
            <div class="label">DATABASE STATUS</div>
            <div class="value" id="experimentDatabaseStatus">
                LOADING
            </div>
        </div>

        <div class="card">
            <div class="label">IMMUTABLE REVISIONS</div>
            <div class="value" id="experimentDatabaseRevisions">
                0
            </div>
        </div>

        <div class="card">
            <div class="label">UNIQUE TESTS</div>
            <div class="value" id="experimentDatabaseTests">
                0
            </div>
        </div>

        <div class="card">
            <div class="label">REJECTED REVISIONS</div>
            <div class="value" id="experimentDatabaseRejected">
                0
            </div>
        </div>
    </div>

    <div class="card">
        <div class="label">SOURCE EVIDENCE IDENTITY</div>
        <div
            id="experimentDatabaseSourceHash"
            style="overflow-wrap:anywhere;"
        >
            —
        </div>
    </div>

    <div class="table-wrapper">
        <table>
            <thead>
                <tr>
                    <th>Test</th>
                    <th>Proposal</th>
                    <th>Champion</th>
                    <th>Challenger</th>
                    <th>Status</th>
                    <th>Decision</th>
                    <th>Parameter Identity</th>
                </tr>
            </thead>
            <tbody id="experimentDatabaseRows">
                <tr>
                    <td colspan="7">
                        Loading historical experiment memory...
                    </td>
                </tr>
            </tbody>
        </table>
    </div>

    <details>
        <summary>Champion / Challenger relationship memory</summary>
        <pre
            id="experimentDatabaseRelationshipSummary"
            style="white-space:pre-wrap;overflow-wrap:anywhere;"
        >Loading...</pre>
    </details>

    <details>
        <summary>Proposal → experiment → decision linkage</summary>
        <pre
            id="experimentDatabaseLifecycleSummary"
            style="white-space:pre-wrap;overflow-wrap:anywhere;"
        >Loading...</pre>
    </details>

    <details>
        <summary>Rejected / negative experiment memory</summary>
        <pre
            id="experimentDatabaseNegativeSummary"
            style="white-space:pre-wrap;overflow-wrap:anywhere;"
        >Loading...</pre>
    </details>


    


<div class="card" id="phase23EvolutionPanel" hidden style="display:none;margin-bottom:18px;">
        <div style="display:flex;justify-content:space-between;gap:12px;align-items:center;flex-wrap:wrap;">
            <div>
                <h3 style="margin-bottom:4px;">Phase 23 Continuous Strategy Evolution</h3>
                <div class="muted">64 independent shadow strategies  |  unlimited simulated research capital  |  manual promotion only</div>
            </div>
            <span id="phase23Status" class="status-pill">STARTING</span>
        </div>
        <div class="grid" style="margin-top:14px;">
            <div><strong>Generation</strong><br><span id="phase23Generation">0</span></div>
            <div><strong>Research Cycles</strong><br><span id="phase23Cycles">0</span></div>
            <div><strong>Shadow Entries</strong><br><span id="phase23Entries">0</span></div>
            <div><strong>Shadow Exits</strong><br><span id="phase23Exits">0</span></div>
            <div><strong>Population</strong><br><span id="phase23Population">64</span></div>
            <div><strong>Last Evolution</strong><br><span id="phase23LastEvolution">Waiting...</span></div>
        </div>
        <div style="margin-top:14px;overflow:auto;">

        <div
            id="phase23PromotionRequirements"
            style="
                margin: 12px 0 14px;
                padding: 12px 14px;
                border: 1px solid rgba(74, 222, 128, 0.22);
                border-radius: 8px;
                background: rgba(74, 222, 128, 0.035);
            "
        >
            <div
                style="
                    font-weight: 800;
                    margin-bottom: 8px;
                "
            >
                Promotion Requirements
            </div>

            <div
                style="
                    display: flex;
                    flex-wrap: wrap;
                    gap: 8px 22px;
                    font-size: 12px;
                    line-height: 1.6;
                "
            >
                <span>
                    Top 5:
                    <strong>REQUIRED</strong>
                </span>

                <span>
                    Closed trades:
                    <strong id="phase23ReqTrades">
                        Loading...
                    </strong>
                </span>

                <span>
                    Promotion:
                    <strong>MANUAL ONLY</strong>
                </span>

                <span>
                    Authorization:
                    <strong>PASSWORD + CONFIRMATION</strong>
                </span>

                <span>
                    95% floor:
                    <strong>RANKING EVIDENCE</strong>
                </span>
            </div>

            <div
                style="
                    margin-top: 8px;
                    opacity: 0.72;
                    font-size: 11px;
                    line-height: 1.5;
                "
            >
                The 95% confidence floor remains visible as
                research evidence. The promotion button unlocks
                when a current Top-5 strategy satisfies the live
                closed-trade requirement reported by Phase 23.
            </div>
        </div>

<table>
                <thead><tr><th>Rank</th><th>Strategy</th><th>Parameters</th><th>Trades</th><th>Observed WR</th><th>95% Floor</th><th>PF</th><th>Expectancy</th><th>Drawdown</th><th>Action</th></tr></thead>
                <tbody id="phase23Leaderboard"><tr><td colspan="10" class="muted">Collecting research evidence...</td></tr></tbody>
            </table>
        </div>
        <div class="muted" style="margin-top:10px;">
            Automatic production promotion: DISABLED  |  Real-money execution: DISABLED  |  Research continues after manual promotion.
        </div>
    </div>

<div class="muted">
        Historical memory is informational only. Existing source histories
        remain authoritative.
    </div>
</section>

<section id="phase21ResearchPanel">
    <h2>Overnight Strategy Research - Improvement Tracker</h2>

    <div class="muted">
        Research-only strategy evidence. The research Champion remains
        separate from the production-paper Champion.
    </div>

    <div class="grid" style="margin-top: 14px;">
        <div class="card">
            <div class="label">RESEARCH STATUS</div>
            <div class="value" id="p21ResearchStatus">WAITING</div>
        </div>
        <div class="card">
            <div class="label">CURRENT PAPER WIN RATE</div>
            <div class="value" id="p21PaperWinRate">N/A</div>
        </div>
        <div class="card">
            <div class="label">BASELINE VALIDATION</div>
            <div class="value" id="p21BaselineWinRate">N/A</div>
        </div>
        <div class="card">
            <div class="label">RESEARCH CHAMPION WIN RATE</div>
            <div class="value" id="p21ResearchWinRate">N/A</div>
        </div>
        <div class="card">
            <div class="label">WIN-RATE IMPROVEMENT</div>
            <div class="value" id="p21Improvement">N/A</div>
        </div>
        <div class="card">
            <div class="label">95% CONFIDENCE FLOOR</div>
            <div class="value" id="p21Wilson">N/A</div>
        </div>
        <div class="card">
            <div class="label">PROFIT FACTOR</div>
            <div class="value" id="p21ProfitFactor">N/A</div>
        </div>
        <div class="card">
            <div class="label">EXPECTANCY / TRADE</div>
            <div class="value" id="p21Expectancy">N/A</div>
        </div>
        <div class="card">
            <div class="label">MAX DRAWDOWN</div>
            <div class="value" id="p21Drawdown">N/A</div>
        </div>
        <div class="card">
            <div class="label">VALIDATION TRADES</div>
            <div class="value" id="p21ValidationTrades">0</div>
        </div>
        <div class="card">
            <div class="label">GENERALIZATION GAP</div>
            <div class="value" id="p21GeneralizationGap">N/A</div>
        </div>
        <div class="card">
            <div class="label">CANDIDATES / ELIGIBLE</div>
            <div class="value" id="p21Candidates">0 / 0</div>
        </div>
        <div class="card">
            <div class="label">RESEARCH CYCLES</div>
            <div class="value" id="p21Cycles">0</div>
        </div>
        <div class="card">
            <div class="label">LAST OPTIMIZATION</div>
            <div class="value" id="p21LastCycle" style="font-size: 15px;">N/A</div>
        </div>
        <div class="card">
            <div class="label">BEST ENTRY FILTER</div>
            <div class="value" id="p21BestFilter" style="font-size: 15px;">BASELINE</div>
        </div>
        <div class="card">
            <div class="label">RESEARCH CHAMPION</div>
            <div class="value" id="p21Champion" style="font-size: 15px;">NONE YET</div>
        </div>
    </div>

    <div class="card" style="margin-top: 14px;">
        <div class="label">PROGRESS TOWARD &gt;50% VALIDATED WIN RATE</div>
        <div style="height: 18px; border-radius: 9px; overflow: hidden; background: rgba(255,255,255,0.10); margin-top: 8px;">
            <div id="p21TargetBar" style="height: 100%; width: 0%; background: currentColor; opacity: 0.75;"></div>
        </div>
        <div style="margin-top: 8px;">
            <span id="p21TargetText">Waiting for validation evidence...</span>
        </div>
    </div>

    <div class="grid" style="margin-top: 14px;">
        <div class="card">
            <div class="label">LIQUIDITY FEATURE COVERAGE</div>
            <div class="value" id="p21LiquidityCoverage">0.00%</div>
        </div>
        <div class="card">
            <div class="label">SCORE FEATURE COVERAGE</div>
            <div class="value" id="p21ScoreCoverage">0.00%</div>
        </div>
        <div class="card">
            <div class="label">TRANSACTION FEATURE COVERAGE</div>
            <div class="value" id="p21TransactionsCoverage">0.00%</div>
        </div>
        <div class="card">
            <div class="label">BUY/SELL RATIO COVERAGE</div>
            <div class="value" id="p21RatioCoverage">0.00%</div>
        </div>
    </div>

    <div class="table-wrapper" style="margin-top: 14px;">
        <table>
            <thead>
                <tr>
                    <th>Top Candidate</th>
                    <th>Eligible</th>
                    <th>Validation Trades</th>
                    <th>Win Rate</th>
                    <th>95% Floor</th>
                    <th>Expectancy</th>
                    <th>Profit Factor</th>
                    <th>Gen. Gap</th>
                </tr>
            </thead>
            <tbody id="p21CandidateTable">
                <tr><td colspan="8">Waiting for research evidence...</td></tr>
            </tbody>
        </table>
    </div>

    <div class="muted" style="margin-top: 12px;">
        <strong>RESEARCH ONLY - SEPARATE FROM PRODUCTION.</strong>
        The final 20% holdout remains sealed from overnight ranking.
        Automatic production Champion changes and live execution remain disabled.
    </div>
</section>
        </section>

<section class="panel table-panel">
            <div class="panel-header">
                <div class="panel-title">
                    <h2>🔎 Live Token Scanner</h2>
                    <p>Latest candidate market snapshot</p>
                </div>
                <span class="badge" id="scannerCountBadge">0 tokens</span>
            </div>

            <div class="table-wrapper">
                <table>
                    <thead>
                        <tr>
                            <th>Token</th>
                            <th>Symbol</th>
                            <th>Price</th>
                            <th>Liquidity</th>
                            <th>24h Volume</th>
                            <th>Buys</th>
                            <th>Sells</th>
                            <th>Transactions</th>
                            <th>Score</th>
                            <th>Status</th>
                        </tr>
                    </thead>
                    <tbody id="tokenTable"></tbody>
                </table>
            </div>
        </section>

        <section class="panel table-panel">
            <div class="panel-header">
                <div class="panel-title">
                    <h2>Open paper positions</h2>
                    <p>Current simulated exposure</p>
                </div>
                <span class="badge" id="openCountBadge">0 open</span>
            </div>

            <div class="table-wrapper">
                <table>
                    <thead>
                        <tr>
                            <th>Token</th>
                            <th>Symbol</th>
                            <th>Entry</th>
                            <th>Current</th>
                            <th>Value</th>
                            <th>P/L</th>
                            <th>P/L %</th>
                            <th>Entry Score</th>
                        </tr>
                    </thead>
                    <tbody id="positionTable"></tbody>
                </table>
            </div>
        </section>

        <section class="panel table-panel">
            <div class="panel-header">
                <div class="panel-title">
                    <h2>Closed paper trades</h2>
                    <p>Newest recorded outcomes</p>
                </div>
                <span class="badge" id="closedCountBadge">0 closed</span>
            </div>

            <div class="table-wrapper">
                <table>
                    <thead>
                        <tr>
                            <th>Token</th>
                            <th>Symbol</th>
                            <th>Entry</th>
                            <th>Exit</th>
                            <th>P/L</th>
                            <th>P/L %</th>
                            <th>Reason</th>
                        </tr>
                    </thead>
                    <tbody id="closedTable"></tbody>
                </table>
            </div>
        </section>

        <footer class="footer">
            <span>AI Meme Coin Sniper  |  Research / paper simulation only</span>
            <span>No wallet  |  No signing  |  No real trades</span>
        </footer>
    </main>

    <script>
        const REFRESH_MS = 15000;

        const DASHBOARD_THEME_KEY = "ai_sniper_dashboard_theme";

        function applyDashboardTheme(theme, persist = true) {
            const allowed = new Set([
                "blue",
                "midnight",
                "terminal",
                "light"
            ]);

            const next = allowed.has(theme) ? theme : "terminal";

            if (next === "blue") {
                document.documentElement.removeAttribute("data-theme");
            } else {
                document.documentElement.setAttribute("data-theme", next);
            }

            const selector = document.getElementById("themeSelector");

            if (selector && selector.value !== next) {
                selector.value = next;
            }

            if (persist) {
                try {
                    localStorage.setItem(DASHBOARD_THEME_KEY, next);
                } catch (error) {
                    console.debug("Theme preference was not persisted.", error);
                }
            }

            requestAnimationFrame(() => {
                renderPnlChart(
                    latestClosedTrades,
                    latestTotalPnl
                );
            });
        }

        function initializeDashboardTheme() {
            let saved = "terminal";

            try {
                saved = localStorage.getItem(DASHBOARD_THEME_KEY) || "terminal";
            } catch (error) {
                saved = "terminal";
            }

            applyDashboardTheme(saved, false);

            const selector = document.getElementById("themeSelector");

            if (selector) {
                selector.addEventListener("change", event => {
                    applyDashboardTheme(event.target.value, true);
                });
            }
        }


        let latestClosedTrades = [];
        let latestTotalPnl = 0;
        let chartRange = "all";
        let refreshInFlight = false;
        let chartAnimationFrame = null;

        function numberValue(value, fallback = 0) {
            const parsed = Number(value);
            return Number.isFinite(parsed) ? parsed : fallback;
        }

        function money(value) {
            const number = numberValue(value);

            return "$" + number.toLocaleString(undefined, {
                minimumFractionDigits: 2,
                maximumFractionDigits: 2
            });
        }

        function signedMoney(value) {
            const number = numberValue(value);
            return (number >= 0 ? "+" : "") + money(number);
        }

        function price(value) {
            if (value === null || value === undefined || value === "") {
                return "N/A";
            }

            const number = Number(value);

            if (!Number.isFinite(number)) {
                return "N/A";
            }

            return "$" + number.toLocaleString(undefined, {
                maximumFractionDigits: 10
            });
        }

        function pnlClass(value) {
            return numberValue(value) >= 0 ? "positive" : "negative";
        }

        function escapeHtml(value) {
            return String(value ?? "")
                .replaceAll("&", "&amp;")
                .replaceAll("<", "&lt;")
                .replaceAll(">", "&gt;")
                .replaceAll('"', "&quot;")
                .replaceAll("'", "&#039;");
        }

        function setText(id, value, className = null) {
            const element = document.getElementById(id);

            if (!element) {
                return;
            }

            const next = String(value);

            if (element.textContent !== next) {
                element.textContent = next;
                element.classList.remove("value-flash");
                void element.offsetWidth;
                element.classList.add("value-flash");
            }

            if (className !== null) {
                element.classList.remove(
                    "positive",
                    "negative",
                    "blocked",
                    "muted"
                );

                if (className) {
                    element.classList.add(className);
                }
            }
        }

        async function fetchJson(url, options = undefined) {
            const response = await fetch(url, {
                cache: "no-store",
                ...options
            });

            if (!response.ok) {
                throw new Error(
                    `${url} returned HTTP ${response.status}`
                );
            }

            return response.json();
        }

        function tradeTimeValue(trade, index) {
            const candidates = [
                trade.closed_at,
                trade.closed_at_utc,
                trade.exit_at,
                trade.exit_time,
                trade.exit_timestamp,
                trade.timestamp
            ];

            for (const value of candidates) {
                if (value === null || value === undefined || value === "") {
                    continue;
                }

                const parsed = Date.parse(value);

                if (Number.isFinite(parsed)) {
                    return parsed;
                }

                const numeric = Number(value);

                if (Number.isFinite(numeric)) {
                    return numeric > 100000000000
                        ? numeric
                        : numeric * 1000;
                }
            }

            return index;
        }

        function tradeTimeLabel(trade, index) {
            const candidates = [
                trade.closed_at,
                trade.closed_at_utc,
                trade.exit_at,
                trade.exit_time,
                trade.exit_timestamp,
                trade.timestamp
            ];

            for (const value of candidates) {
                if (value === null || value === undefined || value === "") {
                    continue;
                }

                const parsed = new Date(value);

                if (!Number.isNaN(parsed.getTime())) {
                    return parsed.toLocaleString(undefined, {
                        month: "short",
                        day: "numeric",
                        hour: "numeric",
                        minute: "2-digit"
                    });
                }
            }

            return `Trade ${index + 1}`;
        }

        function orderedClosedTrades(closed) {
            return closed
                .map((trade, index) => ({
                    trade,
                    index,
                    sortValue: tradeTimeValue(trade, index)
                }))
                .sort((a, b) => {
                    if (a.sortValue === b.sortValue) {
                        return a.index - b.index;
                    }

                    return a.sortValue - b.sortValue;
                })
                .map(item => item.trade);
        }

        function buildPnlSeries(closed, totalPnl) {
            const ordered = orderedClosedTrades(closed);

            let cumulative = 0;

            const points = [
                {
                    label: "Start",
                    value: 0
                }
            ];

            ordered.forEach((trade, index) => {
                cumulative += numberValue(trade.realized_pnl_usd);

                points.push({
                    label: tradeTimeLabel(trade, index),
                    value: cumulative
                });
            });

            const currentTotal = numberValue(totalPnl);

            if (
                points.length === 1 ||
                Math.abs(currentTotal - cumulative) > 0.000001
            ) {
                points.push({
                    label: "Now",
                    value: currentTotal
                });
            }

            const numericRange =
                chartRange === "all"
                    ? null
                    : Number(chartRange);

            if (
                numericRange &&
                points.length > numericRange + 1
            ) {
                const startIndex = points.length - numericRange;
                const basePoint = points[startIndex - 1];

                return [
                    {
                        label: basePoint?.label || "Range start",
                        value: basePoint?.value || 0
                    },
                    ...points.slice(startIndex)
                ];
            }

            return points;
        }

        function calculateMaxDrawdown(closed) {
            const ordered = orderedClosedTrades(closed);

            let cumulative = 0;
            let peak = 0;
            let maxDrawdown = 0;

            for (const trade of ordered) {
                cumulative += numberValue(trade.realized_pnl_usd);
                peak = Math.max(peak, cumulative);
                maxDrawdown = Math.min(
                    maxDrawdown,
                    cumulative - peak
                );
            }

            return maxDrawdown;
        }

        function renderPnlChart(closed, totalPnl) {
            const canvas = document.getElementById("pnlChart");
            const wrap = document.getElementById("pnlChartWrap");
            const empty = document.getElementById("pnlChartEmpty");

            if (!canvas || !wrap) {
                return;
            }

            const points = buildPnlSeries(closed, totalPnl);

            empty.style.display =
                closed.length === 0 && numberValue(totalPnl) === 0
                    ? "grid"
                    : "none";

            const realizedPoints = buildPnlSeries(closed, 0);
            const realizedValues = realizedPoints.map(point => point.value);
            const peak =
                realizedValues.length
                    ? Math.max(...realizedValues)
                    : 0;

            setText("chartEndPnl", signedMoney(totalPnl), pnlClass(totalPnl));
            setText("chartPeakPnl", signedMoney(peak), pnlClass(peak));

            const drawdown = calculateMaxDrawdown(closed);

            setText(
                "chartDrawdown",
                money(drawdown),
                drawdown < 0 ? "negative" : "muted"
            );

            const rect = wrap.getBoundingClientRect();
            const width = Math.max(280, rect.width);
            const height = Math.max(240, rect.height);
            const dpr = Math.min(window.devicePixelRatio || 1, 2);

            canvas.width = Math.round(width * dpr);
            canvas.height = Math.round(height * dpr);

            const ctx = canvas.getContext("2d");

            ctx.setTransform(dpr, 0, 0, dpr, 0, 0);

            const styles = getComputedStyle(document.documentElement);
            const green = styles.getPropertyValue("--green").trim();
            const red = styles.getPropertyValue("--red").trim();
            const blue = styles.getPropertyValue("--blue").trim();
            const muted = styles.getPropertyValue("--muted").trim();
            const chartGrid =
                styles.getPropertyValue("--chart-grid").trim() ||
                "rgba(125,157,204,0.10)";
            const chartZero =
                styles.getPropertyValue("--chart-zero").trim() ||
                "rgba(210,224,247,0.28)";
            const chartFillPositive =
                styles.getPropertyValue("--chart-fill-positive").trim() ||
                "rgba(74,222,155,0.22)";
            const chartFillNegative =
                styles.getPropertyValue("--chart-fill-negative").trim() ||
                "rgba(255,102,125,0.22)";
            const chartFillFade =
                styles.getPropertyValue("--chart-fill-fade").trim() ||
                "rgba(79,148,255,0.00)";
            const chartFontFamily =
                getComputedStyle(document.body).fontFamily;

            const pad = {
                left: width < 520 ? 48 : 62,
                right: 18,
                top: 20,
                bottom: 34
            };

            const plotWidth = Math.max(
                1,
                width - pad.left - pad.right
            );

            const plotHeight = Math.max(
                1,
                height - pad.top - pad.bottom
            );

            const values = points.map(point => point.value);

            let minValue = Math.min(0, ...values);
            let maxValue = Math.max(0, ...values);

            if (Math.abs(maxValue - minValue) < 0.01) {
                maxValue += 1;
                minValue -= 1;
            }

            const span = maxValue - minValue;
            const padding = Math.max(span * 0.12, 1);

            maxValue += padding;
            minValue -= padding;

            const xFor = index => {
                if (points.length <= 1) {
                    return pad.left + plotWidth / 2;
                }

                return (
                    pad.left +
                    (index / (points.length - 1)) * plotWidth
                );
            };

            const yFor = value => {
                const ratio =
                    (maxValue - value) /
                    (maxValue - minValue);

                return pad.top + ratio * plotHeight;
            };

            const drawFrame = progress => {
                ctx.clearRect(0, 0, width, height);

                ctx.lineWidth = 1;
                ctx.font = `11px ${chartFontFamily}`;
                ctx.textBaseline = "middle";

                const gridLines = 5;

                for (let i = 0; i <= gridLines; i++) {
                    const ratio = i / gridLines;
                    const y = pad.top + ratio * plotHeight;
                    const value =
                        maxValue -
                        ratio * (maxValue - minValue);

                    ctx.strokeStyle = chartGrid;
                    ctx.beginPath();
                    ctx.moveTo(pad.left, y);
                    ctx.lineTo(width - pad.right, y);
                    ctx.stroke();

                    ctx.fillStyle = muted;
                    ctx.textAlign = "right";
                    ctx.fillText(
                        money(value),
                        pad.left - 9,
                        y
                    );
                }

                if (minValue < 0 && maxValue > 0) {
                    const zeroY = yFor(0);

                    ctx.strokeStyle = chartZero;
                    ctx.setLineDash([4, 5]);
                    ctx.beginPath();
                    ctx.moveTo(pad.left, zeroY);
                    ctx.lineTo(width - pad.right, zeroY);
                    ctx.stroke();
                    ctx.setLineDash([]);
                }

                if (points.length === 0) {
                    return;
                }

                const lineColor =
                    numberValue(totalPnl) >= 0
                        ? green
                        : red;

                const gradient = ctx.createLinearGradient(
                    0,
                    pad.top,
                    0,
                    pad.top + plotHeight
                );

                gradient.addColorStop(
                    0,
                    numberValue(totalPnl) >= 0
                        ? chartFillPositive
                        : chartFillNegative
                );

                gradient.addColorStop(
                    1,
                    chartFillFade
                );

                const maxSegment =
                    Math.max(0, points.length - 1);

                const visibleSegments =
                    maxSegment * progress;

                const fullSegments =
                    Math.floor(visibleSegments);

                const partial =
                    visibleSegments - fullSegments;

                const visiblePoints = [];

                for (
                    let i = 0;
                    i <= Math.min(fullSegments, maxSegment);
                    i++
                ) {
                    visiblePoints.push({
                        x: xFor(i),
                        y: yFor(points[i].value)
                    });
                }

                if (
                    fullSegments < maxSegment &&
                    visiblePoints.length
                ) {
                    const from = visiblePoints[
                        visiblePoints.length - 1
                    ];

                    const to = {
                        x: xFor(fullSegments + 1),
                        y: yFor(points[fullSegments + 1].value)
                    };

                    visiblePoints.push({
                        x: from.x + (to.x - from.x) * partial,
                        y: from.y + (to.y - from.y) * partial
                    });
                }

                if (!visiblePoints.length) {
                    visiblePoints.push({
                        x: xFor(0),
                        y: yFor(points[0].value)
                    });
                }

                ctx.beginPath();
                ctx.moveTo(
                    visiblePoints[0].x,
                    visiblePoints[0].y
                );

                for (let i = 1; i < visiblePoints.length; i++) {
                    ctx.lineTo(
                        visiblePoints[i].x,
                        visiblePoints[i].y
                    );
                }

                const lastVisible =
                    visiblePoints[visiblePoints.length - 1];

                ctx.lineTo(
                    lastVisible.x,
                    pad.top + plotHeight
                );

                ctx.lineTo(
                    visiblePoints[0].x,
                    pad.top + plotHeight
                );

                ctx.closePath();
                ctx.fillStyle = gradient;
                ctx.fill();

                ctx.beginPath();
                ctx.moveTo(
                    visiblePoints[0].x,
                    visiblePoints[0].y
                );

                for (let i = 1; i < visiblePoints.length; i++) {
                    ctx.lineTo(
                        visiblePoints[i].x,
                        visiblePoints[i].y
                    );
                }

                ctx.strokeStyle = lineColor || blue;
                ctx.lineWidth = 2.25;
                ctx.lineJoin = "round";
                ctx.lineCap = "round";
                ctx.stroke();

                const endPoint = visiblePoints[
                    visiblePoints.length - 1
                ];

                ctx.beginPath();
                ctx.arc(
                    endPoint.x,
                    endPoint.y,
                    3.5,
                    0,
                    Math.PI * 2
                );
                ctx.fillStyle = lineColor || blue;
                ctx.fill();

                ctx.fillStyle = muted;
                ctx.textAlign = "left";
                ctx.fillText(
                    points[0]?.label || "",
                    pad.left,
                    height - 14
                );

                ctx.textAlign = "right";
                ctx.fillText(
                    points[points.length - 1]?.label || "",
                    width - pad.right,
                    height - 14
                );
            };

            if (chartAnimationFrame) {
                cancelAnimationFrame(chartAnimationFrame);
            }

            const reduceMotion = window.matchMedia(
                "(prefers-reduced-motion: reduce)"
            ).matches;

            if (reduceMotion) {
                drawFrame(1);
                return;
            }

            const start = performance.now();
            const duration = 620;

            const animate = now => {
                const raw = Math.min(
                    1,
                    (now - start) / duration
                );

                const eased =
                    1 - Math.pow(1 - raw, 3);

                drawFrame(eased);

                if (raw < 1) {
                    chartAnimationFrame =
                        requestAnimationFrame(animate);
                }
            };

            chartAnimationFrame =
                requestAnimationFrame(animate);
        }

        function emptyRow(colspan, message) {
            return `
                <tr class="empty-row">
                    <td colspan="${colspan}">
                        ${escapeHtml(message)}
                    </td>
                </tr>
            `;
        }

        function renderTokenTable(tokens, emergencyStopActive) {
            const table = document.getElementById("tokenTable");

            if (!table) {
                return;
            }

            if (!tokens.length) {
                table.innerHTML = emptyRow(
                    10,
                    "Waiting for scanner data."
                );
                return;
            }

            table.innerHTML = tokens.map(token => {
                const status = token.passed
                    ? (
                        emergencyStopActive
                            ? '<span class="badge badge-blocked">QUALIFIED  |  BLOCKED</span>'
                            : '<span class="badge badge-pass">PASS</span>'
                    )
                    : '<span class="badge badge-fail">FAIL</span>';

                return `
                    <tr>
                        <td class="token-cell">${escapeHtml(token.name || "Unknown")}</td>
                        <td class="symbol">${escapeHtml(token.symbol || "Unknown")}</td>
                        <td>${price(token.price)}</td>
                        <td>${money(token.liquidityUsd)}</td>
                        <td>${money(token.volume24hUsd)}</td>
                        <td>${numberValue(token.buys24h)}</td>
                        <td>${numberValue(token.sells24h)}</td>
                        <td>${numberValue(token.transactions24h)}</td>
                        <td class="score">${numberValue(token.score)}/80</td>
                        <td>${status}</td>
                    </tr>
                `;
            }).join("");
        }

        function renderPositionTable(positions) {
            const table = document.getElementById("positionTable");

            if (!table) {
                return;
            }

            if (!positions.length) {
                table.innerHTML = emptyRow(
                    8,
                    "No open paper positions."
                );
                return;
            }

            table.innerHTML = positions.map(position => `
                <tr>
                    <td class="token-cell">${escapeHtml(position.name || "Unknown")}</td>
                    <td class="symbol">${escapeHtml(position.symbol || "Unknown")}</td>
                    <td>${price(position.entry_price)}</td>
                    <td>${price(position.current_price)}</td>
                    <td>${money(position.current_value_usd)}</td>
                    <td class="${pnlClass(position.pnl_usd)}">
                        ${signedMoney(position.pnl_usd)}
                    </td>
                    <td class="${pnlClass(position.pnl_pct)}">
                        ${numberValue(position.pnl_pct).toFixed(2)}%
                    </td>
                    <td class="score">${numberValue(position.score_at_entry)}/80</td>
                </tr>
            `).join("");
        }

        function renderClosedTable(closed) {
            const table = document.getElementById("closedTable");

            if (!table) {
                return;
            }

            if (!closed.length) {
                table.innerHTML = emptyRow(
                    7,
                    "No closed paper trades yet."
                );
                return;
            }

            const newestFirst = [...closed].reverse();

            table.innerHTML = newestFirst.map(trade => `
                <tr>
                    <td class="token-cell">${escapeHtml(trade.name || "Unknown")}</td>
                    <td class="symbol">${escapeHtml(trade.symbol || "Unknown")}</td>
                    <td>${price(trade.entry_price)}</td>
                    <td>${price(trade.exit_price)}</td>
                    <td class="${pnlClass(trade.realized_pnl_usd)}">
                        ${signedMoney(trade.realized_pnl_usd)}
                    </td>
                    <td class="${pnlClass(trade.realized_pnl_pct)}">
                        ${numberValue(trade.realized_pnl_pct).toFixed(2)}%
                    </td>
                    <td>
                        <span class="badge">
                            ${escapeHtml(trade.exit_reason || "N/A")}
                        </span>
                    </td>
                </tr>
            `).join("");
        }

        function applyDashboardData(data, emergencyStopActive) {
            const scanner = data.scanner || {};
            const portfolio = data.portfolio || {};

            const positions = Array.isArray(portfolio.open_positions)
                ? portfolio.open_positions
                : [];

            const closed = Array.isArray(portfolio.closed_trades)
                ? portfolio.closed_trades
                : [];

            const tokens = Array.isArray(scanner.tokens)
                ? scanner.tokens
                : [];

            const openValue = positions.reduce(
                (total, position) =>
                    total + numberValue(position.current_value_usd),
                0
            );

            const startingBalance =
                numberValue(portfolio.starting_balance);

            const virtualBalance =
                numberValue(portfolio.virtual_balance);

            const portfolioValue =
                virtualBalance + openValue;

            const totalPnl =
                portfolioValue - startingBalance;

            const winningTrades = closed.filter(
                trade =>
                    numberValue(trade.realized_pnl_usd) > 0
            );

            const losingTrades = closed.filter(
                trade =>
                    numberValue(trade.realized_pnl_usd) < 0
            );

            const wins = winningTrades.length;
            const losses = losingTrades.length;

            const winRate =
                closed.length
                    ? (wins / closed.length) * 100
                    : 0;

            const winningPnl = winningTrades.reduce(
                (total, trade) =>
                    total + numberValue(trade.realized_pnl_usd),
                0
            );

            const losingPnl = losingTrades.reduce(
                (total, trade) =>
                    total + numberValue(trade.realized_pnl_usd),
                0
            );

            const averageWin =
                wins > 0
                    ? winningPnl / wins
                    : 0;

            const averageLoss =
                losses > 0
                    ? losingPnl / losses
                    : 0;

            const profitFactor =
                losingPnl !== 0
                    ? winningPnl / Math.abs(losingPnl)
                    : (
                        winningPnl > 0
                            ? Infinity
                            : 0
                    );

            const realizedPnl = closed.reduce(
                (total, trade) =>
                    total + numberValue(trade.realized_pnl_usd),
                0
            );

            const unrealizedPnl = positions.reduce(
                (total, position) =>
                    total + numberValue(position.pnl_usd),
                0
            );

            const bestTrade =
                closed.length
                    ? Math.max(
                        ...closed.map(
                            trade =>
                                numberValue(trade.realized_pnl_usd)
                        )
                    )
                    : 0;

            const worstTrade =
                closed.length
                    ? Math.min(
                        ...closed.map(
                            trade =>
                                numberValue(trade.realized_pnl_usd)
                        )
                    )
                    : 0;

            const totalReturn =
                startingBalance > 0
                    ? (totalPnl / startingBalance) * 100
                    : 0;

            setText("startingBalance", money(startingBalance));
            setText("virtualBalance", money(virtualBalance));
            setText("openValue", money(openValue));
            setText("portfolioValue", money(portfolioValue));

            setText(
                "totalPnl",
                signedMoney(totalPnl),
                pnlClass(totalPnl)
            );

            setText(
                "realizedPnl",
                signedMoney(realizedPnl),
                pnlClass(realizedPnl)
            );

            setText(
                "unrealizedPnl",
                signedMoney(unrealizedPnl),
                pnlClass(unrealizedPnl)
            );

            setText("winRate", winRate.toFixed(2) + "%");

            setText(
                "profitFactor",
                Number.isFinite(profitFactor)
                    ? profitFactor.toFixed(2)
                    : "∞"
            );

            setText(
                "totalReturn",
                (totalReturn >= 0 ? "+" : "") +
                    totalReturn.toFixed(2) +
                    "%",
                pnlClass(totalReturn)
            );

            setText("closedTrades", closed.length);
            setText("winningTrades", wins);
            setText("losingTrades", losses);

            setText(
                "averageWin",
                signedMoney(averageWin),
                pnlClass(averageWin)
            );

            setText(
                "averageLoss",
                money(averageLoss),
                pnlClass(averageLoss)
            );

            setText(
                "bestTrade",
                signedMoney(bestTrade),
                pnlClass(bestTrade)
            );

            setText(
                "worstTrade",
                money(worstTrade),
                pnlClass(worstTrade)
            );

            setText(
                "lastScan",
                scanner.last_scan_at || "N/A"
            );

            setText(
                "scanned",
                numberValue(scanner.tokens_scanned)
            );

            setText(
                "passing",
                numberValue(scanner.tokens_passing)
            );

            setText(
                "failing",
                Math.max(
                    0,
                    numberValue(scanner.tokens_scanned) -
                    numberValue(scanner.tokens_passing)
                )
            );

            setText(
                "scannerCountBadge",
                `${tokens.length} token${tokens.length === 1 ? "" : "s"}`
            );

            setText(
                "openCountBadge",
                `${positions.length} open`
            );

            setText(
                "closedCountBadge",
                `${closed.length} closed`
            );

            renderTokenTable(tokens, emergencyStopActive);
            renderPositionTable(positions);
            renderClosedTable(closed);

            latestClosedTrades = closed;
            latestTotalPnl = totalPnl;

            renderPnlChart(
                latestClosedTrades,
                latestTotalPnl
            );
        }

        function applyEmergencyStop(data) {
            const active = data.emergency_stop === true;

            setText(
                "emergencyStopStatus",
                active
                    ? "● EMERGENCY STOP ACTIVE"
                    : "● SIMULATION ACTIVE",
                active ? "negative" : "positive"
            );

            return active;
        }

        function applyDailyLimits(data) {
            setText(
                "dailyPnl",
                signedMoney(data.daily_pnl),
                pnlClass(data.daily_pnl)
            );

            setText(
                "dailyTakeProfit",
                signedMoney(data.take_profit),
                "positive"
            );

            setText(
                "dailyStopLoss",
                money(data.stop_loss),
                "negative"
            );

            if (data.active_limit === "take_profit") {
                setText(
                    "dailyLimitStatus",
                    "TP REACHED  |  ENTRIES BLOCKED",
                    "blocked"
                );
            } else if (data.active_limit === "stop_loss") {
                setText(
                    "dailyLimitStatus",
                    "SL REACHED  |  ENTRIES BLOCKED",
                    "negative"
                );
            } else {
                setText(
                    "dailyLimitStatus",
                    "TRADING",
                    "positive"
                );
            }
        }

        function applyValidationStatus(data) {
            setText(
                "validationRunId",
                data.validation_run_id ?? "Unknown"
            );

            setText(
                "validationObservations",
                data.observations ?? 0
            );

            setText(
                "validationMinimum",
                data.minimum_observations ?? 100
            );

            setText(
                "validationRemaining",
                data.remaining ?? 0
            );

            setText(
                "validationStatus",
                data.full
                    ? "FROZEN / READY"
                    : "COLLECTING",
                data.full ? "positive" : "blocked"
            );
        }

        const formatWinRate = (value) => {
            const number = Number(value ?? 0);
            const percent = (
                number >= 0 && number <= 1
                    ? number * 100
                    : number
            );
            if (!Number.isFinite(percent) || percent < 0 || percent > 100) {
                return "N/A";
            }
            return percent.toFixed(2) + "%";
        };

        function applyChampionChallenger(data) {
            const shadow = data.shadow || {};
            const champion = shadow.champion || {};
            const challenger = shadow.challenger || {};

            const validationReady =
                data.validation_ready === true;

            const shadowReady =
                data.shadow_ready === true;

            const finalReady =
                data.ready_for_final_evaluation === true;

            const challengerBeatChampion =
                shadow.challenger_beats_champion === true;

            const autoPromotion =
                data.auto_promotion_enabled === true;

            setText(
                "championTrades",
                champion.closed_trades ?? 0
            );

            setText(
                "championWinRate",
                formatWinRate(
                champion.win_rate
            )
            );

            setText(
                "championPnl",
                signedMoney(champion.total_pnl_usd),
                pnlClass(champion.total_pnl_usd)
            );

            setText(
                "championPf",
                champion.profit_factor ?? "N/A"
            );

            setText(
                "challengerTrades",
                challenger.closed_trades ?? 0
            );

            setText(
                "challengerWinRate",
                formatWinRate(
                challenger.win_rate
            )
            );

            setText(
                "challengerPnl",
                signedMoney(challenger.total_pnl_usd),
                pnlClass(challenger.total_pnl_usd)
            );

            setText(
                "challengerPf",
                challenger.profit_factor ?? "N/A"
            );

            setText(
                "ccValidationReady",
                validationReady ? "READY" : "NOT READY",
                validationReady ? "positive" : "muted"
            );

            setText(
                "ccShadowReady",
                shadowReady ? "READY" : "NOT READY",
                shadowReady ? "positive" : "muted"
            );

            setText(
                "ccFinalReady",
                finalReady ? "READY" : "NOT READY",
                finalReady ? "positive" : "muted"
            );

            setText(
                "ccChallengerResult",
                finalReady
                    ? (
                        challengerBeatChampion
                            ? "PASSED CURRENT COMPARISON RULE"
                            : "DID NOT PASS CURRENT COMPARISON RULE"
                    )
                    : "WAITING FOR DATA",
                finalReady
                    ? (
                        challengerBeatChampion
                            ? "positive"
                            : "blocked"
                    )
                    : "muted"
            );

            setText(
                "ccAutoPromotion",
                autoPromotion
                    ? "AUTO PROMOTION ENABLED"
                    : "AUTO PROMOTION DISABLED",
                autoPromotion ? "blocked" : "muted"
            );
        }

        function setConnectionState(ok) {
            const dot = document.getElementById("liveDot");
            const label = document.getElementById("liveStatus");

            if (!dot || !label) {
                return;
            }

            if (ok) {
                dot.classList.remove("loading");
                label.textContent = "LIVE DATA";
            } else {
                dot.classList.add("loading");
                label.textContent = "REFRESH ISSUE";
            }
        }



        function restartRefreshProgress() {
            const progress = document.getElementById("refreshProgress");
            if (!progress) { return; }
            progress.classList.remove("running");
            void progress.offsetWidth;
            progress.classList.add("running");
        }

        async function refreshAll() {
            if (refreshInFlight) {
                return;
            }

            refreshInFlight = true;

            try {
                const results = await Promise.allSettled([
                    fetchJson("/api/data"),
                    fetchJson("/api/emergency-stop/status"),
                    fetchJson("/api/daily-limits"),
                    fetchJson("/api/validation-status"),
                    fetchJson("/api/champion-challenger")
                ]);

                const [
                    dashboardResult,
                    stopResult,
                    dailyResult,
                    validationResult,
                    challengerResult
                ] = results;

                let emergencyStopActive = false;
                let hadFailure = false;

                if (stopResult.status === "fulfilled") {
                    emergencyStopActive =
                        applyEmergencyStop(stopResult.value);
                } else {
                    hadFailure = true;
                    console.error(
                        "Emergency stop status failed:",
                        stopResult.reason
                    );
                }

                if (dashboardResult.status === "fulfilled") {
                    applyDashboardData(
                        dashboardResult.value,
                        emergencyStopActive
                    );
                } else {
                    hadFailure = true;
                    console.error(
                        "Dashboard data failed:",
                        dashboardResult.reason
                    );
                }

                if (dailyResult.status === "fulfilled") {
                    applyDailyLimits(dailyResult.value);
                } else {
                    hadFailure = true;
                    console.error(
                        "Daily limits failed:",
                        dailyResult.reason
                    );
                }

                if (validationResult.status === "fulfilled") {
                    applyValidationStatus(
                        validationResult.value
                    );
                } else {
                    hadFailure = true;
                    console.error(
                        "Validation status failed:",
                        validationResult.reason
                    );
                }

                if (challengerResult.status === "fulfilled") {
                    applyChampionChallenger(
                        challengerResult.value
                    );
                } else {
                    hadFailure = true;
                    console.error(
                        "Champion/Challenger failed:",
                        challengerResult.reason
                    );
                }

                setConnectionState(!hadFailure);

                setText(
                    "lastUpdatedPill",
                    "Updated " +
                    new Date().toLocaleTimeString([], {
                        hour: "numeric",
                        minute: "2-digit",
                        second: "2-digit"
                    })
                );

                restartRefreshProgress();
            } finally {
                refreshInFlight = false;
            }
        }

        async function refreshDailyLimitEditor() {
            const pnlElement =
                document.getElementById(
                    "dailyLimitTodayPnl"
                );

            const statusElement =
                document.getElementById(
                    "dailyLimitRuntimeStatus"
                );

            const stopInput =
                document.getElementById(
                    "dailyStopLossInput"
                );

            const takeInput =
                document.getElementById(
                    "dailyTakeProfitInput"
                );

            try {
                const data = await fetchJson(
                    "/api/daily-limits"
                );

                const dailyPnl =
                    Number(data.daily_pnl);

                const takeProfit =
                    Number(data.take_profit);

                const stopLoss =
                    Number(data.stop_loss);

                if (
                    pnlElement
                    && Number.isFinite(dailyPnl)
                ) {
                    pnlElement.textContent =
                        signedMoney(dailyPnl);

                    pnlElement.className =
                        pnlClass(dailyPnl);
                }

                if (
                    takeInput
                    && document.activeElement
                        !== takeInput
                    && Number.isFinite(
                        takeProfit
                    )
                ) {
                    takeInput.value =
                        takeProfit.toFixed(2);
                }

                if (
                    stopInput
                    && document.activeElement
                        !== stopInput
                    && Number.isFinite(
                        stopLoss
                    )
                ) {
                    stopInput.value =
                        Math.abs(
                            stopLoss
                        ).toFixed(2);
                }

                if (statusElement) {
                    if (
                        data.active_limit
                        === "take_profit"
                    ) {
                        statusElement.textContent =
                            "DAILY TP HIT ? ENTRIES BLOCKED";

                        statusElement.className =
                            "blocked";

                    } else if (
                        data.active_limit
                        === "stop_loss"
                    ) {
                        statusElement.textContent =
                            "DAILY SL HIT ? ENTRIES BLOCKED";

                        statusElement.className =
                            "negative";

                    } else {
                        statusElement.textContent =
                            "ACTIVE";

                        statusElement.className =
                            "positive";
                    }
                }

            } catch (error) {
                console.error(
                    "Daily-limit editor refresh failed:",
                    error
                );

                if (statusElement) {
                    statusElement.textContent =
                        "STATUS UNAVAILABLE";

                    statusElement.className =
                        "blocked";
                }
            }
        }

        document
            .getElementById(
                "saveDailyLimitsButton"
            )
            .addEventListener(
                "click",
                async () => {
                    const stopInput =
                        document.getElementById(
                            "dailyStopLossInput"
                        );

                    const takeInput =
                        document.getElementById(
                            "dailyTakeProfitInput"
                        );

                    const message =
                        document.getElementById(
                            "dailyLimitEditorMessage"
                        );

                    const button =
                        document.getElementById(
                            "saveDailyLimitsButton"
                        );

                    const stopMagnitude =
                        Number(
                            stopInput?.value
                        );

                    const takeProfit =
                        Number(
                            takeInput?.value
                        );

                    if (
                        !Number.isFinite(
                            stopMagnitude
                        )
                        || stopMagnitude <= 0
                        || !Number.isFinite(
                            takeProfit
                        )
                        || takeProfit <= 0
                    ) {
                        alert(
                            "Daily SL and Daily TP must both be greater than $0."
                        );

                        return;
                    }

                    const password = prompt(
                        "Enter your control password:"
                    );

                    if (!password) {
                        return;
                    }

                    const confirmed = confirm(
                        "Save Daily SL $" +
                        stopMagnitude.toFixed(2) +
                        " and Daily TP $" +
                        takeProfit.toFixed(2) +
                        " for the normal paper bot?"
                    );

                    if (!confirmed) {
                        return;
                    }

                    button.disabled = true;

                    if (message) {
                        message.textContent =
                            "Saving...";
                    }

                    try {
                        await fetchJson(
                            "/api/daily-limits",
                            {
                                method: "POST",
                                headers: {
                                    "Content-Type":
                                        "application/json"
                                },
                                body: JSON.stringify({
                                    password,
                                    take_profit:
                                        takeProfit,
                                    stop_loss:
                                        -Math.abs(
                                            stopMagnitude
                                        )
                                })
                            }
                        );

                        await refreshDailyLimitEditor();

                        if (message) {
                            message.textContent =
                                "Saved ? simulation only ? takes effect on the next scanner cycle";
                        }

                        alert(
                            "Daily paper limits saved successfully."
                        );

                    } catch (error) {
                        console.error(
                            "Daily-limit save failed:",
                            error
                        );

                        if (message) {
                            message.textContent =
                                "Save failed";
                        }

                        alert(
                            "Daily-limit save failed. Check your password and values."
                        );

                    } finally {
                        button.disabled = false;
                    }
                }
            );

        refreshDailyLimitEditor();

        setInterval(
            refreshDailyLimitEditor,
            10000
        );

        document
            .getElementById("emergencyStopButton")
            .addEventListener("click", async () => {
                const password = prompt(
                    "Enter your control password:"
                );

                if (!password) {
                    return;
                }

                const confirmed = confirm(
                    "Activate EMERGENCY STOP and block all new simulated entries?"
                );

                if (!confirmed) {
                    return;
                }

                try {
                    await fetchJson(
                        "/api/emergency-stop/activate",
                        {
                            method: "POST",
                            headers: {
                                "Content-Type": "application/json"
                            },
                            body: JSON.stringify({
                                password
                            })
                        }
                    );

                    await refreshAll();
                } catch (error) {
                    console.error(error);
                    alert(
                        "Emergency Stop failed. Check your password."
                    );
                }
            });

        document
            .getElementById("resumeTradingButton")
            .addEventListener("click", async () => {
                const password = prompt(
                    "Enter your control password:"
                );

                if (!password) {
                    return;
                }

                const confirmed = confirm(
                    "Resume simulated trading and allow new entries again?"
                );

                if (!confirmed) {
                    return;
                }

                try {
                    await fetchJson(
                        "/api/emergency-stop/resume",
                        {
                            method: "POST",
                            headers: {
                                "Content-Type": "application/json"
                            },
                            body: JSON.stringify({
                                password
                            })
                        }
                    );

                    await refreshAll();
                } catch (error) {
                    console.error(error);
                    alert(
                        "Resume failed. Check your password."
                    );
                }
            });

        document
            .querySelectorAll(".range-btn")
            .forEach(button => {
                button.addEventListener("click", () => {
                    chartRange = button.dataset.range || "all";

                    document
                        .querySelectorAll(".range-btn")
                        .forEach(item => {
                            item.classList.toggle(
                                "active",
                                item === button
                            );
                        });

                    renderPnlChart(
                        latestClosedTrades,
                        latestTotalPnl
                    );
                });
            });

        let resizeTimer = null;

        const chartResizeObserver = new ResizeObserver(() => {
            clearTimeout(resizeTimer);

            resizeTimer = setTimeout(() => {
                renderPnlChart(
                    latestClosedTrades,
                    latestTotalPnl
                );
            }, 80);
        });

        chartResizeObserver.observe(
            document.getElementById("pnlChartWrap")
        );

        initializeDashboardTheme();

        function p21SetText(id, value) {
    const element = document.getElementById(id);
    if (element) element.textContent = value;
}

        function p21Number(value, digits = 2) {
    if (value === null || value === undefined || !Number.isFinite(Number(value))) {
        return "N/A";
    }
    return Number(value).toFixed(digits);
}

        function p21Percent(value) {
    const number = p21Number(value, 2);
    return number === "N/A" ? number : number + "%";
}

        function p21SignedPoints(value) {
    if (value === null || value === undefined || !Number.isFinite(Number(value))) {
        return "N/A";
    }
    const n = Number(value);
    return (n >= 0 ? "+" : "") + n.toFixed(2) + " pts";
}

        function p21Usd(value) {
    if (value === null || value === undefined || !Number.isFinite(Number(value))) {
        return "N/A";
    }
    const n = Number(value);
    return (n >= 0 ? "+$" : "-$") + Math.abs(n).toFixed(2);
}

        function p21FilterText(filters) {
    if (!filters || Object.keys(filters).length === 0) return "BASELINE / NO EXTRA FILTER";
    return Object.entries(filters)
        .map(([key, value]) => key.toUpperCase() + " >= " + p21Number(value, 2))
        .join(" | ");
}

        async function updateLearningEngine() {
    const setText = (id, value) => {
        const element = document.getElementById(id);

        if (element) {
            element.textContent = value;
        }
    };

    const resetLearningEngine = (
        resultText = "WAITING FOR DATA"
    ) => {
        setText(
            "learningEvaluationCount",
            "0"
        );
        setText(
            "learningResult",
            resultText
        );
        setText(
            "learningChampionVersion",
            "UNKNOWN"
        );
        setText(
            "learningRecordedAt",
            "N/A"
        );
        setText(
            "learningProposalId",
            "NONE"
        );
        setText(
            "learningEvidenceReady",
            "NO"
        );
        setText(
            "learningDevelopmentRows",
            "0"
        );
        setText(
            "learningUsableOutcomes",
            "0"
        );
        setText(
            "learningWins",
            "0"
        );
        setText(
            "learningLosses",
            "0"
        );
        setText(
            "learningBreakevens",
            "0"
        );
        setText(
            "learningBlockingReasons",
            "NONE"
        );
        setText(
            "learningScoreThreshold",
            "N/A"
        );
        setText(
            "learningStopLoss",
            "N/A"
        );
        setText(
            "learningTakeProfit",
            "N/A"
        );
        setText(
            "learningFingerprint",
            "N/A"
        );
    };

    try {
        const response = await fetch(
            "/api/learning-engine"
        );

        const data = await response.json();

        if (!response.ok) {
            resetLearningEngine(
                "HISTORY UNAVAILABLE"
            );
            return;
        }

        if (!data.available) {
            resetLearningEngine(
                "NO EVALUATION HISTORY"
            );
            return;
        }

        const evidence = data.evidence || {};
        const parameters =
            data.current_parameters || {};

        setText(
            "learningEvaluationCount",
            data.evaluation_count ?? 0
        );

        setText(
            "learningResult",
            data.result ?? "UNKNOWN"
        );

        setText(
            "learningChampionVersion",
            data.champion_version ?? "UNKNOWN"
        );

        setText(
            "learningRecordedAt",
            data.recorded_at ?? "N/A"
        );

        setText(
            "learningProposalId",
            data.proposal_id ?? "NONE"
        );

        setText(
            "learningEvidenceReady",
            evidence.ready
                ? "YES"
                : "NO"
        );

        setText(
            "learningDevelopmentRows",
            evidence.development_rows ?? 0
        );

        setText(
            "learningUsableOutcomes",
            evidence.usable_outcome_rows ?? 0
        );

        setText(
            "learningWins",
            evidence.wins ?? 0
        );

        setText(
            "learningLosses",
            evidence.losses ?? 0
        );

        setText(
            "learningBreakevens",
            evidence.breakevens ?? 0
        );

        const blockingReasons =
            Array.isArray(
                evidence.blocking_reasons
            )
                ? evidence.blocking_reasons
                : [];

        setText(
            "learningBlockingReasons",
            blockingReasons.length
                ? blockingReasons.join("; ")
                : "NONE"
        );

        setText(
            "learningScoreThreshold",
            parameters.score_threshold ?? "N/A"
        );

        setText(
            "learningStopLoss",
            parameters.stop_loss_pct == null
                ? "N/A"
                : (
                    Number(
                        parameters.stop_loss_pct
                    ).toFixed(2) + "%"
                )
        );

        setText(
            "learningTakeProfit",
            parameters.take_profit_pct == null
                ? "N/A"
                : (
                    Number(
                        parameters.take_profit_pct
                    ).toFixed(2) + "%"
                )
        );

        setText(
            "learningFingerprint",
            data.selection_dataset_fingerprint
                ?? "N/A"
        );

    } catch (error) {
        resetLearningEngine(
            "UPDATE FAILED"
        );

        console.error(
            "Learning Engine update failed:",
            error
        );
    }
}

        async function updatePhase4Experiment() {
    const setText = (
        id,
        value,
        fallback = "-"
    ) => {
        const element =
            document.getElementById(id);

        if (!element) {
            return;
        }

        if (
            value === null
            || value === undefined
            || value === ""
        ) {
            element.textContent =
                fallback;
            return;
        }

        element.textContent =
            String(value);
    };

    const joinReasons = (items) => {
        if (
            !Array.isArray(items)
            || items.length === 0
        ) {
            return "None";
        }

        return items.join(", ");
    };

    try {
        const response = await fetch(
            "/api/phase4-experiment"
        );

        const data =
            await response.json();

        if (!data.available) {
            setText(
                "phase4Status",
                "No experiment yet"
            );

            setText(
                "phase4Decision",
                "PENDING"
            );

            setText(
                "phase4EvidenceBlockers",
                "None"
            );

            setText(
                "phase4DecisionReasons",
                "None"
            );

            setText(
                "phase4RejectionReasons",
                "None"
            );

            return;
        }

        setText(
            "phase4Status",
            data.status
        );

        setText(
            "phase4Decision",
            data.decision || "PENDING"
        );

        setText(
            "phase4Champion",
            data.champion_version
        );

        setText(
            "phase4Challenger",
            data.challenger_version
        );

        setText(
            "phase4Observations",
            (
                String(
                    data.observations ?? 0
                )
                + " / "
                + String(
                    data.minimum_observations ?? 0
                )
                + " ("
                + String(
                    data.observation_progress_pct ?? 0
                )
                + "%)"
            )
        );

        setText(
            "phase4EvidenceReady",
            (
                data.evidence_ready
                ? "YES"
                : "NO"
            )
        );

        setText(
            "phase4ChampionTrades",
            data.champion_closed_trades
        );

        setText(
            "phase4ChallengerTrades",
            data.challenger_closed_trades
        );

        setText(
            "phase4PromotionStatus",
            (
                data.promotion_status
                || "NOT APPLICABLE"
            )
        );

        setText(
            "phase4HistoryTotal",
            (
                data.history
                ? data.history.total_experiments
                : 0
            )
        );

        setText(
            "phase4EvidenceBlockers",
            joinReasons(
                data.evidence_blockers
            )
        );

        setText(
            "phase4DecisionReasons",
            joinReasons(
                data.decision_reasons
            )
        );

        setText(
            "phase4RejectionReasons",
            joinReasons(
                data.rejection_reasons
            )
        );

        const safetyProtected = (
            data.automatic_promotion_allowed
                === false
            && data.experiment_can_mutate_champion
                === false
            && data.real_money_execution_allowed
                === false
        );

        setText(
            "phase4Safety",
            (
                safetyProtected
                ? (
                    "PROTECTED - automatic promotion "
                    + "disabled / Champion mutation "
                    + "disabled / real-money execution "
                    + "disabled"
                )
                : "WARNING - safety boundary changed"
            )
        );

    } catch (error) {
        console.error(
            "Phase 4 dashboard update failed:",
            error
        );

        setText(
            "phase4Status",
            "Dashboard data unavailable"
        );
    }
}

        async function updateOverviewExecutionMetrics() {
            const element =
                document.getElementById("totalFeesPaid");

            if (!element) {
                return;
            }

            try {
                const response = await fetch(
                    "/api/execution-metrics"
                );

                const data = await response.json();

                if (!response.ok) {
                    throw new Error(
                        "Execution metrics unavailable"
                    );
                }

                const totalFees =
                    Number(data.total_fees_usd);

                if (
                    !Number.isFinite(totalFees) ||
                    totalFees < 0
                ) {
                    throw new Error(
                        "Invalid total_fees_usd"
                    );
                }

                element.textContent =
                    new Intl.NumberFormat(
                        "en-US",
                        {
                            style: "currency",
                            currency: "USD",
                            minimumFractionDigits: 2,
                            maximumFractionDigits: 2
                        }
                    ).format(totalFees);

                element.title =
                    "Cumulative simulated execution fees";

            } catch (error) {
                console.error(
                    "Overview fee update failed:",
                    error
                );

                element.textContent = "N/A";
                element.title =
                    "Execution fee data unavailable";
            }
        }

        async function updatePhase5ChampionStatus() {
            await updateOverviewExecutionMetrics();
    const setText = (id, value) => {
        const element = document.getElementById(id);

        if (element) {
            element.textContent = value;
        }
    };

    try {
        const response = await fetch(
            "/api/champion-status"
        );

        const data = await response.json();

        if (!response.ok || !data.available) {
            throw new Error(
                data.status ||
                "Champion status unavailable"
            );
        }

        const champion = data.champion || {};
        const promotion = data.promotion || {};
        const rollback = data.rollback || {};
        const safety = data.safety || {};

        setText(
            "phase5ChampionVersion",
            champion.configured
                ? (
                    champion.champion_version ??
                    "UNKNOWN"
                )
                : "COMPATIBILITY DEFAULTS"
        );

        setText(
            "phase5ChampionFingerprint",
            champion.parameters_fingerprint ??
            "NONE"
        );

        const parameters =
            champion.parameters || {};

        const parameterText =
            Object.entries(parameters)
                .map(
                    ([key, value]) =>
                        key + "=" + value
                )
                .join(" / ");

        setText(
            "phase5ChampionParameters",
            parameterText ||
            "USING SAFE COMPATIBILITY DEFAULTS"
        );

        const overviewChampionVersion =
            champion.configured
                ? (
                    champion.champion_version ??
                    "UNKNOWN"
                )
                : "COMPATIBILITY DEFAULTS";

        setText(
            "activeStrategy",
            overviewChampionVersion
        );

        setText(
            "activeStrategyParameters",
            parameterText ||
            (
                champion.configured
                    ? "Canonical paper Champion"
                    : "Using safe compatibility defaults"
            )
        );

        const latestPromotion =
            promotion.latest || null;

        if (latestPromotion) {
            setText(
                "phase5PromotionHistory",
                (
                    promotion.history_count ?? 0
                ) +
                " RECORDED — " +
                (
                    latestPromotion
                        .from_champion_version ??
                    "UNKNOWN"
                ) +
                " → " +
                (
                    latestPromotion
                        .to_champion_version ??
                    "UNKNOWN"
                )
            );
        } else {
            setText(
                "phase5PromotionHistory",
                "NO PROMOTIONS RECORDED"
            );
        }

        const recovery =
            promotion.recovery || null;

        setText(
            "phase5PromotionRecovery",
            recovery
                ? (
                    recovery.status ??
                    "UNKNOWN"
                )
                : "NO RECOVERY JOURNAL"
        );

        setText(
            "phase5RollbackSnapshots",
            rollback.snapshot_available
                ? (
                    (
                        rollback.snapshot_count ??
                        0
                    ) +
                    " AVAILABLE"
                )
                : "NONE"
        );

        const latestRollback =
            rollback.latest || null;

        if (latestRollback) {
            setText(
                "phase5RollbackHistory",
                (
                    rollback.history_count ?? 0
                ) +
                " RECORDED — " +
                (
                    latestRollback
                        .from_champion_version ??
                    "UNKNOWN"
                ) +
                " → " +
                (
                    latestRollback
                        .to_champion_version ??
                    "UNKNOWN"
                )
            );
        } else {
            setText(
                "phase5RollbackHistory",
                "NO ROLLBACKS RECORDED"
            );
        }

        setText(
            "phase5PromotionSafety",
            safety
                .automatic_champion_promotion_allowed
                ? "ENABLED"
                : "DISABLED"
        );

        setText(
            "phase5RollbackSafety",
            safety.automatic_rollback_allowed
                ? "ENABLED"
                : "DISABLED"
        );

        setText(
            "phase5ManualRollbackSafety",
            safety.rollback_requires_manual_approval
                ? "MANUAL APPROVAL REQUIRED"
                : "UNSAFE"
        );

        setText(
            "phase5RealMoneySafety",
            safety.real_money_execution_allowed
                ? "ENABLED"
                : "DISABLED"
        );

    } catch (error) {
        setText(
            "activeStrategy",
            "STATUS UNAVAILABLE"
        );

        setText(
            "activeStrategyParameters",
            "Canonical Champion could not be loaded"
        );

        console.error(
            "Phase 5 Champion status update failed:",
            error
        );

        setText(
            "phase5ChampionVersion",
            "STATUS UNAVAILABLE"
        );

        setText(
            "phase5ChampionFingerprint",
            "INTEGRITY / LOAD ERROR"
        );

        setText(
            "phase5ChampionParameters",
            "NOT DISPLAYED"
        );

        setText(
            "phase5PromotionHistory",
            "STATUS UNAVAILABLE"
        );

        setText(
            "phase5PromotionRecovery",
            "STATUS UNAVAILABLE"
        );

        setText(
            "phase5RollbackSnapshots",
            "STATUS UNAVAILABLE"
        );

        setText(
            "phase5RollbackHistory",
            "STATUS UNAVAILABLE"
        );

        setText(
            "phase5PromotionSafety",
            "DISABLED"
        );

        setText(
            "phase5RollbackSafety",
            "DISABLED"
        );

        setText(
            "phase5ManualRollbackSafety",
            "MANUAL APPROVAL REQUIRED"
        );

        setText(
            "phase5RealMoneySafety",
            "DISABLED"
        );
    }
}

        async function updateExperimentDatabaseDashboard() {
    const setText = (id, value) => {
        const element = document.getElementById(id);

        if (element) {
            element.textContent =
                value === null || value === undefined
                    ? "—"
                    : String(value);
        }
    };

    const setJson = (id, value) => {
        const element = document.getElementById(id);

        if (!element) {
            return;
        }

        if (value === null || value === undefined) {
            element.textContent = "UNAVAILABLE";
            return;
        }

        element.textContent = JSON.stringify(
            value,
            null,
            2
        );
    };

    try {
        const response = await fetch(
            "/api/experiment-database"
        );

        const data = await response.json();

        if (!data.available) {
            setText(
                "experimentDatabaseStatus",
                "UNAVAILABLE"
            );

            setText(
                "experimentDatabaseRevisions",
                0
            );

            setText(
                "experimentDatabaseTests",
                0
            );

            setText(
                "experimentDatabaseRejected",
                0
            );

            setText(
                "experimentDatabaseSourceHash",
                "UNAVAILABLE"
            );

            const rows = document.getElementById(
                "experimentDatabaseRows"
            );

            if (rows) {
                rows.replaceChildren();

                const row = document.createElement(
                    "tr"
                );

                const cell = document.createElement(
                    "td"
                );

                cell.colSpan = 7;
                cell.textContent =
                    "Experiment Database unavailable — "
                    + "historical memory remains fail-closed.";

                row.appendChild(cell);
                rows.appendChild(row);
            }

            setJson(
                "experimentDatabaseRelationshipSummary",
                null
            );

            setJson(
                "experimentDatabaseLifecycleSummary",
                null
            );

            setJson(
                "experimentDatabaseNegativeSummary",
                null
            );

            return;
        }

        setText(
            "experimentDatabaseStatus",
            "READ ONLY"
        );

        setText(
            "experimentDatabaseRevisions",
            data.experiment_revision_count ?? 0
        );

        setText(
            "experimentDatabaseTests",
            data.unique_test_count ?? 0
        );

        setText(
            "experimentDatabaseRejected",
            data.rejected_revisions ?? 0
        );

        setText(
            "experimentDatabaseSourceHash",
            data.source_evidence_sha256 ?? "—"
        );

        const rows = document.getElementById(
            "experimentDatabaseRows"
        );

        if (rows) {
            rows.replaceChildren();

            const experiments =
                data.recent_experiments || [];

            if (experiments.length === 0) {
                const row = document.createElement(
                    "tr"
                );

                const cell = document.createElement(
                    "td"
                );

                cell.colSpan = 7;
                cell.textContent =
                    "No indexed experiment history.";

                row.appendChild(cell);
                rows.appendChild(row);
            } else {
                experiments.forEach(
                    (experiment) => {
                        const row =
                            document.createElement(
                                "tr"
                            );

                        const values = [
                            experiment.test_id ?? "—",
                            experiment.proposal_id ?? "—",
                            experiment.champion_version ?? "—",
                            experiment.challenger_version ?? "—",
                            experiment.lifecycle_status ?? "—",
                            experiment.decision ?? "—",
                            (
                                experiment
                                .parameter_only_configuration_fingerprint
                                ?? "—"
                            ),
                        ];

                        values.forEach(
                            (value) => {
                                const cell =
                                    document.createElement(
                                        "td"
                                    );

                                cell.textContent =
                                    String(value);

                                row.appendChild(
                                    cell
                                );
                            }
                        );

                        rows.appendChild(row);
                    }
                );
            }
        }

        setJson(
            "experimentDatabaseRelationshipSummary",
            data.relationship_summary
        );

        setJson(
            "experimentDatabaseLifecycleSummary",
            data.lifecycle_summary
        );

        setJson(
            "experimentDatabaseNegativeSummary",
            data.negative_memory_summary
        );

    } catch (error) {
        console.error(
            "Experiment Database dashboard update failed:",
            error
        );

        setText(
            "experimentDatabaseStatus",
            "UNAVAILABLE"
        );
    }
}

        async function updatePhase21Research() {
    try {
        const response = await fetch("/api/phase21-research", { cache: "no-store" });
        if (!response.ok) throw new Error("HTTP " + response.status);
        const data = await response.json();
        const hasChampion = Boolean(data.research_champion);

        p21SetText("p21ResearchStatus", hasChampion ? "RESEARCH CHAMPION FOUND" : "COLLECTING / RESEARCHING");
        p21SetText("p21PaperWinRate", p21Percent(data.paper_win_rate));
        p21SetText("p21BaselineWinRate", p21Percent(data.baseline_validation_win_rate));
        p21SetText("p21ResearchWinRate", p21Percent(data.validation_win_rate));
        p21SetText("p21Improvement", p21SignedPoints(data.win_rate_improvement_pct_points));
        p21SetText("p21Wilson", p21Percent(data.wilson_lower_95));
        p21SetText("p21ProfitFactor", p21Number(data.profit_factor, 2));
        p21SetText("p21Expectancy", p21Usd(data.expectancy));
        p21SetText("p21Drawdown", p21Usd(data.max_drawdown));
        p21SetText("p21ValidationTrades", data.research_validation_trades ?? 0);
        p21SetText("p21GeneralizationGap", p21Percent(data.generalization_gap_pct));
        p21SetText("p21Candidates", (data.candidates_evaluated ?? 0) + " / " + (data.eligible_candidates ?? 0));
        p21SetText("p21Cycles", data.cycle_count ?? 0);
        p21SetText("p21LastCycle", data.last_cycle ? new Date(data.last_cycle).toLocaleString() : "N/A");
        p21SetText("p21BestFilter", p21FilterText(data.research_filters));
        p21SetText("p21Champion", data.research_champion ?? "NONE YET");

        const completeness = data.feature_completeness || {};
        p21SetText("p21LiquidityCoverage", p21Percent(completeness.liquidity ?? 0));
        p21SetText("p21ScoreCoverage", p21Percent(completeness.score ?? 0));
        p21SetText("p21TransactionsCoverage", p21Percent(completeness.transactions ?? 0));
        p21SetText("p21RatioCoverage", p21Percent(completeness.ratio ?? 0));

        const winRate = Number(data.validation_win_rate);
        const bar = document.getElementById("p21TargetBar");
        if (bar) {
            const progress = Number.isFinite(winRate) ? Math.max(0, Math.min(100, (winRate / 50) * 100)) : 0;
            bar.style.width = progress.toFixed(1) + "%";
        }

        let targetText = "Waiting for an eligible research Champion.";
        if (hasChampion && Number.isFinite(winRate)) {
            if (data.confidence_target_reached) {
                targetText = "STRONG EVIDENCE: the 95% confidence floor is at or above 50%.";
            } else if (data.observed_target_reached) {
                targetText = "Observed win rate is above 50%, but the 95% confidence floor is still below 50%.";
            } else {
                targetText = p21Number(data.target_gap_pct_points, 2) + " percentage points remain to the 50% observed target.";
            }
        }
        p21SetText("p21TargetText", targetText);

        const tbody = document.getElementById("p21CandidateTable");
        if (tbody) {
            tbody.innerHTML = "";
            const candidates = Array.isArray(data.top_candidates) ? data.top_candidates : [];
            if (candidates.length === 0) {
                const row = document.createElement("tr");
                row.innerHTML = '<td colspan="8">No candidate evidence yet.</td>';
                tbody.appendChild(row);
            } else {
                for (const candidate of candidates) {
                    const row = document.createElement("tr");
                    const values = [
                        candidate.name ?? "UNKNOWN",
                        candidate.eligible ? "YES" : "NO",
                        candidate.validation_trades ?? 0,
                        p21Percent(candidate.validation_win_rate),
                        p21Percent(candidate.wilson_lower_95),
                        p21Usd(candidate.expectancy),
                        p21Number(candidate.profit_factor, 2),
                        p21Percent(candidate.generalization_gap_pct),
                    ];
                    for (const value of values) {
                        const cell = document.createElement("td");
                        cell.textContent = value;
                        row.appendChild(cell);
                    }
                    tbody.appendChild(row);
                }
            }
        }
    } catch (error) {
        console.error("Phase 21 research dashboard update failed:", error);
        p21SetText("p21ResearchStatus", "UNAVAILABLE");
    }
}

        // PRODUCTION_ADVANCED_REFRESH_WIRING
        updateLearningEngine();
        updatePhase4Experiment();
        updatePhase5ChampionStatus();
        updateExperimentDatabaseDashboard();
        updatePhase21Research();

setInterval(
    updateLearningEngine,
    60000
);

setInterval(
    updatePhase4Experiment,
    60000
);

setInterval(
            updatePhase5ChampionStatus,
            10000
        );

setInterval(
    updateExperimentDatabaseDashboard,
    60000
);

setInterval(
    updatePhase21Research,
    60000
);

        refreshAll();

        setInterval(() => {
            if (document.visibilityState === "visible") {
                refreshAll();
            }
        }, REFRESH_MS);

        document.addEventListener(
            "visibilitychange",
            () => {
                if (document.visibilityState === "visible") {
                    refreshAll();
                }
            }
        );

async function promotePhase23Strategy(strategyId) {
    const ok = window.confirm(
        "Promote this researched Top-5 strategy to the NORMAL PAPER BOT Champion?\\n\\n" +
        "A rollback snapshot will be created. Research will continue. Real-money execution remains disabled."
    );
    if (!ok) return;
    const password = window.prompt("Enter the dashboard control password to authorize this promotion:");
    if (!password) return;
    const response = await fetch("/phase23/evolution/promote", {
        method: "POST",
        headers: {"Content-Type": "application/json"},
        body: JSON.stringify({strategy_id: strategyId, confirmation: "PROMOTE", password})
    });
    const data = await response.json();
    if (!response.ok || !data.ok) {
        window.alert(data.error || "Promotion failed safely.");
        return;
    }
    window.alert(
        "PROMOTED: " + data.strategy_id + "\\n" +
        data.previous_champion_version + "  ->  " + data.new_champion_version + "\\n\\n" +
        "Rollback snapshot created. The normal paper bot will load it on its next scanner cycle. Evolution research is still running."
    );
    await updatePhase23Evolution();
    if (typeof updatePhase5ChampionStatus === "function") await updatePhase5ChampionStatus();
}

async function updatePhase23Evolution() {
    const response = await fetch("/phase23/evolution", {cache: "no-store"});
    if (!response.ok) throw new Error("Phase 23 status HTTP " + response.status);
    const data = await response.json();
    const set = (id, value) => { const el = document.getElementById(id); if (el) el.textContent = value; };
    set("phase23Status", data.last_error ? "DEGRADED" : "EVOLVING");
    set("phase23Generation", data.generation ?? 0);
    set("phase23Cycles", data.total_cycles ?? 0);
    set("phase23Entries", data.total_shadow_entries ?? 0);
    set("phase23Exits", data.total_shadow_exits ?? 0);
    set("phase23Population", data.population ?? 64);
    set("phase23LastEvolution", data.last_evolution_at || "Waiting for evidence...");
    const body = document.getElementById("phase23Leaderboard");
    if (!body) return;
    const rows = Array.isArray(data.top5) ? data.top5 : [];
    const minimumTrades = Math.max(
        0,
        Number(data.minimum_trades_to_promote || 0)
    );

    const requirementTrades =
        document.getElementById("phase23ReqTrades");

    if (requirementTrades) {
        requirementTrades.textContent =
            minimumTrades > 0
                ? `${minimumTrades} closed research trades`
                : "Waiting for server...";
    }
    if (!rows.length) {
        body.innerHTML = '<tr><td colspan="10" class="muted">Collecting research evidence...</td></tr>';
        return;
    }
    body.innerHTML = rows.map(row => {
        const rawPf = Number(row.profit_factor);
        const pf = row.profit_factor == null
            ? "N/A"
            : (
                !Number.isFinite(rawPf) || rawPf >= 999
                    ? "No losses yet"
                    : rawPf.toFixed(2)
            );
        const trades = Number(row.trades || 0);
        const wins = Number(row.wins || 0);
        const observedWinRate = Number(row.win_rate || 0);
        const winRateDisplay =
            observedWinRate.toFixed(2) +
            "% (" + wins + "/" + trades + ")";
        const exp = Number(row.expectancy || 0).toFixed(2);
        const dd = Number(row.max_drawdown || 0).toFixed(2);
        const params = Object.entries(row.parameters || {}).map(([k,v]) => `${k}=${v}`).join("  |  ");
        const eligible =
            row.promotion_eligible === true;

        const remainingTrades = Math.max(
            0,
            minimumTrades - trades
        );

        const disabled =
            eligible ? "" : "disabled";

        const actionLabel =
            eligible
                ? "PROMOTE TO BOT"
                : (
                    minimumTrades > 0
                        ? `LOCKED ${trades}/${minimumTrades}`
                        : "LOCKED"
                );

        const title =
            eligible
                ? "Promote this strategy to the normal paper bot"
                : (
                    remainingTrades > 0
                        ? `Locked: needs ${remainingTrades} more closed research trade${remainingTrades === 1 ? "" : "s"} (${trades}/${minimumTrades})`
                        : "Locked by the Phase 23 server eligibility check"
                );
        return `<tr>
            <td>#${row.rank}</td><td>${row.strategy_id}</td><td>${params}</td>
            <td>${trades}</td><td title="Observed wins / closed research trades">${winRateDisplay}</td>
            <td>${Number(row.wilson_lower_95 || 0).toFixed(2)}%</td><td>${pf}</td>
            <td>$${exp}</td><td>$${dd}</td>
            <td><button ${disabled} title="${title}" onclick="promotePhase23Strategy('${row.strategy_id}')">${actionLabel}</button></td>
        </tr>`;
    }).join("");
}


updatePhase23Evolution().catch(console.error);
setInterval(() => updatePhase23Evolution().catch(console.error), 15000);


let foundryLatestHQ = null;
let foundryLatestRuntime = null;
let foundryLatestChampion = null;
let foundryLatestPortfolio = null;

function foundrySetText(id, value) {
    const element = document.getElementById(id);
    if (element) element.textContent = value;
}
function foundryPct(value, total) {
    const n = Number(value || 0), d = Math.max(1, Number(total || 0));
    return Math.max(0, Math.min(100, (n / d) * 100));
}
function foundrySetBar(id, value, total) {
    const element = document.getElementById(id);
    if (element) element.style.width = foundryPct(value, total).toFixed(1) + "%";
}
function foundryMoney(value) {
    const number = Number(value);
    return Number.isFinite(number) ? "$" + number.toFixed(2) : "—";
}
function foundryClock(value) {
    if (!value) return "—";
    const date = new Date(value);
    return Number.isNaN(date.getTime()) ? String(value) : date.toLocaleTimeString([], {hour:"2-digit", minute:"2-digit", second:"2-digit"});
}
function foundryEscape(value) {
    return String(value ?? "")
        .replaceAll("&", "&amp;")
        .replaceAll("<", "&lt;")
        .replaceAll(">", "&gt;")
        .replaceAll('"', "&quot;")
        .replaceAll("'", "&#39;");
}

async function viewFoundryStrategy(strategyId) {
    const r = await fetch("/api/foundry/strategy/" + encodeURIComponent(strategyId), {cache:"no-store"});
    const d = await r.json();
    window.alert(JSON.stringify(d, null, 2));
}
async function compareFoundryStrategy(strategyId) {
    const r = await fetch("/api/foundry/strategy/" + encodeURIComponent(strategyId) + "/compare", {cache:"no-store"});
    const d = await r.json();
    window.alert(JSON.stringify(d, null, 2));
}
async function activateFoundryStrategy(strategyId) {
    if (!window.confirm("Set this QUALIFIED strategy as the Foundry Champion? This does NOT replace the paper bot's production Champion.")) return;
    const password = window.prompt("Enter the dashboard control password:");
    if (!password) return;
    const confirmation = window.prompt('Type exactly: USE THIS STRATEGY');
    if (confirmation !== "USE THIS STRATEGY") return;
    const r = await fetch("/api/foundry/activate", {method:"POST", headers:{"Content-Type":"application/json"}, body:JSON.stringify({strategy_id:strategyId,password,confirmation})});
    const d = await r.json();
    if (!r.ok || !d.ok) { window.alert(d.error || "Activation failed safely."); return; }
    window.alert("Foundry Champion updated. The paper bot's production Champion was NOT changed.");
    await updateFoundryStrategyHQ();
}
async function rollbackFoundryChampion() {
    if (!window.confirm("Roll back the previous Foundry Champion activation snapshot? The paper bot Champion is not changed by this action.")) return;
    const password = window.prompt("Enter the dashboard control password:");
    if (!password) return;
    const r = await fetch("/api/foundry/rollback", {method:"POST", headers:{"Content-Type":"application/json"}, body:JSON.stringify({password,confirmation:"ROLLBACK"})});
    const d = await r.json();
    if (!r.ok || !d.ok) { window.alert(d.error || "Rollback failed safely."); return; }
    window.alert("Foundry Champion rolled back. Production Champion unchanged.");
    await updateFoundryStrategyHQ();
}
function selectedFoundryStrategyId() {
    const select = document.getElementById("foundryPromotionSelect");
    return select ? String(select.value || "") : "";
}
function reviewSelectedFoundryStrategy() {
    const strategyId = selectedFoundryStrategyId();
    if (!strategyId) return;
    compareFoundryStrategy(strategyId);
}
function activateSelectedFoundryStrategy() {
    const strategyId = selectedFoundryStrategyId();
    if (!strategyId) return;
    activateFoundryStrategy(strategyId);
}

function renderFoundryActivity(runtime, hq) {
    const target = document.getElementById("foundryHQActivity");
    if (!target) return;
    const counts = hq.lifecycle_counts || {};
    const last = runtime.last_cycle_at || null;
    const events = [
        [last, `Research orchestration cycle #${Number(runtime.cycle_count || 0)} completed`, "CYCLE", "good"],
        [last, `Bounded research swarm checked: ${Number(runtime.candidate_population || 0)}/${Number(runtime.target_active_population || 240)} candidates`, "SWARM", ""],
        [last, `Persistent Strategy Store contains ${Number(runtime.strategy_store_count || hq.strategy_count || 0)} strategies`, "STORE", ""],
        [last, `${Number(runtime.new_candidates_seeded || 0)} new candidates seeded this cycle`, "SEED", ""],
        [last, `${Number(counts.VALIDATION || 0)} in validation · ${Number(counts.SEALED_TESTING || 0)} sealed · ${Number(counts.QUALIFIED || 0)} qualified`, "GATES", Number(counts.QUALIFIED || 0) > 0 ? "good" : "wait"],
        [last, runtime.qualification_requires_independent_evidence ? "Qualification requires independent Opportunity evidence" : "Qualification contract unavailable", "EVIDENCE", "wait"]
    ];
    target.innerHTML = events.map(([time, message, tag, cls]) => `<div class="foundry-activity-item"><span class="foundry-activity-time">${foundryEscape(foundryClock(time))}</span><span class="foundry-activity-text">${foundryEscape(message)}</span><span class="foundry-activity-tag ${cls}">${foundryEscape(tag)}</span></div>`).join("");
}

function renderFoundryCandidates(hq) {
    const rows = Array.isArray(hq.top_candidates) ? hq.top_candidates : [];\n    const qualifiedRows = (Array.isArray(hq.top_discoveries) ? hq.top_discoveries : []).filter(row => String(row.status || "").toUpperCase() === "QUALIFIED");
    const body = document.getElementById("foundryHQCandidateRows");
    const select = document.getElementById("foundryPromotionSelect");
    const review = document.getElementById("foundryReviewButton");
    const activate = document.getElementById("foundryActivateButton");
    foundrySetText("foundryHQCandidateCount", rows.length + " tracked");
    if (body) {
        body.innerHTML = rows.length ? rows.map(row => {
            const p = row.performance || {};
            const m = row.leaderboard_metrics || {};
            const trades = Number(m.executed_trades ?? p.executed_trades ?? 0);
            const winRateValue = Number(m.win_rate_pct ?? p.win_rate_pct);
            const feeValue = Number(m.fees_paid_usd ?? p.total_fees_usd);
            const pnlValue = Number(m.realized_pnl_usd ?? p.total_net_pnl_usd);
            const pfValue = m.profit_factor ?? p.profit_factor;
            const winRate = trades > 0 && Number.isFinite(winRateValue) ? winRateValue.toFixed(1) + "%" : "—";
            const fees = trades > 0 && Number.isFinite(feeValue) ? foundryMoney(feeValue) : "—";
            const pnl = trades > 0 && Number.isFinite(pnlValue) ? foundryMoney(pnlValue) : "—";
            let pf = "—";
            if (trades > 0 && pfValue !== null && pfValue !== undefined) {
                const pfNumber = Number(pfValue);
                pf = Number.isFinite(pfNumber) ? pfNumber.toFixed(2) : "∞";
            }
            return `<tr><td><strong>${foundryEscape(row.strategy_id)}</strong></td><td><span class="foundry-stage">${foundryEscape(row.status || "PROMISING")}</span></td><td>${foundryEscape(trades)}</td><td>${foundryEscape(winRate)}</td><td>${foundryEscape(fees)}</td><td>${foundryEscape(pnl)}</td><td>${foundryEscape(pf)}</td></tr>`;
        }).join("") : `<tr><td colspan="7"><div class="foundry-empty"><strong>No active strategy candidates yet.</strong><br>The live Top 5 will appear here as Foundry gathers evidence.</div></td></tr>`;
    }
    if (select) {
        select.innerHTML = qualifiedRows.length ? `<option value="">Select a QUALIFIED strategy…</option>` + qualifiedRows.map(row => `<option value="${foundryEscape(row.strategy_id)}">${foundryEscape(row.strategy_id)} · score ${Number((row.qualification || {}).score || 0).toFixed(2)}</option>`).join("") : `<option value="">No qualified strategies yet</option>`;
        select.disabled = !qualifiedRows.length;
        select.onchange = () => {
            const enabled = Boolean(select.value);
            if (review) review.disabled = !enabled;
            if (activate) activate.disabled = !enabled;
        };
    }
    if (review) review.disabled = true;
    if (activate) activate.disabled = true;
}

function renderFoundryProgress(runtime, hq) {
    const counts = hq.lifecycle_counts || {};
    const target = Number(runtime.target_active_population || 240);
    const population = Number(runtime.candidate_population || 0);
    const store = Number(runtime.strategy_store_count || hq.strategy_count || 0);
    const validation = Number(counts.VALIDATION || 0) + Number(counts.SEALED_TESTING || 0) + Number(counts.QUALIFIED || 0);
    const sealed = Number(counts.SEALED_TESTING || 0) + Number(counts.QUALIFIED || 0);
    const qualified = Number(counts.QUALIFIED || 0);
    foundrySetText("foundryHQProgressCycle", "Cycle #" + Number(runtime.cycle_count || 0));
    foundrySetText("foundryProgressResearchText", population + "/" + target);
    foundrySetText("foundryProgressStoreText", store + "/" + target);
    foundrySetText("foundryProgressValidationText", validation);
    foundrySetText("foundryProgressSealedText", sealed);
    foundrySetText("foundryProgressQualifiedText", qualified);
    foundrySetBar("foundryProgressResearch", population, target);
    foundrySetBar("foundryProgressStore", store, target);
    foundrySetBar("foundryProgressValidation", validation, target);
    foundrySetBar("foundryProgressSealed", sealed, target);
    foundrySetBar("foundryProgressQualified", qualified, target);
}

function renderFoundryChampion(championData, portfolioData) {
    const champion = championData.champion || {};
    const version = champion.configured ? (champion.champion_version || "UNKNOWN") : "COMPATIBILITY DEFAULTS";
    const parameters = champion.parameters || {};
    const portfolio = portfolioData.portfolio || {};
    foundrySetText("foundryCurrentChampion", version);
    foundrySetText("foundryProductionChampionInline", version);
    foundrySetText("foundryPaperBalance", foundryMoney(portfolio.virtual_balance));
    foundrySetText("foundryPaperClosed", Array.isArray(portfolio.closed_trades) ? portfolio.closed_trades.length : 0);
    foundrySetText("foundryPaperOpen", Array.isArray(portfolio.open_positions) ? portfolio.open_positions.length : 0);
    const parameterText = Object.entries(parameters).map(([key, value]) => `${key}=${value}`).join(" · ");
    foundrySetText("foundryChampionParams", parameterText || "Canonical paper Champion parameters unavailable.");
}

let foundryStrategyHQRefreshPromise = null;

async function updateFoundryStrategyHQOnce() {
    const [runtimeResponse, hqResponse, championResponse, portfolioResponse] = await Promise.all([
        fetch("/phase24/foundry", {cache:"no-store"}),
        fetch("/api/foundry/strategy-hq", {cache:"no-store"}),
        fetch("/api/champion-status", {cache:"no-store"}),
        fetch("/api/data", {cache:"no-store"})
    ]);
    // The Foundry runtime endpoint intentionally returns 503 while the
    // research worker is degraded/not-ready.  That response still contains
    // the live runtime snapshot and must not prevent Strategy HQ from
    // rendering the healthy data sources beside it.
    let runtime = {};
    try {
        runtime = await runtimeResponse.json();
    } catch (error) {
        console.error("Foundry runtime payload could not be decoded:", error);
        runtime = {
            ready: false,
            status: "DEGRADED",
            error: "Runtime status payload unavailable."
        };
    }
    if (!hqResponse.ok) throw new Error("Strategy HQ HTTP " + hqResponse.status);
    const hq = await hqResponse.json();
    const championData = championResponse.ok ? await championResponse.json() : {champion:{}};
    const portfolioData = portfolioResponse.ok ? await portfolioResponse.json() : {portfolio:{}};
    foundryLatestRuntime = runtime; foundryLatestHQ = hq; foundryLatestChampion = championData; foundryLatestPortfolio = portfolioData;
    const counts = hq.lifecycle_counts || {};
    foundrySetText("foundryHQStatus", runtime.status || hq.status || "UNKNOWN");
    foundrySetText("foundryHQCycle", "#" + Number(runtime.cycle_count || 0));
    foundrySetText("foundryHQStrategies", Number(runtime.strategy_store_count || hq.strategy_count || 0));
    foundrySetText("foundryHQPromising", Number(counts.PROMISING || 0));
    foundrySetText("foundryHQQualified", Number(counts.QUALIFIED || 0));\n    foundrySetText("foundryHQVariables", Number(hq.evolvable_variable_count || 60));
    foundrySetText("foundryHQLastCycle", runtime.last_cycle_at ? "Last cycle " + foundryClock(runtime.last_cycle_at) : "Waiting for cycle time…");
    const workerAlive = Boolean(runtime.worker_thread_alive);
    foundrySetText("foundryHQWorkerBadge", workerAlive ? "RUNNING" : "NOT RUNNING");
    foundrySetText("foundrySystemHealth", runtime.ready && workerAlive ? "HEALTHY" : "CHECK");
    foundrySetText("foundryProductionConnected", runtime.production_runtime_connected ? "ENABLED" : "DISABLED");
    renderFoundryActivity(runtime, hq);
    renderFoundryCandidates(hq);
    renderFoundryProgress(runtime, hq);
    renderFoundryChampion(championData, portfolioData);
}

async function updateFoundryStrategyHQ() {
    if (foundryStrategyHQRefreshPromise) {
        return foundryStrategyHQRefreshPromise;
    }

    foundryStrategyHQRefreshPromise = updateFoundryStrategyHQOnce()
        .finally(() => {
            foundryStrategyHQRefreshPromise = null;
        });

    return foundryStrategyHQRefreshPromise;
}

updateFoundryStrategyHQ().catch(error => { console.error(error); foundrySetText("foundryHQStatus", "ERROR"); foundrySetText("foundrySystemHealth", "CHECK"); });
setInterval(() => {
    if (document.visibilityState === "visible") {
        updateFoundryStrategyHQ().catch(console.error);
    }
}, 30000);

        const DASHBOARD_PAGE_INFO = {
            overview: {
                title: "Overview",
                description:
                    "Paper portfolio performance, P/L history, and the most important operating status."
            },
            trading: {
                title: "Live Trading",
                description:
                    "Scanner activity, current paper positions, closed outcomes, and scanner health."
            },
            legacy: {
                title: "Legacy Research",
                description:
                    "Earlier research systems, Phase 21/23 evolution, and preserved historical strategy evidence."
            },
            strategy: {
                title: "Strategy HQ",
                description:
                    "Live Phase 24 Foundry runtime, real research-cycle activity, qualification progress, Strategy Store, and manual Foundry Champion review."
            },
            champion: {
                title: "Champion & Validation",
                description:
                    "Champion/Challenger evidence, held-out validation, experiments, promotion safety, and rollback controls."
            },
            history: {
                title: "Learning & History",
                description:
                    "Learning Engine evidence, Experiment Database memory, historical research, and archived results."
            }
        };

        function dashboardContainsId(node, id) {
            if (!node) return false;
            if (node.id === id) return true;
            return Boolean(node.querySelector("#" + id));
        }

        function splitValidationAndScannerPanels(shell) {
            const mixed = Array.from(shell.children).find(
                node =>
                    dashboardContainsId(node, "validationRunId") &&
                    dashboardContainsId(node, "lastScan")
            );

            if (!mixed) return;

            const validationElement =
                document.getElementById("validationRunId");

            const scannerElement =
                document.getElementById("lastScan");

            const validationPanel =
                validationElement
                    ? validationElement.closest("article")
                    : null;

            const scannerPanel =
                scannerElement
                    ? scannerElement.closest("article")
                    : null;

            if (
                !validationPanel ||
                !scannerPanel ||
                validationPanel === scannerPanel ||
                validationPanel.parentElement !== mixed ||
                scannerPanel.parentElement !== mixed
            ) {
                return;
            }

            const validationWrapper =
                document.createElement("section");

            validationWrapper.className =
                "split-grid dashboard-single-panel";

            const scannerWrapper =
                document.createElement("section");

            scannerWrapper.className =
                "split-grid dashboard-single-panel";

            mixed.parentNode.insertBefore(
                validationWrapper,
                mixed
            );

            mixed.parentNode.insertBefore(
                scannerWrapper,
                mixed
            );

            validationWrapper.appendChild(
                validationPanel
            );

            scannerWrapper.appendChild(
                scannerPanel
            );

            if (!mixed.children.length) {
                mixed.remove();
            }
        }

        function isolateFoundryHQ(shell) {
            const panel = document.getElementById("foundryStrategyHQPanel");
            if (!panel || !shell || panel.parentElement === shell) return;
            let wrapper = document.getElementById("foundryLivePage");
            if (!wrapper) {
                wrapper = document.createElement("section");
                wrapper.id = "foundryLivePage";
                wrapper.className = "foundry-live-page";
                const legacy = document.getElementById("productionAdvancedSurfaces");
                shell.insertBefore(wrapper, legacy || panel.parentElement);
            }
            wrapper.appendChild(panel);
        }

        function dashboardPageForElement(node) {
            if (node.matches(".control-strip")) {
                return "trading";
            }

            if (node.id === "productionAdvancedSurfaces") {
                return "history";
            }

            if (
                node.matches(".hero") ||
                node.matches(".metrics") ||
                dashboardContainsId(node, "pnlChart")
            ) {
                return "overview";
            }

            if (
                dashboardContainsId(node, "tokenTable") ||
                dashboardContainsId(node, "positionTable") ||
                dashboardContainsId(node, "closedTable") ||
                dashboardContainsId(node, "lastScan")
            ) {
                return "trading";
            }

            if (
                dashboardContainsId(node, "foundryStrategyHQPanel")
            ) {
                return "strategy";
            }

            if (
                dashboardContainsId(node, "phase23EvolutionPanel") ||
                dashboardContainsId(node, "phase21ResearchPanel")
            ) {
                return "legacy";
            }

            if (
                dashboardContainsId(node, "validationRunId") ||
                dashboardContainsId(node, "ccAutoPromotion") ||
                dashboardContainsId(node, "phase4ExperimentPanel") ||
                dashboardContainsId(node, "phase5ChampionVersion")
            ) {
                return "champion";
            }

            if (
                dashboardContainsId(node, "experimentDatabasePanel")
            ) {
                return "history";
            }

            const text =
                (node.textContent || "").toLowerCase();

            if (
                text.includes("phase 22") ||
                text.includes("strategy research") ||
                text.includes("overnight strategy research")
            ) {
                return "legacy";
            }

            if (
                text.includes("learning engine") ||
                text.includes("experiment database") ||
                text.includes("historical memory") ||
                text.includes("historical experiment")
            ) {
                return "history";
            }

            if (
                text.includes("champion") ||
                text.includes("challenger") ||
                text.includes("validation")
            ) {
                return "champion";
            }

            if (
                text.includes("scanner") ||
                text.includes("open paper positions") ||
                text.includes("closed paper trades")
            ) {
                return "trading";
            }

            if (
                text.includes("research") ||
                text.includes("strategy")
            ) {
                return "strategy";
            }

            return "history";
        }

        function showDashboardPage(page, updateHash = true) {
            const info =
                DASHBOARD_PAGE_INFO[page] ||
                DASHBOARD_PAGE_INFO.overview;

            page =
                DASHBOARD_PAGE_INFO[page]
                    ? page
                    : "overview";

            document
                .querySelectorAll("[data-dashboard-page]")
                .forEach(node => {
                    node.classList.toggle(
                        "dashboard-page-hidden",
                        node.dataset.dashboardPage !== page
                    );
                });

            document
                .querySelectorAll("[data-page-target]")
                .forEach(button => {
                    const active =
                        button.dataset.pageTarget === page;

                    button.classList.toggle(
                        "active",
                        active
                    );

                    button.setAttribute(
                        "aria-current",
                        active ? "page" : "false"
                    );
                });

            const heading =
                document.getElementById(
                    "dashboardPageHeading"
                );

            const title =
                document.getElementById(
                    "dashboardPageTitle"
                );

            const description =
                document.getElementById(
                    "dashboardPageDescription"
                );

            if (heading) {
                heading.style.display =
                    (page === "overview" || page === "strategy")
                        ? "none"
                        : "flex";
            }

            if (title) {
                title.textContent = info.title;
            }

            if (description) {
                description.textContent =
                    info.description;
            }

            try {
                localStorage.setItem(
                    "aiSniperDashboardPage",
                    page
                );
            } catch (error) {
                // Local storage is optional.
            }

            if (
                updateHash &&
                window.location.hash !== "#" + page
            ) {
                history.replaceState(
                    null,
                    "",
                    "#" + page
                );
            }

            if (
                page === "overview" &&
                typeof renderPnlChart === "function"
            ) {
                requestAnimationFrame(() => {
                    renderPnlChart(
                        latestClosedTrades || [],
                        latestTotalPnl || 0
                    );
                });
            }

            window.scrollTo({
                top: 0,
                behavior: "auto"
            });
        }

        function initDashboardPages() {
            const shell =
                document.querySelector("main.shell");

            if (!shell) return;

            isolateFoundryHQ(shell);
            splitValidationAndScannerPanels(shell);

            Array.from(shell.children).forEach(node => {
                if (
                    node.id === "dashboardPageNav" ||
                    node.id === "dashboardPageHeading" ||
                    node.matches(".footer")
                ) {
                    return;
                }

                node.dataset.dashboardPage =
                    dashboardPageForElement(node);
            });

            document
                .querySelectorAll("[data-page-target]")
                .forEach(button => {
                    button.addEventListener(
                        "click",
                        () => {
                            showDashboardPage(
                                button.dataset.pageTarget
                            );
                        }
                    );
                });

            const hashPage =
                window.location.hash
                    .replace(/^#/, "")
                    .trim();

            let savedPage = "";

            try {
                savedPage =
                    localStorage.getItem(
                        "aiSniperDashboardPage"
                    ) || "";
            } catch (error) {
                savedPage = "";
            }

            const initialPage =
                DASHBOARD_PAGE_INFO[hashPage]
                    ? hashPage
                    : (
                        DASHBOARD_PAGE_INFO[savedPage]
                            ? savedPage
                            : "overview"
                    );

            showDashboardPage(
                initialPage,
                false
            );
        }

        window.showDashboardPage =
            showDashboardPage;

        window.addEventListener(
            "hashchange",
            () => {
                const page =
                    window.location.hash
                        .replace(/^#/, "")
                        .trim();

                if (DASHBOARD_PAGE_INFO[page]) {
                    showDashboardPage(
                        page,
                        false
                    );
                }
            }
        );

        initDashboardPages();



        function mtfEscape(value) {
            return String(value ?? "")
                .replaceAll("&", "&amp;")
                .replaceAll("<", "&lt;")
                .replaceAll(">", "&gt;")
                .replaceAll('"', "&quot;")
                .replaceAll("'", "&#039;");
        }

        function mtfNumber(
            value,
            digits = 2,
            suffix = ""
        ) {
            const number = Number(value);

            return Number.isFinite(number)
                ? number.toFixed(digits) + suffix
                : "—";
        }

        function mtfFrame(frame) {
            if (
                !frame
                || !frame.available
            ) {
                return "COLLECTING";
            }

            return (
                `${frame.direction} `
                + `${mtfNumber(frame.strength, 0)}`
            );
        }

        async function updateMultiTimeframeMomentum() {
            const response = await fetch(
                "/api/multi-timeframe-momentum",
                {
                    cache: "no-store"
                }
            );

            if (!response.ok) {
                throw new Error(
                    `Multi-timeframe momentum HTTP `
                    + `${response.status}`
                );
            }

            const data = await response.json();

            const summary = (
                data.market_summary
                || {}
            );

            const tokens = (
                Array.isArray(data.tokens)
                ? data.tokens
                : []
            );

            const setTextSafe = (
                id,
                value
            ) => {
                const node = (
                    document.getElementById(id)
                );

                if (node) {
                    node.textContent = value;
                }
            };

            setTextSafe(
                "mtfBullish",
                summary.bullish ?? 0
            );

            setTextSafe(
                "mtfBearish",
                summary.bearish ?? 0
            );

            setTextSafe(
                "mtfNeutral",
                summary.neutral ?? 0
            );

            setTextSafe(
                "mtfCollecting",
                summary.collecting ?? 0
            );

            const body = (
                document.getElementById(
                    "mtfMomentumRows"
                )
            );

            if (!body) {
                return;
            }

            if (!tokens.length) {
                body.innerHTML = (
                    '<tr><td colspan="7">'
                    + 'Collecting Phase 22 market observations...'
                    + '</td></tr>'
                );

                return;
            }

            body.innerHTML = tokens.map(
                (token) => {
                    const frames = (
                        token.timeframes
                        || {}
                    );

                    const f1 = (
                        frames["1m"]
                        || {}
                    );

                    const f5 = (
                        frames["5m"]
                        || {}
                    );

                    const f15 = (
                        frames["15m"]
                        || {}
                    );

                    const evidence = (
                        frame
                    ) => {
                        if (
                            !frame
                            || !frame.available
                        ) {
                            return "collecting";
                        }

                        return [
                            (
                                "P "
                                + mtfNumber(
                                    frame.price_change_pct,
                                    1,
                                    "%"
                                )
                            ),
                            (
                                "V "
                                + mtfNumber(
                                    frame.volume_change_pct,
                                    1,
                                    "%"
                                )
                            ),
                            (
                                "B "
                                + mtfNumber(
                                    frame.buy_pressure_pct,
                                    0,
                                    "%"
                                )
                            ),
                            (
                                "L "
                                + mtfNumber(
                                    frame.liquidity_change_pct,
                                    1,
                                    "%"
                                )
                            )
                        ].join(" · ");
                    };

                    const tokenName = (
                        token.symbol
                        || token.address
                        || "Unknown"
                    );

                    const shortAddress = (
                        token.symbol
                        ? String(
                            token.address
                            || ""
                        ).slice(
                            0,
                            8
                        )
                        : ""
                    );

                    return `
                        <tr>
                            <td>
                                <strong>${mtfEscape(tokenName)}</strong>
                                <div style="opacity:.55;font-size:.72rem;">
                                    ${mtfEscape(shortAddress)}
                                </div>
                            </td>

                            <td>
                                <strong>
                                    ${mtfEscape(token.direction || "UNKNOWN")}
                                </strong>
                            </td>

                            <td>
                                ${mtfNumber(token.strength, 1)}
                                <span style="opacity:.62;">
                                    ${mtfEscape(token.strength_label || "")}
                                </span>
                            </td>

                            <td>
                                ${mtfEscape(mtfFrame(f1))}
                            </td>

                            <td>
                                ${mtfEscape(mtfFrame(f5))}
                            </td>

                            <td>
                                ${mtfEscape(mtfFrame(f15))}
                            </td>

                            <td style="font-size:.78rem;">
                                1m ${mtfEscape(evidence(f1))}<br>
                                5m ${mtfEscape(evidence(f5))}<br>
                                15m ${mtfEscape(evidence(f15))}
                            </td>
                        </tr>
                    `;
                }
            ).join("");
        }

function lqiEscape(value) {
    return String(value ?? "")
        .replaceAll("&", "&amp;")
        .replaceAll("<", "&lt;")
        .replaceAll(">", "&gt;")
        .replaceAll('"', "&quot;")
        .replaceAll("'", "&#039;");
}

function lqiNumber(
    value,
    digits = 2,
    suffix = ""
) {
    const number = Number(value);

    return Number.isFinite(number)
        ? number.toFixed(digits) + suffix
        : "—";
}

async function updateLiquidityQuality() {
    const response = await fetch(
        "/api/liquidity-quality",
        {
            cache: "no-store"
        }
    );

    if (!response.ok) {
        throw new Error(
            "Liquidity Quality HTTP "
            + response.status
        );
    }

    const data = await response.json();

    const summary = (
        data.grade_summary
        || {}
    );

    const tokens = (
        Array.isArray(data.tokens)
        ? data.tokens
        : []
    );

    const setText = (
        id,
        value
    ) => {
        const node = (
            document.getElementById(id)
        );

        if (node) {
            node.textContent = value;
        }
    };

    setText(
        "lqiGradeA",
        summary.A ?? 0
    );

    setText(
        "lqiGradeB",
        summary.B ?? 0
    );

    setText(
        "lqiGradeC",
        summary.C ?? 0
    );

    setText(
        "lqiWeak",
        (
            Number(summary.D ?? 0)
            + Number(summary.F ?? 0)
        )
    );

    setText(
        "lqiDeteriorating",
        summary.deteriorating ?? 0
    );

    setText(
        "lqiCollecting",
        summary.COLLECTING ?? 0
    );

    const body = (
        document.getElementById(
            "liquidityQualityRows"
        )
    );

    if (!body) {
        return;
    }

    if (!tokens.length) {
        body.innerHTML = (
            '<tr><td colspan="8">'
            + 'Collecting liquidity observations...'
            + '</td></tr>'
        );

        return;
    }

    body.innerHTML = tokens.map(
        (token) => {
            const evidence = (
                Array.isArray(token.evidence)
                ? token.evidence.join(" ")
                : ""
            );

            return (
                "<tr>"
                + "<td>"
                + lqiEscape(
                    token.symbol
                    || token.address
                    || "UNKNOWN"
                )
                + "</td>"
                + "<td>"
                + lqiEscape(
                    token.grade
                    || "COLLECTING"
                )
                + "</td>"
                + "<td>"
                + lqiNumber(
                    token.quality_score,
                    1
                )
                + "</td>"
                + "<td>"
                + lqiNumber(
                    token.liquidity_stability_score,
                    1
                )
                + "</td>"
                + "<td>"
                + lqiNumber(
                    token.liquidity_trend_pct,
                    1,
                    "%"
                )
                + "</td>"
                + "<td>"
                + lqiNumber(
                    token.volume_to_liquidity,
                    2,
                    "x"
                )
                + "</td>"
                + "<td>"
                + (
                    token.sudden_deterioration
                    ? "YES"
                    : "NO"
                )
                + "</td>"
                + "<td>"
                + lqiEscape(evidence)
                + "</td>"
                + "</tr>"
            );
        }
    ).join("");
}

function eceEscape(value) {
    return String(value ?? "")
        .replaceAll("&", "&amp;")
        .replaceAll("<", "&lt;")
        .replaceAll(">", "&gt;")
        .replaceAll('"', "&quot;")
        .replaceAll("'", "&#039;");
}

function eceYesNo(value) {
    return value
        ? "YES"
        : "NO";
}

async function updateEntryConfirmation() {
    const response = await fetch(
        "/api/entry-confirmation",
        {
            cache: "no-store"
        }
    );

    if (!response.ok) {
        throw new Error(
            "Entry Confirmation HTTP "
            + response.status
        );
    }

    const data = await response.json();

    const summary = (
        data.decision_summary
        || {}
    );

    const tokens = (
        Array.isArray(data.tokens)
        ? data.tokens
        : []
    );

    const setText = (
        id,
        value
    ) => {
        const node = (
            document.getElementById(id)
        );

        if (node) {
            node.textContent = value;
        }
    };

    setText(
        "eceEnter",
        summary.ENTER ?? 0
    );

    setText(
        "eceWait",
        summary.WAIT ?? 0
    );

    setText(
        "eceReject",
        summary.REJECT ?? 0
    );

    setText(
        "eceMinimum",
        data.minimum_confirmations_to_enter ?? 3
    );

    const body = (
        document.getElementById(
            "entryConfirmationRows"
        )
    );

    if (!body) {
        return;
    }

    if (!tokens.length) {
        body.innerHTML = (
            '<tr><td colspan="10">'
            + 'Collecting confirmation evidence...'
            + '</td></tr>'
        );

        return;
    }

    body.innerHTML = tokens.map(
        (token) => {
            const confirmations = (
                token.confirmations
                || {}
            );

            const reasons = (
                Array.isArray(token.reasons)
                ? token.reasons.join(", ")
                : ""
            );

            const score = (
                token.base_score === null
                || token.base_score === undefined
                ? "—"
                : Number(
                    token.base_score
                ).toFixed(0)
            );

            return (
                "<tr>"
                + "<td>"
                + eceEscape(
                    token.symbol
                    || token.address
                    || "UNKNOWN"
                )
                + "</td>"
                + "<td><strong>"
                + eceEscape(
                    token.decision
                    || "WAIT"
                )
                + "</strong></td>"
                + "<td>"
                + eceEscape(score)
                + "</td>"
                + "<td>"
                + eceEscape(
                    token.confirmation_count
                    ?? 0
                )
                + " / 4</td>"
                + "<td>"
                + eceYesNo(
                    confirmations.breakout
                )
                + "</td>"
                + "<td>"
                + eceYesNo(
                    confirmations.pullback_hold
                )
                + "</td>"
                + "<td>"
                + eceYesNo(
                    confirmations.continued_buying_pressure
                )
                + "</td>"
                + "<td>"
                + eceYesNo(
                    confirmations.consecutive_confirmation
                )
                + "</td>"
                + "<td>"
                + eceEscape(
                    token.liquidity_grade
                    || "COLLECTING"
                )
                + "</td>"
                + "<td>"
                + eceEscape(reasons)
                + "</td>"
                + "</tr>"
            );
        }
    ).join("");
}

function mriEscape(value) {
    return String(value ?? "")
        .replaceAll("&", "&amp;")
        .replaceAll("<", "&lt;")
        .replaceAll(">", "&gt;")
        .replaceAll('"', "&quot;")
        .replaceAll("'", "&#039;");
}

function mriNumber(
    value,
    digits = 2,
    prefix = "",
    suffix = ""
) {
    const number = Number(value);

    return Number.isFinite(number)
        ? (
            prefix
            + number.toFixed(digits)
            + suffix
        )
        : "—";
}

function aerEscape(value) {
    return String(value ?? "")
        .replaceAll("&", "&amp;")
        .replaceAll("<", "&lt;")
        .replaceAll(">", "&gt;")
        .replaceAll('"', "&quot;")
        .replaceAll("'", "&#039;");
}

function aerNumber(
    value,
    digits = 2,
    prefix = "",
    suffix = ""
) {
    const number = Number(value);

    return Number.isFinite(number)
        ? prefix + number.toFixed(digits) + suffix
        : "—";
}

function spsEscape(value) {
    return String(value ?? "")
        .replaceAll("&", "&amp;")
        .replaceAll("<", "&lt;")
        .replaceAll(">", "&gt;")
        .replaceAll('"', "&quot;")
        .replaceAll("'", "&#039;");
}

function spsNumber(
    value,
    digits = 2,
    prefix = "",
    suffix = ""
) {
    const number = Number(value);

    return Number.isFinite(number)
        ? prefix + number.toFixed(digits) + suffix
        : "—";
}

async function updateSetupSpecificPositionSizing() {
    const response = await fetch(
        "/api/setup-specific-position-sizing",
        {
            cache: "no-store"
        }
    );

    if (!response.ok) {
        throw new Error(
            "Setup-Specific Position Sizing HTTP "
            + response.status
        );
    }

    const data = await response.json();

    const setText = (
        id,
        value
    ) => {
        const node = document.getElementById(id);

        if (node) {
            node.textContent = value;
        }
    };

    setText(
        "spsTrackedSetups",
        data.tracked_setups ?? 0
    );

    setText(
        "spsProposedSetups",
        data.proposed_setups ?? 0
    );

    setText(
        "spsBlockedSetups",
        (
            Number(data.blocked_setups || 0)
            + Number(data.no_size_setups || 0)
        )
    );

    setText(
        "spsAverageSize",
        data.average_proposed_size_usd == null
            ? "—"
            : spsNumber(
                data.average_proposed_size_usd,
                2,
                "$"
            )
    );

    const rows = (
        Array.isArray(data.rows)
        ? data.rows
        : []
    );

    const body = document.getElementById(
        "setupSpecificPositionSizingRows"
    );

    if (!body) {
        return;
    }

    if (!rows.length) {
        body.innerHTML = (
            '<tr><td colspan="9">'
            + 'Collecting setup evidence for '
            + 'research position sizing...'
            + '</td></tr>'
        );

        return;
    }

    body.innerHTML = rows.map(
        (item) => {
            const reasons = (
                Array.isArray(item.reasons)
                ? item.reasons.join(" ")
                : ""
            );

            return (
                "<tr>"
                + "<td><strong>"
                + spsEscape(
                    item.symbol
                    || item.address
                    || "Unknown"
                )
                + "</strong></td>"
                + "<td>"
                + spsNumber(
                    item.proposed_size_usd,
                    2,
                    "$"
                )
                + "</td>"
                + "<td>"
                + spsNumber(
                    item.setup_quality_score,
                    1,
                    "",
                    "/100"
                )
                + "</td>"
                + "<td>"
                + spsEscape(
                    item.entry_confirmation
                    || "COLLECTING"
                )
                + "</td>"
                + "<td>"
                + spsEscape(
                    item.token_risk
                    || "COLLECTING"
                )
                + "</td>"
                + "<td>"
                + spsEscape(
                    item.liquidity_grade
                    || "COLLECTING"
                )
                + "</td>"
                + "<td>"
                + spsEscape(
                    item.regime
                    || "collecting"
                )
                + "</td>"
                + "<td>"
                + spsNumber(
                    item.liquidity_cap_usd,
                    2,
                    "$"
                )
                + "</td>"
                + "<td>"
                + spsEscape(reasons)
                + "</td>"
                + "</tr>"
            );
        }
    ).join("");
}

async function updateAdaptiveExitResearch() {
    const response = await fetch(
        "/api/adaptive-exit-research",
        {
            cache: "no-store"
        }
    );

    if (!response.ok) {
        throw new Error(
            "Adaptive Exit Research HTTP "
            + response.status
        );
    }

    const data = await response.json();

    const setText = (
        id,
        value
    ) => {
        const node = document.getElementById(id);

        if (node) {
            node.textContent = value;
        }
    };

    setText(
        "aerEligibleEpisodes",
        data.eligible_episodes ?? 0
    );

    const provisional = (
        data.provisional_research_leader
        || null
    );

    const validated = (
        data.validated_research_leader
        || null
    );

    setText(
        "aerProvisionalLeader",
        provisional
            ? provisional.label
            : "COLLECTING"
    );

    setText(
        "aerValidatedLeader",
        validated
            ? validated.label
            : "NONE"
    );

    setText(
        "aerValidationStatus",
        data.leader_validation_status
        || "INSUFFICIENT_RESEARCH_SAMPLE"
    );

    const rows = (
        Array.isArray(data.comparison)
        ? data.comparison
        : []
    );

    const body = document.getElementById(
        "adaptiveExitResearchRows"
    );

    if (!body) {
        return;
    }

    if (!rows.length) {
        body.innerHTML = (
            '<tr><td colspan="9">'
            + 'Collecting repeated market observations '
            + 'for exit-method comparison...'
            + '</td></tr>'
        );

        return;
    }

    body.innerHTML = rows.map(
        (item) => (
            "<tr>"
            + "<td><strong>"
            + aerEscape(item.label)
            + "</strong></td>"
            + "<td>"
            + aerEscape(item.episodes ?? 0)
            + "</td>"
            + "<td>"
            + aerNumber(
                item.win_rate_pct,
                1,
                "",
                "%"
            )
            + "</td>"
            + "<td>"
            + aerNumber(
                item.total_after_fee_pnl_usd,
                2,
                "$"
            )
            + "</td>"
            + "<td>"
            + aerNumber(
                item.after_fee_expectancy_usd,
                2,
                "$"
            )
            + "</td>"
            + "<td>"
            + aerNumber(
                item.profit_factor,
                2
            )
            + "</td>"
            + "<td>"
            + aerNumber(
                item.max_drawdown_usd,
                2,
                "$"
            )
            + "</td>"
            + "<td>"
            + aerNumber(
                item.total_fees_usd,
                2,
                "$"
            )
            + "</td>"
            + "<td>"
            + aerNumber(
                item.pnl_stdev_usd,
                2,
                "$"
            )
            + "</td>"
            + "</tr>"
        )
    ).join("");
}

async function updateTokenRiskIntelligence() {
    const summary = document.getElementById("tokenRiskSummary");
    const signals = document.getElementById("tokenRiskSignals");
    const unavailable = document.getElementById("tokenRiskUnavailable");

    if (!summary || !signals || !unavailable) {
        return;
    }

    const esc = (value) => String(value ?? "")
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;")
        .replace(/'/g, "&#039;");

    try {
        const response = await fetch("/api/token-risk-intelligence");
        const data = await response.json();

        const counts = data.classification_counts || {};
        const passCount = Number(counts.PASS || 0);
        const warnCount = Number(counts.WARN || 0);
        const blockCount = Number(counts.BLOCK || 0);
        const tracked = Number(data.tracked_tokens || 0);

        summary.innerHTML =
            "<strong>Status:</strong> " + esc(data.status || "unknown") +
            " &nbsp; | &nbsp; <strong>Tracked:</strong> " + tracked +
            " &nbsp; | &nbsp; <strong>PASS:</strong> " + passCount +
            " &nbsp; | &nbsp; <strong>WARN:</strong> " + warnCount +
            " &nbsp; | &nbsp; <strong>BLOCK:</strong> " + blockCount;

        const tokens = Array.isArray(data.tokens)
            ? data.tokens
            : [];

        if (!tokens.length) {
            signals.textContent =
                "No live token-risk classifications yet. Evidence will appear as observations accumulate.";
        } else {
            const rows = tokens.slice(0, 12).map((item) => {
                const findings = Array.isArray(item.findings)
                    ? item.findings
                    : [];

                const reasons = findings.length
                    ? findings.map((finding) =>
                        esc(finding.code) +
                        " (" + esc(finding.severity) + ")"
                    ).join(", ")
                    : "No Phase 10 risk findings";

                return (
                    "<tr>" +
                    "<td>" + esc(item.symbol || item.address) + "</td>" +
                    "<td><strong>" + esc(item.classification) + "</strong></td>" +
                    "<td>" + esc(item.risk_score) + "</td>" +
                    "<td>" + esc(item.research_entry_gate) + "</td>" +
                    "<td>" + reasons + "</td>" +
                    "</tr>"
                );
            }).join("");

            signals.innerHTML =
                "<div style='overflow-x:auto;'>" +
                "<table style='width:100%;border-collapse:collapse;'>" +
                "<thead><tr>" +
                "<th style='text-align:left;'>Token</th>" +
                "<th style='text-align:left;'>Risk</th>" +
                "<th style='text-align:left;'>Score</th>" +
                "<th style='text-align:left;'>Research Gate</th>" +
                "<th style='text-align:left;'>Signals</th>" +
                "</tr></thead>" +
                "<tbody>" + rows + "</tbody>" +
                "</table></div>";
        }

        const missing = Array.isArray(data.unavailable_checks)
            ? data.unavailable_checks
            : [];

        unavailable.textContent = missing.length
            ? "Unavailable checks - not fabricated: " + missing.join(", ")
            : "No unavailable-check metadata reported.";
    } catch (error) {
        summary.textContent =
            "Token Risk Intelligence unavailable: " + error;
        signals.textContent = "";
        unavailable.textContent = "";
    } finally {
        window.setTimeout(
            updateTokenRiskIntelligence,
            15000
        );
    }
}

async function updateMarketRegimeIntelligence() {
    const response = await fetch(
        "/api/market-regime-intelligence",
        {
            cache: "no-store"
        }
    );

    if (!response.ok) {
        throw new Error(
            "Market Regime Intelligence HTTP "
            + response.status
        );
    }

    const data = await response.json();

    const current = (
        data.current
        || {}
    );

    const performance = (
        data.paper_performance_by_regime
        || {}
    );

    const regimes = (
        Array.isArray(
            performance.regimes
        )
        ? performance.regimes
        : []
    );

    const confirmationMix = (
        Array.isArray(
            data.confirmation_mix_by_regime
        )
        ? data.confirmation_mix_by_regime
        : []
    );

    const setText = (
        id,
        value
    ) => {
        const node = (
            document.getElementById(id)
        );

        if (node) {
            node.textContent = value;
        }
    };

    setText(
        "mriCurrentRegime",
        String(
            current.current_regime
            || "collecting"
        ).toUpperCase()
    );

    setText(
        "mriCurrentTokens",
        current.classified_tokens ?? 0
    );

    setText(
        "mriClassifiedTrades",
        performance.classified_trades ?? 0
    );

    setText(
        "mriUnclassifiedTrades",
        performance.unclassified_trades ?? 0
    );

    const performanceBody = (
        document.getElementById(
            "marketRegimePerformanceRows"
        )
    );

    if (performanceBody) {
        if (!regimes.length) {
            performanceBody.innerHTML = (
                '<tr><td colspan="9">'
                + 'Collecting regime-attributed '
                + 'performance evidence...'
                + '</td></tr>'
            );
        } else {
            performanceBody.innerHTML = regimes.map(
                (item) => (
                    "<tr>"
                    + "<td><strong>"
                    + mriEscape(
                        item.regime
                    )
                    + "</strong></td>"
                    + "<td>"
                    + mriEscape(
                        item.observations
                        ?? 0
                    )
                    + "</td>"
                    + "<td>"
                    + mriEscape(
                        item.wins
                        ?? 0
                    )
                    + "</td>"
                    + "<td>"
                    + mriEscape(
                        item.losses
                        ?? 0
                    )
                    + "</td>"
                    + "<td>"
                    + mriNumber(
                        item.win_rate_pct,
                        1,
                        "",
                        "%"
                    )
                    + "</td>"
                    + "<td>"
                    + mriNumber(
                        item.total_realized_pnl_usd,
                        2,
                        "$"
                    )
                    + "</td>"
                    + "<td>"
                    + mriNumber(
                        item.average_realized_pnl_usd,
                        2,
                        "$"
                    )
                    + "</td>"
                    + "<td>"
                    + mriNumber(
                        item.profit_factor,
                        2
                    )
                    + "</td>"
                    + "<td>"
                    + mriNumber(
                        item.average_entry_score,
                        1
                    )
                    + "</td>"
                    + "</tr>"
                )
            ).join("");
        }
    }

    const confirmationBody = (
        document.getElementById(
            "marketRegimeConfirmationRows"
        )
    );

    if (confirmationBody) {
        if (!confirmationMix.length) {
            confirmationBody.innerHTML = (
                '<tr><td colspan="4">'
                + 'Collecting regime-conditioned '
                + 'confirmation evidence...'
                + '</td></tr>'
            );
        } else {
            confirmationBody.innerHTML = (
                confirmationMix.map(
                    (item) => (
                        "<tr>"
                        + "<td><strong>"
                        + mriEscape(
                            item.regime
                        )
                        + "</strong></td>"
                        + "<td>"
                        + mriEscape(
                            item.ENTER
                            ?? 0
                        )
                        + "</td>"
                        + "<td>"
                        + mriEscape(
                            item.WAIT
                            ?? 0
                        )
                        + "</td>"
                        + "<td>"
                        + mriEscape(
                            item.REJECT
                            ?? 0
                        )
                        + "</td>"
                        + "</tr>"
                    )
                ).join("")
            );
        }
    }
}

async function updateTradeQualityLearning() {
    try {
        const response = await fetch(
            "/api/trade-quality-learning"
        );

        if (!response.ok) {
            return;
        }

        const data = await response.json();

        const setText = (id, value) => {
            const element =
                document.getElementById(id);

            if (element) {
                element.textContent =
                    value ?? "—";
            }
        };

        setText(
            "tradeQualityLearningStatus",
            String(
                data.status || "collecting"
            ).toUpperCase()
        );

        setText(
            "tradeQualityEntrySnapshots",
            data.entry_snapshots ?? 0
        );

        setText(
            "tradeQualityLinkedOutcomes",
            data.linked_outcomes ?? 0
        );

        setText(
            "tradeQualityWinningCount",
            data.winning_pattern_count ?? 0
        );

        setText(
            "tradeQualityLosingCount",
            data.losing_pattern_count ?? 0
        );

        setText(
            "tradeQualityHistoricalUnlinked",
            data.historical_unlinked_closed_trades ?? 0
        );

        setText(
            "tradeQualityMinimumSamples",
            data.minimum_pattern_samples ?? 3
        );

        const renderPatterns = (
            id,
            rows
        ) => {
            const target =
                document.getElementById(id);

            if (!target) {
                return;
            }

            if (
                !Array.isArray(rows)
                || rows.length === 0
            ) {
                target.innerHTML =
                    "<div style='opacity:.65'>"
                    + "Not enough linked evidence yet."
                    + "</div>";

                return;
            }

            const body = rows.map(
                row => {
                    const expectancy =
                        Number(
                            row.after_fee_expectancy_usd
                            || 0
                        ).toFixed(2);

                    const winRate =
                        Number(
                            row.win_rate_pct
                            || 0
                        ).toFixed(1);

                    let pf = "—";

                    if (
                        row.profit_factor !== null
                        && row.profit_factor !== undefined
                    ) {
                        const value =
                            Number(
                                row.profit_factor
                            );

                        pf =
                            Number.isFinite(value)
                            ? value.toFixed(2)
                            : "∞";
                    }

                    return `
                    <tr>
                    <td>${row.pattern_type ?? "—"}</td>
                    <td>${row.feature ?? "—"}</td>
                    <td>${row.value ?? "—"}</td>
                    <td>${row.samples ?? 0}</td>
                    <td>${winRate}%</td>
                    <td>$${expectancy}</td>
                    <td>${pf}</td>
                    </tr>`;
                }
            ).join("");

            target.innerHTML = `
            <table style="width:100%;border-collapse:collapse;font-size:12px;">
            <thead>
            <tr>
            <th align="left">Type</th>
            <th align="left">Feature</th>
            <th align="left">Pattern</th>
            <th align="right">Samples</th>
            <th align="right">Win Rate</th>
            <th align="right">Expectancy</th>
            <th align="right">PF</th>
            </tr>
            </thead>
            <tbody>${body}</tbody>
            </table>`;
        };

        renderPatterns(
            "tradeQualityWinningPatterns",
            data.winning_patterns
        );

        renderPatterns(
            "tradeQualityLosingPatterns",
            data.losing_patterns
        );

    } catch (error) {
        console.error(
            "Trade Quality Learning update failed:",
            error
        );
    }
}

async function updateWalkForwardOverfitting() {
    try {
        const response = await fetch(
            "/api/walk-forward-overfitting"
        );

        if (!response.ok) {
            return;
        }

        const data = await response.json();

        const setText = (id, value) => {
            const element =
                document.getElementById(id);

            if (element) {
                element.textContent =
                    value ?? "—";
            }
        };

        setText(
            "walkForwardStatus",
            String(
                data.status || "collecting"
            ).toUpperCase()
        );

        setText(
            "walkForwardDevelopmentRows",
            data.development?.rows ?? 0
        );

        setText(
            "walkForwardValidationRows",
            data.validation?.rows ?? 0
        );

        setText(
            "walkForwardSealedRows",
            data.sealed_forward_manifest?.rows ?? 0
        );

        setText(
            "walkForwardValidationReady",
            data.validation_ready
                ? "YES"
                : "NO"
        );

        setText(
            "walkForwardUnseenSufficient",
            data.unseen_evidence_sufficient
                ? "SUFFICIENT"
                : "INSUFFICIENT"
        );

        const boundary =
            document.getElementById(
                "walkForwardBoundary"
            );

        if (boundary) {
            boundary.innerHTML = `
            <div>
            Development selection:
            <strong>
            ${data.development_only_selection ? "ONLY" : "UNSAFE"}
            </strong>
            </div>

            <div>
            Validation may select:
            <strong>
            ${data.validation_selection_allowed ? "YES" : "NO"}
            </strong>
            </div>

            <div>
            Sealed forward may tune:
            <strong>
            ${data.sealed_forward_tuning_allowed ? "YES" : "NO"}
            </strong>
            </div>

            <div>
            Sealed performance exposed:
            <strong>
            ${data.sealed_forward_performance_exposed ? "YES" : "NO"}
            </strong>
            </div>

            <div>
            Auto promotion:
            <strong>
            ${data.automatic_production_promotion_allowed ? "YES" : "NO"}
            </strong>
            </div>`;
        }

        const blocking =
            document.getElementById(
                "walkForwardBlockingReasons"
            );

        if (blocking) {
            const reasons =
                Array.isArray(
                    data.blocking_reasons
                )
                ? data.blocking_reasons
                : [];

            blocking.innerHTML =
                reasons.length
                ? reasons.map(
                    reason =>
                        `<div>${reason}</div>`
                ).join("")
                : "<div>None</div>";
        }

    } catch (error) {
        console.error(
            "Walk-forward protection update failed:",
            error
        );
    }
}

async function updateProfitabilityFirstEvolution() {
    try {
        const response = await fetch(
            "/api/profitability-first-evolution"
        );

        if (!response.ok) {
            return;
        }

        const data = await response.json();
        const leader = data.leader || {};

        const setText = (id, value) => {
            const element =
                document.getElementById(id);

            if (element) {
                element.textContent =
                    value ?? "—";
            }
        };

        const money = value => {
            const parsed = Number(value);

            return Number.isFinite(parsed)
                ? `$${parsed.toFixed(2)}`
                : "—";
        };

        const number = value => {
            const parsed = Number(value);

            return Number.isFinite(parsed)
                ? parsed.toFixed(2)
                : "—";
        };

        const percent = value => {
            const parsed = Number(value);

            return Number.isFinite(parsed)
                ? `${parsed.toFixed(2)}%`
                : "—";
        };

        setText(
            "profitabilityEvolutionRanking",
            data.win_rate_is_secondary
                ? "PROFITABILITY FIRST"
                : "CHECK CONFIG"
        );

        setText(
            "profitabilityEvolutionSamples",
            leader.profitability_samples ?? 0
        );

        setText(
            "profitabilityEvolutionExpectancy",
            money(
                leader.after_fee_expectancy
            )
        );

        setText(
            "profitabilityEvolutionPF",
            number(
                leader.after_fee_profit_factor
            )
        );

        setText(
            "profitabilityEvolutionDrawdown",
            money(
                leader.after_fee_max_drawdown
            )
        );

        setText(
            "profitabilityEvolutionStability",
            money(
                leader.pnl_stability_stddev
            )
        );

        setText(
            "profitabilityEvolutionWinRate",
            percent(
                leader.after_fee_win_rate
            )
        );

        setText(
            "profitabilityEvolutionFees",
            money(
                leader.total_research_fees_usd
            )
        );

        const gate =
            document.getElementById(
                "profitabilityEvolutionGate"
            );

        if (gate) {
            gate.innerHTML = `
            <div>
            Minimum samples:
            <strong>
            ${data.minimum_profitability_samples ?? 0}
            </strong>
            </div>

            <div>
            Sample ready:
            <strong>
            ${data.profitability_sample_ready ? "YES" : "NO"}
            </strong>
            </div>

            <div>
            Positive after-fee edge:
            <strong>
            ${leader.profitability_gate_passed ? "PASS" : "WAIT"}
            </strong>
            </div>

            <div>
            Promotion eligible:
            <strong>
            ${leader.promotion_eligible ? "YES — MANUAL ONLY" : "NO"}
            </strong>
            </div>

            <div>
            Automatic promotion:
            <strong>DISABLED</strong>
            </div>`;
        }

        const walk =
            data.walk_forward || {};

        const wf =
            document.getElementById(
                "profitabilityEvolutionWalkForward"
            );

        if (wf) {
            wf.innerHTML = `
            <div>
            Status:
            <strong>
            ${walk.status || "COLLECTING"}
            </strong>
            </div>

            <div>
            Validation ready:
            <strong>
            ${walk.validation_ready ? "YES" : "NO"}
            </strong>
            </div>

            <div>
            Unseen evidence sufficient:
            <strong>
            ${walk.unseen_evidence_sufficient ? "YES" : "NO"}
            </strong>
            </div>

            <div>
            Sealed forward opened:
            <strong>
            ${walk.sealed_forward_opened ? "YES" : "NO"}
            </strong>
            </div>`;
        }

    } catch (error) {
        console.error(
            "Profitability-first evolution update failed:",
            error
        );
    }
}

// PHASE24_PROFITABILITY_RELEASE_REFRESH
// PHASE24_DASHBOARD_SINGLE_FLIGHT_BEGIN
// PHASE24_SEQUENTIAL_REFRESH_V2

let phase24ProfitabilityRefreshPromise = null;


async function runPhase24ProfitabilityResearchRefresh() {
    const calls = [
        () => updateMultiTimeframeMomentum(),
        () => updateLiquidityQuality(),
        () => updateEntryConfirmation(),
        () => updateMarketRegimeIntelligence(),
        () => updateTokenRiskIntelligence(),
        () => updateAdaptiveExitResearch(),
        () => updateSetupSpecificPositionSizing(),
        () => updateTradeQualityLearning(),
        () => updateWalkForwardOverfitting(),
        () => updateProfitabilityFirstEvolution(),
    ];

    const results = [];

    // Intentionally sequential.
    //
    // The previous 10-way browser fan-out could place several
    // expensive cold computations on Waitress simultaneously.
    //
    // Sequential warming guarantees one browser-driven Phase 24
    // request at a time.
    for (const call of calls) {
        try {
            const value = await call();

            results.push({
                status: "fulfilled",
                value,
            });
        } catch (error) {
            console.error(error);

            results.push({
                status: "rejected",
                reason: error,
            });
        }
    }

    return results;
}


function refreshPhase24ProfitabilityResearch() {
    if (
        document.visibilityState
        !== "visible"
    ) {
        return Promise.resolve([]);
    }

    if (
        phase24ProfitabilityRefreshPromise
    ) {
        return (
            phase24ProfitabilityRefreshPromise
        );
    }

    phase24ProfitabilityRefreshPromise = (
        runPhase24ProfitabilityResearchRefresh()
        .finally(() => {
            phase24ProfitabilityRefreshPromise = null;
        })
    );

    return phase24ProfitabilityRefreshPromise;
}

// PHASE24_DASHBOARD_SINGLE_FLIGHT_END

window.addEventListener("load", () => {
    refreshPhase24ProfitabilityResearch();
    setInterval(refreshPhase24ProfitabilityResearch, 60000);
});

</script>


<div class="card" id="multiTimeframeMomentumPanel" style="margin-bottom:18px;">
        <div style="display:flex;justify-content:space-between;gap:12px;align-items:flex-start;flex-wrap:wrap;">
            <div>
                <h2 style="margin-bottom:6px;">Multi-Timeframe Momentum</h2>
                <div style="opacity:.72;font-size:.82rem;">
                    Research-only 1m / 5m / 15m price, volume, buy/sell pressure, and liquidity evidence.
                </div>
            </div>
            <span class="badge">RESEARCH ONLY</span>
        </div>

        <div class="grid" style="margin-top:14px;">
            <div class="metric-box">
                <div class="label">Bullish</div>
                <div class="value" id="mtfBullish">0</div>
            </div>

            <div class="metric-box">
                <div class="label">Bearish</div>
                <div class="value" id="mtfBearish">0</div>
            </div>

            <div class="metric-box">
                <div class="label">Neutral</div>
                <div class="value" id="mtfNeutral">0</div>
            </div>

            <div class="metric-box">
                <div class="label">Collecting</div>
                <div class="value" id="mtfCollecting">0</div>
            </div>
        </div>

        <div style="overflow-x:auto;margin-top:14px;">
            <table style="width:100%;min-width:980px;">
                <thead>
                    <tr>
                        <th>Token</th>
                        <th>Overall</th>
                        <th>Strength</th>
                        <th>1m</th>
                        <th>5m</th>
                        <th>15m</th>
                        <th>Price / Volume / Buy Pressure / Liquidity</th>
                    </tr>
                </thead>

                <tbody id="mtfMomentumRows">
                    <tr>
                        <td colspan="7">
                            Collecting Phase 22 market observations...
                        </td>
                    </tr>
                </tbody>
            </table>
        </div>

        <div style="opacity:.68;font-size:.78rem;margin-top:10px;">
            Descriptive research only. This panel cannot place trades,
            remains separate from production strategy selection.
        </div>
    </div>

<section id="liquidityQualityPanel">
    <h2>Liquidity Quality Intelligence</h2>

    <div class="muted">
        Phase 24 profitability research:
        liquidity stability, trend, turnover quality
        and sudden deterioration evidence.
        RESEARCH ONLY — production authority disabled.
    </div>

    <div class="grid" style="margin-top:14px;">
        <div class="card">
            <div class="label">GRADE A</div>
            <div class="value" id="lqiGradeA">0</div>
        </div>

        <div class="card">
            <div class="label">GRADE B</div>
            <div class="value" id="lqiGradeB">0</div>
        </div>

        <div class="card">
            <div class="label">GRADE C</div>
            <div class="value" id="lqiGradeC">0</div>
        </div>

        <div class="card">
            <div class="label">D / F</div>
            <div class="value" id="lqiWeak">0</div>
        </div>

        <div class="card">
            <div class="label">DETERIORATING</div>
            <div class="value" id="lqiDeteriorating">0</div>
        </div>

        <div class="card">
            <div class="label">COLLECTING</div>
            <div class="value" id="lqiCollecting">0</div>
        </div>
    </div>

    <div class="table-wrapper" style="margin-top:14px;">
        <table>
            <thead>
                <tr>
                    <th>Token</th>
                    <th>Grade</th>
                    <th>Quality</th>
                    <th>Stability</th>
                    <th>Liquidity Trend</th>
                    <th>Vol / Liq</th>
                    <th>Deterioration</th>
                    <th>Evidence</th>
                </tr>
            </thead>

            <tbody id="liquidityQualityRows">
                <tr>
                    <td colspan="8">
                        Collecting liquidity observations...
                    </td>
                </tr>
            </tbody>
        </table>
    </div>
</section>

<section id="entryConfirmationPanel">
    <h2>Entry Confirmation Engine</h2>

    <div class="muted">
        Phase 24 shadow entry research.
        A passing base score alone cannot produce ENTER.
        Confirmation evidence is required.
        This panel does not control production entries.
    </div>

    <div class="grid" style="margin-top:14px;">
        <div class="card">
            <div class="label">ENTER</div>
            <div class="value" id="eceEnter">0</div>
        </div>

        <div class="card">
            <div class="label">WAIT</div>
            <div class="value" id="eceWait">0</div>
        </div>

        <div class="card">
            <div class="label">REJECT</div>
            <div class="value" id="eceReject">0</div>
        </div>

        <div class="card">
            <div class="label">MIN CONFIRMATIONS</div>
            <div class="value" id="eceMinimum">3</div>
        </div>
    </div>

    <div class="table-wrapper" style="margin-top:14px;">
        <table>
            <thead>
                <tr>
                    <th>Token</th>
                    <th>Decision</th>
                    <th>Base Score</th>
                    <th>Confirmations</th>
                    <th>Breakout</th>
                    <th>Pullback / Hold</th>
                    <th>Buy Pressure</th>
                    <th>Consecutive</th>
                    <th>Liquidity</th>
                    <th>Reasons</th>
                </tr>
            </thead>

            <tbody id="entryConfirmationRows">
                <tr>
                    <td colspan="10">
                        Collecting confirmation evidence...
                    </td>
                </tr>
            </tbody>
        </table>
    </div>
</section>

<section id="marketRegimeIntelligencePanel">
    <h2>Market Regime Intelligence</h2>

    <div class="muted">
        Phase 24 regime-conditioned research using the
        existing Phase 9 and Phase 22 regime architecture.
        Current regime and historical paper performance are
        descriptive research evidence only.
    </div>

    <div class="grid" style="margin-top:14px;">
        <div class="card">
            <div class="label">CURRENT REGIME</div>
            <div class="value" id="mriCurrentRegime">
                COLLECTING
            </div>
        </div>

        <div class="card">
            <div class="label">CURRENT TOKENS</div>
            <div class="value" id="mriCurrentTokens">
                0
            </div>
        </div>

        <div class="card">
            <div class="label">CLASSIFIED TRADES</div>
            <div class="value" id="mriClassifiedTrades">
                0
            </div>
        </div>

        <div class="card">
            <div class="label">UNCLASSIFIED TRADES</div>
            <div class="value" id="mriUnclassifiedTrades">
                0
            </div>
        </div>
    </div>

    <div style="overflow-x:auto;margin-top:14px;">
        <table style="width:100%;">
            <thead>
                <tr>
                    <th>Regime</th>
                    <th>Trades</th>
                    <th>Wins</th>
                    <th>Losses</th>
                    <th>Win Rate</th>
                    <th>After-Fee P/L</th>
                    <th>Avg P/L</th>
                    <th>Profit Factor</th>
                    <th>Avg Entry Score</th>
                </tr>
            </thead>

            <tbody id="marketRegimePerformanceRows">
                <tr>
                    <td colspan="9">
                        Collecting regime-attributed
                        performance evidence...
                    </td>
                </tr>
            </tbody>
        </table>
    </div>

    <div style="overflow-x:auto;margin-top:14px;">
        <table style="width:100%;">
            <thead>
                <tr>
                    <th>Current Regime</th>
                    <th>ENTER</th>
                    <th>WAIT</th>
                    <th>REJECT</th>
                </tr>
            </thead>

            <tbody id="marketRegimeConfirmationRows">
                <tr>
                    <td colspan="4">
                        Collecting regime-conditioned
                        confirmation evidence...
                    </td>
                </tr>
            </tbody>
        </table>
    </div>

    <div style="opacity:.68;font-size:.78rem;margin-top:10px;">
        Research-only regime evidence.
        Production strategy authority remains disabled.
    </div>
</section>

<div class="card" id="tokenRiskIntelligencePanel">
    <h3>Token Risk Intelligence</h3>
    <div style="opacity:.78;margin-bottom:10px;">
        Existing Phase 10 risk evidence before simulated-entry research.
        Research only; production authority remains disabled.
    </div>
    <div id="tokenRiskSummary">Collecting token-risk evidence...</div>
    <div id="tokenRiskSignals" style="margin-top:10px;"></div>
    <div id="tokenRiskUnavailable" style="margin-top:10px;opacity:.72;"></div>
</div>

<div class="card" id="adaptiveExitResearchPanel">
    <h3>Adaptive Exit Research</h3>

    <div style="opacity:.78;margin-bottom:10px;">
        Research-only after-fee comparison of the current
        strategy_16 fixed 20% stop / 5% target against trailing,
        break-even, momentum, time, and partial exits.
        Production exit logic is unchanged.
    </div>

    <div class="grid" style="margin-top:12px;">
        <div class="card">
            <div class="label">ELIGIBLE EPISODES</div>
            <div class="value" id="aerEligibleEpisodes">0</div>
        </div>

        <div class="card">
            <div class="label">PROVISIONAL LEADER</div>
            <div class="value" id="aerProvisionalLeader">COLLECTING</div>
        </div>

        <div class="card">
            <div class="label">VALIDATED LEADER</div>
            <div class="value" id="aerValidatedLeader">NONE</div>
        </div>

        <div class="card">
            <div class="label">VALIDATION</div>
            <div class="value" id="aerValidationStatus">
                INSUFFICIENT_RESEARCH_SAMPLE
            </div>
        </div>
    </div>

    <div style="overflow-x:auto;margin-top:14px;">
        <table style="width:100%;">
            <thead>
                <tr>
                    <th>Exit Method</th>
                    <th>Episodes</th>
                    <th>Win Rate</th>
                    <th>After-Fee P/L</th>
                    <th>Expectancy</th>
                    <th>Profit Factor</th>
                    <th>Max Drawdown</th>
                    <th>Fees</th>
                    <th>P/L Stability</th>
                </tr>
            </thead>

            <tbody id="adaptiveExitResearchRows">
                <tr>
                    <td colspan="9">
                        Collecting repeated market observations
                        for exit-method comparison...
                    </td>
                </tr>
            </tbody>
        </table>
    </div>

    <div style="opacity:.68;font-size:.78rem;margin-top:10px;">
        Fixed TP/SL • trailing stop • break-even • momentum exit •
        time exit • partial exit. Research evidence only; no
        production exit authority and no automatic Champion change.
    </div>
</div>

<div class="card" id="setupSpecificPositionSizingPanel">
    <h3>Setup-Specific Position Sizing</h3>

    <div style="opacity:.78;margin-bottom:10px;">
        Research-only simulated sizing from Entry Confirmation,
        Token Risk, Liquidity Quality, and regime evidence.
        Production position sizing and strategy_16 remain unchanged.
    </div>

    <div class="grid" style="margin-top:12px;">
        <div class="card">
            <div class="label">TRACKED SETUPS</div>
            <div class="value" id="spsTrackedSetups">0</div>
        </div>

        <div class="card">
            <div class="label">SIZE PROPOSALS</div>
            <div class="value" id="spsProposedSetups">0</div>
        </div>

        <div class="card">
            <div class="label">BLOCKED / NO SIZE</div>
            <div class="value" id="spsBlockedSetups">0</div>
        </div>

        <div class="card">
            <div class="label">AVG RESEARCH SIZE</div>
            <div class="value" id="spsAverageSize">—</div>
        </div>
    </div>

    <div style="overflow-x:auto;margin-top:14px;">
        <table style="width:100%;">
            <thead>
                <tr>
                    <th>Token</th>
                    <th>Research Size</th>
                    <th>Setup Quality</th>
                    <th>Confirmation</th>
                    <th>Token Risk</th>
                    <th>Liquidity</th>
                    <th>Regime</th>
                    <th>Liquidity Cap</th>
                    <th>Rationale</th>
                </tr>
            </thead>

            <tbody id="setupSpecificPositionSizingRows">
                <tr>
                    <td colspan="9">
                        Collecting setup evidence for
                        research position sizing...
                    </td>
                </tr>
            </tbody>
        </table>
    </div>

    <div style="opacity:.68;font-size:.78rem;margin-top:10px;">
        Base research size: $100 • research range: $25-$125 •
        WARN risk reduces size • BLOCK risk = $0 •
        deteriorating/F liquidity = $0 • execution_v1 liquidity cap •
        regime adjustment requires at least 20 attributed trades.
        Research evidence only; production sizing has no dependency on
        this panel.
    </div>
</div>

<section id="tradeQualityLearningPanel"
style="margin:18px;padding:18px;border-radius:14px;border:1px solid rgba(255,255,255,.12);background:rgba(20,24,32,.92);">

<h2 style="margin-top:0;">
Trade Quality Learning
</h2>

<div style="opacity:.72;margin-bottom:14px;">
Research-only entry feature snapshots linked to after-fee outcomes.
</div>

<div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:12px;">
<div>
<small>STATUS</small>
<div id="tradeQualityLearningStatus">COLLECTING</div>
</div>

<div>
<small>ENTRY SNAPSHOTS</small>
<div id="tradeQualityEntrySnapshots">0</div>
</div>

<div>
<small>LINKED OUTCOMES</small>
<div id="tradeQualityLinkedOutcomes">0</div>
</div>

<div>
<small>WINNING PATTERNS</small>
<div id="tradeQualityWinningCount">0</div>
</div>

<div>
<small>LOSING PATTERNS</small>
<div id="tradeQualityLosingCount">0</div>
</div>

<div>
<small>HISTORICAL UNLINKED</small>
<div id="tradeQualityHistoricalUnlinked">0</div>
</div>
</div>

<div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(340px,1fr));gap:16px;margin-top:18px;">
<div>
<h3>Winning Patterns</h3>
<div id="tradeQualityWinningPatterns">
Collecting evidence...
</div>
</div>

<div>
<h3>Losing Patterns</h3>
<div id="tradeQualityLosingPatterns">
Collecting evidence...
</div>
</div>
</div>

<div style="opacity:.65;font-size:12px;margin-top:14px;">
Minimum samples:
<span id="tradeQualityMinimumSamples">3</span>.
Historical trades without exact Phase 24 entry snapshots remain unlinked.
</div>

</section>

<section id="walkForwardOverfittingPanel"
style="margin:18px;padding:18px;border-radius:14px;border:1px solid rgba(255,255,255,.12);background:rgba(20,24,32,.92);">

<h2 style="margin-top:0;">
Walk-Forward + Overfitting Protection
</h2>

<div style="opacity:.72;margin-bottom:14px;">
Development-only selection, separate validation, and sealed unseen forward evidence.
</div>

<div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:12px;">

<div>
<small>STATUS</small>
<div id="walkForwardStatus">COLLECTING</div>
</div>

<div>
<small>DEVELOPMENT</small>
<div id="walkForwardDevelopmentRows">0</div>
</div>

<div>
<small>VALIDATION</small>
<div id="walkForwardValidationRows">0</div>
</div>

<div>
<small>SEALED FORWARD</small>
<div id="walkForwardSealedRows">0</div>
</div>

<div>
<small>VALIDATION READY</small>
<div id="walkForwardValidationReady">NO</div>
</div>

<div>
<small>UNSEEN EVIDENCE</small>
<div id="walkForwardUnseenSufficient">INSUFFICIENT</div>
</div>

</div>

<div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(280px,1fr));gap:16px;margin-top:18px;">

<div>
<h3>Research Boundary</h3>
<div id="walkForwardBoundary">
Development only may select candidates.
</div>
</div>

<div>
<h3>Blocking Reasons</h3>
<div id="walkForwardBlockingReasons">
Collecting evidence...
</div>
</div>

</div>

<div style="opacity:.65;font-size:12px;margin-top:14px;">
The sealed-forward partition exposes only count, chronology, and fingerprint.
Its outcome performance remains hidden from candidate selection and tuning.
Production Champion promotion remains manual.
</div>

</section>

<section id="profitabilityFirstEvolutionPanel"
style="margin:18px;padding:18px;border-radius:14px;border:1px solid rgba(255,255,255,.12);background:rgba(20,24,32,.92);">

<h2 style="margin-top:0;">
Profitability-First Evolution Engine
</h2>

<div style="opacity:.72;margin-bottom:14px;">
Research ranking now prioritizes validated after-fee profitability.
Win rate remains visible but is secondary.
Production Champion promotion remains manual.
</div>

<div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:12px;">

<div>
<small>RANKING</small>
<div id="profitabilityEvolutionRanking">PROFITABILITY FIRST</div>
</div>

<div>
<small>AFTER-FEE SAMPLES</small>
<div id="profitabilityEvolutionSamples">0</div>
</div>

<div>
<small>EXPECTANCY</small>
<div id="profitabilityEvolutionExpectancy">—</div>
</div>

<div>
<small>PROFIT FACTOR</small>
<div id="profitabilityEvolutionPF">—</div>
</div>

<div>
<small>MAX DRAWDOWN</small>
<div id="profitabilityEvolutionDrawdown">—</div>
</div>

<div>
<small>P/L STABILITY</small>
<div id="profitabilityEvolutionStability">—</div>
</div>

<div>
<small>WIN RATE</small>
<div id="profitabilityEvolutionWinRate">—</div>
</div>

<div>
<small>RESEARCH FEES</small>
<div id="profitabilityEvolutionFees">—</div>
</div>

</div>

<div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(280px,1fr));gap:16px;margin-top:18px;">

<div>
<h3>Profitability Gate</h3>
<div id="profitabilityEvolutionGate">
Collecting new after-fee research evidence...
</div>
</div>

<div>
<h3>Walk-Forward Protection</h3>
<div id="profitabilityEvolutionWalkForward">
Loading validation status...
</div>
</div>

</div>

<div style="opacity:.65;font-size:12px;margin-top:14px;">
Historical Phase 23 gross research evidence is preserved for compatibility,
but it is not silently treated as after-fee evidence.
Automatic production promotion remains disabled.
</div>

</section>

</body>
</html>
"""





@app.route("/api/historical-data")
def historical_data_status():
    return jsonify(build_historical_data_status())


if __name__ == "__main__":
    app.run(
        host="0.0.0.0",
        port=5000,
        debug=False,
    )
