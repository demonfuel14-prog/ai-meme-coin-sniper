from flask import Flask, jsonify, render_template_string, request
from pathlib import Path
from python.storage_paths import data_path
import json
import os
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
)

from python.experiment_database_dashboard import (
    build_experiment_database_dashboard_status,
)


from python.historical_data_status import build_historical_data_status

from python.phase21_overnight_research import status as phase21_research_status

app = Flask(__name__)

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

@app.route("/api/daily-limits")
def daily_limits_status():
    portfolio = load_json(PAPER_HISTORY)
    closed_trades = portfolio.get("closed_trades", [])

    limits = get_daily_limits()
    daily_pnl = calculate_daily_realized_pnl(closed_trades)
    active_limit = check_daily_limit(closed_trades)

    return jsonify({
        "daily_pnl": daily_pnl,
        "take_profit": limits["take_profit"],
        "stop_loss": limits["stop_loss"],
        "active_limit": active_limit,
    })


@app.route("/api/phase21-research")
def phase21_research_dashboard_data():
    return jsonify(phase21_research_status())


@app.route("/")
def dashboard():
    return render_template_string(DASHBOARD_HTML)

@app.route("/api/emergency-stop/status")
def emergency_stop_status():
    return jsonify({
        "emergency_stop": is_emergency_stop_active()
    })

@app.route("/api/emergency-stop/activate", methods=["POST"])
def emergency_stop_activate():
    data = request.get_json(silent=True) or {}

    if not CONTROL_PASSWORD or data.get("password") != CONTROL_PASSWORD:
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

    if not CONTROL_PASSWORD or data.get("password") != CONTROL_PASSWORD:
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
<html>
<head>
    <title>AI Meme Coin Sniper</title>
    <meta name="viewport" content="width=device-width, initial-scale=1">

    <style>
        * {
            box-sizing: border-box;
        }

        body {
            margin: 0;
            font-family: Arial, sans-serif;
            background: #090d14;
            color: #e8edf5;
        }

        header {
            padding: 25px;
            background: #111722;
            border-bottom: 1px solid #263142;
        }

        header h1 {
            margin: 0;
            font-size: 28px;
        }

        header p {
            color: #8d9bad;
            margin-bottom: 0;
        }

        .container {
            max-width: 1400px;
            margin: auto;
            padding: 20px;
        }

        .notice {
            background: #111722;
            border: 1px solid #263142;
            padding: 12px 16px;
            border-radius: 10px;
            margin-bottom: 20px;
        }

        .cards {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
            gap: 15px;
            margin-bottom: 25px;
        }

        .card {
            background: #111722;
            border: 1px solid #263142;
            border-radius: 12px;
            padding: 18px;
        }

        .label {
            color: #8d9bad;
            font-size: 13px;
            margin-bottom: 8px;
        }

        .value {
            font-size: 24px;
            font-weight: bold;
        }

        section {
            background: #111722;
            border: 1px solid #263142;
            border-radius: 12px;
            margin-bottom: 20px;
            overflow: hidden;
        }

        section h2 {
            margin: 0;
            padding: 18px;
            border-bottom: 1px solid #263142;
            font-size: 18px;
        }

        .table-wrapper {
            overflow-x: auto;
        }

        table {
            width: 100%;
            border-collapse: collapse;
            min-width: 900px;
        }

        th, td {
            padding: 12px;
            border-bottom: 1px solid #202938;
            text-align: left;
            white-space: nowrap;
        }

        th {
            color: #8d9bad;
            font-size: 12px;
            text-transform: uppercase;
        }

        .pass {
            color: #48d597;
            font-weight: bold;
        }

        .blocked {
            color: #fbbf24;
            font-weight: bold;
        }

        .fail {
            color: #ff6b6b;
            font-weight: bold;
        }

        .positive {
            color: #48d597;
        }

        .negative {
            color: #ff6b6b;
        }

        .muted {
            color: #8d9bad;
        }

        .score {
            font-weight: bold;
        }

        footer {
            text-align: center;
            color: #657387;
            padding: 20px;
        }

        @media (max-width: 600px) {
            header h1 {
                font-size: 22px;
            }

            .container {
                padding: 10px;
            }
        }
    </style>
</head>

<body>

<header>
    <h1>🚀 AI MEME COIN SNIPER</h1>
    <p>Live Solana Scanner • Paper Trading • Simulation Only</p>
</header>

<div class="container">

    <div class="notice">
        🔄 Dashboard refreshes every 60 seconds.
        Scanner data is read from your simulation files.
    </div>

    <div class="notice">
        🛡️ Trading Control:
        <strong id="emergencyStopStatus">Checking...</strong>

        <br><br>

        <button id="emergencyStopButton">
            🔴 EMERGENCY STOP
        </button>

        <button id="resumeTradingButton">
            🟢 RESUME TRADING
        </button>
    </div>

    <div class="notice">
        📊 <strong>Daily Simulation Limits</strong>
        <br><br>

        Today's Realized P/L:
        <strong id="dailyPnl">$0.00</strong>

        <br>
        Take Profit:
        <strong id="dailyTakeProfit">+$0.00</strong>

        <br>
        Stop Loss:
        <strong id="dailyStopLoss">$0.00</strong>

        <br><br>
        Status:
        <strong id="dailyLimitStatus">Checking...</strong>
    </div>

    <div class="cards">

        <div class="card">
            <div class="label">STARTING BALANCE</div>
            <div class="value" id="startingBalance">$0.00</div>
        </div>

        <div class="card">
            <div class="label">VIRTUAL CASH</div>
            <div class="value" id="virtualBalance">$0.00</div>
        </div>

        <div class="card">
            <div class="label">OPEN POSITION VALUE</div>
            <div class="value" id="openValue">$0.00</div>
        </div>

        <div class="card">
            <div class="label">PORTFOLIO VALUE</div>
            <div class="value" id="portfolioValue">$0.00</div>
        </div>

        <div class="card">
            <div class="label">TOTAL P/L</div>
            <div class="value" id="totalPnl">$0.00</div>
        </div>

        <div class="card">
            <div class="label">WIN RATE</div>
            <div class="value" id="winRate">0.00%</div>
        </div>

        <div class="card">
    <div class="label">REALIZED P/L</div>
    <div class="value" id="realizedPnl">$0.00</div>
</div>

<div class="card">
    <div class="label">UNREALIZED P/L</div>
    <div class="value" id="unrealizedPnl">$0.00</div>
</div>

<div class="card">
    <div class="label">WINNING TRADES</div>
    <div class="value" id="winningTrades">0</div>
</div>

<div class="card">
    <div class="label">AVERAGE WIN</div>
    <div class="value" id="averageWin">$0.00</div>
</div>

<div class="card">
    <div class="label">LOSING TRADES</div>
    <div class="value" id="losingTrades">0</div>
</div>

<div class="card">
    <div class="label">AVERAGE LOSS</div>
    <div class="value" id="averageLoss">$0.00</div>
</div>

<div class="card">
    <div class="label">PROFIT FACTOR</div>
    <div class="value" id="profitFactor">0.00</div>
</div>

<div class="card">
    <div class="label">BEST TRADE</div>
    <div class="value" id="bestTrade">$0.00</div>
</div>

<div class="card">
    <div class="label">WORST TRADE</div>
    <div class="value" id="worstTrade">$0.00</div>
</div>

<div class="card">
    <div class="label">TOTAL RETURN</div>
    <div class="value" id="totalReturn">0.00%</div>
</div>

<div class="card">
    <div class="label">CLOSED TRADES</div>
    <div class="value" id="closedTrades">0</div>
</div>

    </div>

<section>
    <h2>🧪 Held-Out Validation</h2>

    <div class="grid">
        <div class="card">
            <div class="label">ACTIVE VALIDATION RUN</div>
            <div class="value" id="validationRunId">validation_1</div>
        </div>

        <div class="card">
            <div class="label">VALIDATION PROGRESS</div>
            <div class="value">
                <span id="validationObservations">0</span>
                /
                <span id="validationMinimum">100</span>
            </div>
        </div>

        <div class="card">
            <div class="label">OBSERVATIONS REMAINING</div>
            <div class="value" id="validationRemaining">100</div>
        </div>

        <div class="card">
            <div class="label">VALIDATION STATUS</div>
            <div class="value" id="validationStatus">COLLECTING</div>
        </div>
    </div>

    <div class="muted">
        Fresh held-out observations are isolated by validation run ID.
    </div>
</section>

<section>
    <h2>⚙️ Execution Quality — Realistic Simulation</h2>

    <div class="grid">
        <div class="card">
            <div class="label">SUCCESS RATE</div>
            <div class="value" id="executionSuccessRate">
                0.00%
            </div>
        </div>

        <div class="card">
            <div class="label">FILL RATE</div>
            <div class="value" id="executionFillRate">
                0.00%
            </div>
        </div>

        <div class="card">
            <div class="label">AVG SLIPPAGE</div>
            <div class="value" id="executionSlippage">
                0.00%
            </div>
        </div>

        <div class="card">
            <div class="label">AVG LATENCY</div>
            <div class="value" id="executionLatency">
                0 ms
            </div>
        </div>

        <div class="card">
            <div class="label">TOTAL FEES</div>
            <div class="value" id="executionFees">
                $0.00
            </div>
        </div>

        <div class="card">
            <div class="label">EXECUTIONS</div>
            <div class="value" id="executionTotal">
                0
            </div>
        </div>

        <div class="card">
            <div class="label">FAILED EXECUTIONS</div>
            <div class="value" id="executionFailed">
                0
            </div>
        </div>

        <div class="card">
            <div class="label">PARTIAL FILLS</div>
            <div class="value" id="executionPartialFills">
                0
            </div>
        </div>
    </div>

    <div class="muted">
        Realistic simulated execution metrics including
        slippage, fees, liquidity, latency, failures,
        and partial fills. Historical logs may include
        executions from before the current execution_v1
        model was frozen.
    </div>
</section>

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

<<section>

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

    <h2>⚔️ Champion vs. Challenger — Realistic Execution Simulation</h2>

    <div class="grid">
        <div class="card">
            <div class="label" id="championVersion">
                TEST CHAMPION
            </div>

            <div class="value">
                Realistic Simulation
            </div>

            <div>
                Closed Trades:
                <span id="championTrades">0</span>
            </div>

            <div>
                Win Rate:
                <span id="championWinRate">0.00%</span>
            </div>

            <div>
                Realistic P/L:
                <span id="championPnl">$0.00</span>
            </div>

            <div>
                Profit Factor:
                <span id="championPf">N/A</span>
            </div>
        </div>

        <div class="card">
            <div class="label" id="challengerVersion">
                CHALLENGER
            </div>

            <div class="value">
                Realistic Simulation
            </div>

            <div>
                Closed Trades:
                <span id="challengerTrades">0</span>
            </div>

            <div>
                Win Rate:
                <span id="challengerWinRate">0.00%</span>
            </div>

            <div>
                Realistic P/L:
                <span id="challengerPnl">$0.00</span>
            </div>

            <div>
                Profit Factor:
                <span id="challengerPf">N/A</span>
            </div>
        </div>
    </div>

    <div style="margin-top: 14px;">
        <strong>Latest Completed Experiment</strong><br>

        Test ID:
        <span id="ccTestId">Checking...</span><br>

        Observations:
        <span id="ccObservations">Checking...</span><br>

        P/L Difference:
        <span id="ccPnlDelta">Checking...</span><br>

        Comparison:
        <span id="ccComparison">Checking...</span><br>

        Decision:
        <span id="ccDecision">Checking...</span><br>

        Auto Promotion:
        <span id="ccAutoPromotion">Checking..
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

    <div class="muted">
        Historical memory is informational only. Existing source histories
        remain authoritative.
    </div>
</section>

.</span>
    </div>

    <div class="muted">
        Simulation only — results use the realistic execution model,
        including modeled fees, slippage, liquidity, latency, and
        partial fills. No real trades are placed.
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


    <section>
        <h2>🔎 Live Token Scanner</h2>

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

    <section>
        <h2>📈 Open Paper Positions</h2>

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

    <section>
        <h2>📋 Closed Paper Trades</h2>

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

    <section>
        <h2>⚡ Scanner Status</h2>

        <div style="padding:18px">
            <p>Last Scan: <span id="lastScan">N/A</span></p>
            <p>Tokens Scanned: <span id="scanned">0</span></p>
            <p>Passing: <span id="passing">0</span></p>
            <p>Failing: <span id="failing">0</span></p>
        </div>
    </section>

</div>

<footer>
    Simulation only • No wallet • No real trades
</footer>


<script>

async function updateExecutionMetrics() {
    try {
        const response = await fetch(
            "/api/execution-metrics"
        );

        if (!response.ok) {
            throw new Error(
                `HTTP ${response.status}`
            );
        }

        const data = await response.json();

        document.getElementById(
            "executionSuccessRate"
        ).textContent =
            Number(data.success_rate_pct || 0).toFixed(2) + "%";

        document.getElementById(
            "executionFillRate"
        ).textContent =
            Number(data.fill_rate_pct || 0).toFixed(2) + "%";

        document.getElementById(
            "executionSlippage"
        ).textContent =
            Number(data.average_slippage_pct || 0).toFixed(2) + "%";

        document.getElementById(
            "executionLatency"
        ).textContent =
            Number(data.average_latency_ms || 0).toFixed(0) + " ms";

        document.getElementById(
            "executionFees"
        ).textContent =
            "$" + Number(data.total_fees_usd || 0).toFixed(2);

        document.getElementById(
            "executionTotal"
        ).textContent =
            data.total_executions || 0;

        document.getElementById(
            "executionFailed"
        ).textContent =
            data.failed_executions || 0;

        document.getElementById(
            "executionPartialFills"
        ).textContent =
            data.partial_fills || 0;

    } catch (error) {
        console.error(
            "Execution metrics update failed:",
            error
        );
    }
}

async function updateDailyLimits() {
    try {
        const response = await fetch("/api/daily-limits");
        const data = await response.json();

        document.getElementById("dailyPnl").textContent =
            (data.daily_pnl >= 0 ? "+" : "") + money(data.daily_pnl);

        document.getElementById("dailyTakeProfit").textContent =
            "+" + money(data.take_profit);

        document.getElementById("dailyStopLoss").textContent =
            money(data.stop_loss);

        const status = document.getElementById("dailyLimitStatus");

        if (data.active_limit === "take_profit") {
            status.textContent = "🟡 TP REACHED • ENTRIES BLOCKED";
            status.className = "blocked";
        } else if (data.active_limit === "stop_loss") {
            status.textContent = "🔴 SL REACHED • ENTRIES BLOCKED";
            status.className = "negative";
        } else {
            status.textContent = "🟢 TRADING";
            status.className = "positive";
        }
    } catch (error) {
        console.error("Daily limits status check failed:", error);
    }
}

async function updateEmergencyStopStatus() {
    try {
        const response = await fetch("/api/emergency-stop/status");
        const data = await response.json();

        const status =
            document.getElementById("emergencyStopStatus");

        if (data.emergency_stop) {
            status.textContent = "🔴 EMERGENCY STOP";
            status.className = "negative";
        } else {
            status.textContent = "🟢 ACTIVE";
            status.className = "positive";
        }
    } catch (error) {
        console.error("Emergency stop status check failed:", error);
    }
}

document.getElementById("emergencyStopButton").addEventListener("click", async () => {
    const password = prompt("Enter your control password:");

    if (!password) {
        return;
    }

    const confirmed = confirm(
        "Activate EMERGENCY STOP and block all new simulated entries?"
    );

    if (!confirmed) {
        return;
    }

    const response = await fetch("/api/emergency-stop/activate", {
        method: "POST",
        headers: {
            "Content-Type": "application/json"
        },
        body: JSON.stringify({
            password: password
        })
    });

    if (response.ok) {
        await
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

updateEmergencyStopStatus();
        alert("Emergency Stop activated.");
    } else {
        alert("Emergency Stop failed. Check your password.");
    }
});

document.getElementById("resumeTradingButton").addEventListener("click", async () => {
    const password = prompt("Enter your control password:");

    if (!password) {
        return;
    }

    const confirmed = confirm(
        "Resume simulated trading and allow new entries again?"
    );

    if (!confirmed) {
        return;
    }

    const response = await fetch("/api/emergency-stop/resume", {
        method: "POST",
        headers: {
            "Content-Type": "application/json"
        },
        body: JSON.stringify({
            password: password
        })
    });

    if (response.ok) {
        await updateEmergencyStopStatus();
        alert("Simulated trading resumed.");
    } else {
        alert("Resume failed. Check your password.");
    }
});

function money(value) {
    const number = Number(value || 0);

    return "$" + number.toLocaleString(undefined, {
        minimumFractionDigits: 2,
        maximumFractionDigits: 2
    });
}


function price(value) {

    if (value === null || value === undefined) {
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
    return Number(value) >= 0 ? "positive" : "negative";
}


async function updateDashboard() {

    try {

        const response = await fetch("/api/data");
        const data = await response.json();

        const scanner = data.scanner || {};
        const portfolio = data.portfolio || {};

        const stopResponse = await fetch("/api/emergency-stop/status");
        const stopData = await stopResponse.json();
        const emergencyStopActive = stopData.emergency_stop === true;

        const positions = portfolio.open_positions || [];
        const closed = portfolio.closed_trades || [];

        let openValue = 0;

        positions.forEach(position => {
            openValue += Number(position.current_value_usd || 0);
        });

        const startingBalance =
            Number(portfolio.starting_balance || 0);

        const virtualBalance =
            Number(portfolio.virtual_balance || 0);

        const portfolioValue =
            virtualBalance + openValue;

        const totalPnl =
            portfolioValue - startingBalance;

        const wins = closed.filter(
            trade => Number(trade.realized_pnl_usd || 0) > 0
        ).length;

        const winRate =
            closed.length
            ? (wins / closed.length) * 100
            : 0;

            const losses = closed.filter(
    trade => Number(trade.realized_pnl_usd || 0) < 0
).length;

const winningPnl = closed
    .filter(trade => Number(trade.realized_pnl_usd || 0) > 0)
    .reduce(
        (total, trade) =>
            total + Number(trade.realized_pnl_usd || 0),
        0
    );

    const losingPnl = closed
    .filter(trade => Number(trade.realized_pnl_usd || 0) < 0)
    .reduce(
        (total, trade) =>
            total + Number(trade.realized_pnl_usd || 0),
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
    : 0;

    const bestTrade =
    closed.length > 0
    ? Math.max(
        ...closed.map(
            trade => Number(trade.realized_pnl_usd || 0)
        )
    )
    : 0;

    const worstTrade =
    closed.length > 0
    ? Math.min(
        ...closed.map(
            trade => Number(trade.realized_pnl_usd || 0)
        )
    )
    : 0;

const realizedPnl = closed.reduce(
    (total, trade) =>
        total + Number(trade.realized_pnl_usd || 0),
    0
);

const unrealizedPnl = positions.reduce(
    (total, position) =>
        total + Number(position.pnl_usd || 0),
    0
);

const totalReturn =
    startingBalance > 0
    ? (totalPnl / startingBalance) * 100
    : 0;


        document.getElementById("startingBalance").textContent =
            money(startingBalance);

        document.getElementById("virtualBalance").textContent =
            money(virtualBalance);

        document.getElementById("openValue").textContent =
            money(openValue);

        document.getElementById("portfolioValue").textContent =
            money(portfolioValue);

        const pnlElement =
            document.getElementById("totalPnl");

        pnlElement.textContent =
            (totalPnl >= 0 ? "+" : "") + money(totalPnl);

        pnlElement.className =
            "value " + pnlClass(totalPnl);

        document.getElementById("winRate").textContent =
            winRate.toFixed(2) + "%";

            document.getElementById("averageWin").textContent =
    "+" + money(averageWin);

document.getElementById("averageWin").className =
    "value " + pnlClass(averageWin);

    document.getElementById("averageLoss").textContent =
    money(averageLoss);

    document.getElementById("profitFactor").textContent =
    profitFactor.toFixed(2);

    document.getElementById("bestTrade").textContent =
    (bestTrade >= 0 ? "+" : "") + money(bestTrade);

document.getElementById("bestTrade").className =
    "value " + pnlClass(bestTrade);

    document.getElementById("worstTrade").textContent =
    money(worstTrade);

document.getElementById("worstTrade").className =
    "value " + pnlClass(worstTrade);

document.getElementById("averageLoss").className =
    "value " + pnlClass(averageLoss);

            document.getElementById("realizedPnl").textContent =
    (realizedPnl >= 0 ? "+" : "") + money(realizedPnl);

    document.getElementById("realizedPnl").className =
    "value " + pnlClass(realizedPnl);

    document.getElementById("unrealizedPnl").textContent =
    (unrealizedPnl >= 0 ? "+" : "") + money(unrealizedPnl);

    document.getElementById("unrealizedPnl").className =
    "value " + pnlClass(unrealizedPnl);

    document.getElementById("winningTrades").textContent =
    wins;

    document.getElementById("losingTrades").textContent =
    losses;

    document.getElementById("closedTrades").textContent =
    closed.length;

    document.getElementById("totalReturn").textContent =
    (totalReturn >= 0 ? "+" : "") +
    totalReturn.toFixed(2) + "%";

    document.getElementById("totalReturn").className =
    "value " + pnlClass(totalReturn);


        // TOKEN SCANNER

        const tokenTable =
            document.getElementById("tokenTable");

        tokenTable.innerHTML = "";

        const tokens = scanner.tokens || [];

        tokens.forEach(token => {

            const row =
                document.createElement("tr");

            const status =
                token.passed
                    ? (
                        emergencyStopActive
                            ? '<span class="blocked">● QUALIFIED • ENTRY BLOCKED</span>'
                            : '<span class="pass">● PASS</span>'
                        )
                    : '<span class="fail">● FAIL</span>';

            row.innerHTML = `
                <td>${token.name || "Unknown"}</td>
                <td>${token.symbol || "Unknown"}</td>
                <td>${price(token.price)}</td>
                <td>${money(token.liquidityUsd)}</td>
                <td>${money(token.volume24hUsd)}</td>
                <td>${token.buys24h || 0}</td>
                <td>${token.sells24h || 0}</td>
                <td>${token.transactions24h || 0}</td>
                <td class="score">${token.score || 0}/80</td>
                <td>${status}</td>
            `;

            tokenTable.appendChild(row);
        });


        // OPEN POSITIONS

        const positionTable =
            document.getElementById("positionTable");

        positionTable.innerHTML = "";

        positions.forEach(position => {

            const row =
                document.createElement("tr");

            row.innerHTML = `
                <td>${position.name || "Unknown"}</td>
                <td>${position.symbol || "Unknown"}</td>
                <td>${price(position.entry_price)}</td>
                <td>${price(position.current_price)}</td>
                <td>${money(position.current_value_usd)}</td>

                <td class="${pnlClass(position.pnl_usd)}">
                    ${money(position.pnl_usd)}
                </td>

                <td class="${pnlClass(position.pnl_pct)}">
                    ${Number(position.pnl_pct || 0).toFixed(2)}%
                </td>

                <td>${position.score_at_entry || 0}/80</td>
            `;

            positionTable.appendChild(row);
        });


        // CLOSED TRADES

        const closedTable =
            document.getElementById("closedTable");

        closedTable.innerHTML = "";

        closed.forEach(trade => {

            const row =
                document.createElement("tr");

            row.innerHTML = `
                <td>${trade.name || "Unknown"}</td>
                <td>${trade.symbol || "Unknown"}</td>
                <td>${price(trade.entry_price)}</td>
                <td>${price(trade.exit_price)}</td>

                <td class="${pnlClass(trade.realized_pnl_usd)}">
                    ${money(trade.realized_pnl_usd)}
                </td>

                <td class="${pnlClass(trade.realized_pnl_pct)}">
                    ${Number(
                        trade.realized_pnl_pct || 0
                    ).toFixed(2)}%
                </td>

                <td>${trade.exit_reason || "N/A"}</td>
            `;

            closedTable.appendChild(row);
        });


        // STATUS

        document.getElementById("lastScan").textContent =
            scanner.last_scan_at || "N/A";

        document.getElementById("scanned").textContent =
            scanner.tokens_scanned || 0;

        document.getElementById("passing").textContent =
            scanner.tokens_passing || 0;

        document.getElementById("failing").textContent =
            Math.max(
                0,
                Number(scanner.tokens_scanned || 0) -
                Number(scanner.tokens_passing || 0)
            );

    }

    catch (error) {

        console.error(
            "Dashboard update failed:",
            error
        );
    }
}

async function updateValidationStatus() {
    try {
        const response = await fetch("/api/validation-status");
        const data = await response.json();

        document.getElementById("validationRunId").textContent =
            data.validation_run_id ?? "Unknown";

        document.getElementById("validationObservations").textContent =
            data.observations ?? 0;

        document.getElementById("validationMinimum").textContent =
            data.minimum_observations ?? 100;

        document.getElementById("validationRemaining").textContent =
            data.remaining ?? 0;

        document.getElementById("validationStatus").textContent =
            data.full ? "FROZEN / READY" : "COLLECTING";
    } catch (error) {
        console.error("Validation status update failed:", error);
    }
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


async function updatePhase5ChampionStatus() {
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

updateExperimentDatabaseDashboard();

setInterval(
    updateExperimentDatabaseDashboard,
    60000
);

document.addEventListener(
    "DOMContentLoaded",
    () => {
        updatePhase5ChampionStatus();

        setInterval(
            updatePhase5ChampionStatus,
            10000
        );
    }
);

async function updateChampionChallenger() {
    try {
        const response = await fetch(
            "/api/champion-challenger"
        );

        const data = await response.json();

        if (!data.available) {
            document.getElementById(
                "ccTestId"
            ).textContent = "NO COMPLETED EXPERIMENT";

            document.getElementById(
                "ccObservations"
            ).textContent = "0";

            document.getElementById(
                "ccPnlDelta"
            ).textContent = "$0.00";

            document.getElementById(
                "ccComparison"
            ).textContent = "WAITING FOR DATA";

            document.getElementById(
                "ccDecision"
            ).textContent = "WAITING FOR DATA";

            document.getElementById(
                "ccAutoPromotion"
            ).textContent = "DISABLED";

            return;
        }

        const champion = data.champion || {};
        const challenger = data.challenger || {};

        const formatSignedUsd = (value) => {
            const amount = Number(value ?? 0);

            if (amount > 0) {
                return "+$" + amount.toFixed(2);
            }

            if (amount < 0) {
                return "-$" + Math.abs(amount).toFixed(2);
            }

            return "$0.00";
        };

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

        document.getElementById(
            "championVersion"
        ).textContent =
            "TEST CHAMPION — " +
            (data.champion_version ?? "UNKNOWN");

        document.getElementById(
            "challengerVersion"
        ).textContent =
            "CHALLENGER — " +
            (data.challenger_version ?? "UNKNOWN");

        document.getElementById(
            "championTrades"
        ).textContent =
            champion.closed_trades ?? 0;

        document.getElementById(
            "championWinRate"
        ).textContent =
            formatWinRate(
                champion.win_rate
            );

        document.getElementById(
            "championPnl"
        ).textContent =
            formatSignedUsd(
                champion.total_pnl_usd
            );

        document.getElementById(
            "championPf"
        ).textContent =
            champion.profit_factor ?? "N/A";

        document.getElementById(
            "challengerTrades"
        ).textContent =
            challenger.closed_trades ?? 0;

        document.getElementById(
            "challengerWinRate"
        ).textContent =
            formatWinRate(
                challenger.win_rate
            );

        document.getElementById(
            "challengerPnl"
        ).textContent =
            formatSignedUsd(
                challenger.total_pnl_usd
            );

        document.getElementById(
            "challengerPf"
        ).textContent =
            challenger.profit_factor ?? "N/A";

        document.getElementById(
            "ccTestId"
        ).textContent =
            data.test_id ?? "UNKNOWN";

        document.getElementById(
            "ccObservations"
        ).textContent =
            (data.observations ?? 0) +
            " / " +
            (data.minimum_observations ?? 0);

        document.getElementById(
            "ccPnlDelta"
        ).textContent =
            formatSignedUsd(
                data.pnl_delta_usd
            );

        document.getElementById(
            "ccComparison"
        ).textContent =
            (data.comparison_improvements ?? 0) +
            " / " +
            (data.required_improvements ?? 2) +
            " METRICS IMPROVED";

        document.getElementById(
            "ccDecision"
        ).textContent =
            data.decision ?? "UNKNOWN";

        document.getElementById(
            "ccAutoPromotion"
        ).textContent =
            data.automatic_promotion_allowed
                ? "ENABLED"
                : "DISABLED";

    } catch (error) {
        console.error(
            "Champion/Challenger update failed:",
            error
        );
    }
}

updateEmergencyStopStatus();
updateDailyLimits();
updateExecutionMetrics();
updateExecutionMetrics();
updateValidationStatus();
updateLearningEngine();
updatePhase4Experiment();
setInterval(
    updatePhase4Experiment,
    60000
);

updateChampionChallenger();
updatePhase21Research();
updateDashboard();

setInterval(
    updateDashboard,
    60000
);

setInterval(
    updateExecutionMetrics,
    60000
);

setInterval(
    updateExecutionMetrics,
    60000
);

setInterval(
    updateDailyLimits,
    60000
);

setInterval(
    updateLearningEngine,
    60000
);

setInterval(
    updateChampionChallenger,
    60000
);

setInterval(
    updateValidationStatus,
    60000
);

setInterval(
    updatePhase21Research,
    60000
);

</script>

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
