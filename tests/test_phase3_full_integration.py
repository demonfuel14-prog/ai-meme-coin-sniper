import json
import os
import subprocess
import sys
from pathlib import Path


CURRENT_PARAMETERS = {
    "score_threshold": 65,
    "stop_loss_pct": 7.5,
    "take_profit_pct": 20.0,
}


CHILD_PROGRAM = r"""
import json
from datetime import datetime, timedelta, timezone

from python.proposal_evidence import (
    build_proposal_selection_dataset,
)
from python.learning_history import (
    evaluate_and_record_learning,
    load_learning_history,
)
from python import strategy_proposals
import dashboard


CHAMPION_VERSION = "strategy_14"

CURRENT_PARAMETERS = {
    "score_threshold": 65,
    "stop_loss_pct": 7.5,
    "take_profit_pct": 20.0,
}


def build_closed_trades():
    # 32 chronological rows with the default 20% holdout
    # leave exactly 25 protected development rows.
    #
    # Development:
    #   5 wins
    #   20 losses
    #
    # Holdout:
    #   7 wins
    #
    # This satisfies the evidence minimums while keeping
    # protected development performance deliberately weak.
    outcomes = (
        ["win"] * 5
        + ["loss"] * 20
        + ["win"] * 7
    )

    start = datetime(
        2026,
        1,
        1,
        tzinfo=timezone.utc,
    )

    closed_trades = []

    for index, outcome in enumerate(outcomes):
        opened_at = (
            start
            + timedelta(
                hours=index * 2
            )
        )

        closed_at = (
            opened_at
            + timedelta(
                minutes=30
            )
        )

        if outcome == "win":
            pnl = 10.0
            exit_reason = "take_profit"
        else:
            pnl = -8.0
            exit_reason = "stop_loss"

        closed_trades.append({
            "status": "closed",
            "entry_execution_id": (
                f"phase3-trade-{index:03d}"
            ),
            "strategy_version": (
                CHAMPION_VERSION
            ),
            "opened_at": (
                opened_at.isoformat()
            ),
            "closed_at": (
                closed_at.isoformat()
            ),
            "score": 70,
            "liquidity_at_entry": 10000.0,
            "market_price_at_signal": 0.001,
            "volume_at_entry": 5000.0,
            "realized_pnl_usd": pnl,
            "realized_pnl_pct": pnl,
            "exit_reason": exit_reason,
        })

    return closed_trades


closed_trades = build_closed_trades()

selection_dataset = (
    build_proposal_selection_dataset(
        closed_trades
    )
)

winning_pnls = [
    trade["realized_pnl_usd"]
    for trade in closed_trades
    if trade["realized_pnl_usd"] > 0
]

losing_pnls = [
    trade["realized_pnl_usd"]
    for trade in closed_trades
    if trade["realized_pnl_usd"] < 0
]

gross_profit = sum(winning_pnls)
gross_loss = abs(sum(losing_pnls))

paper_summary = {
    "closed_trades": closed_trades,
    "total_pnl": sum(
        trade["realized_pnl_usd"]
        for trade in closed_trades
    ),
    "win_rate": (
        len(winning_pnls)
        / len(closed_trades)
        * 100.0
    ),
    "profit_factor": (
        gross_profit / gross_loss
        if gross_loss
        else None
    ),
}

evaluation = (
    evaluate_and_record_learning(
        champion_version=CHAMPION_VERSION,
        current_parameters=(
            CURRENT_PARAMETERS
        ),
        paper_summary=paper_summary,
        selection_dataset=(
            selection_dataset
        ),
    )
)

proposal_path = (
    strategy_proposals
    .PROPOSAL_HISTORY_PATH
)

learning_history = (
    load_learning_history()
)

proposal_history = json.loads(
    proposal_path.read_text(
        encoding="utf-8"
    )
)

learning_path = (
    dashboard.load_learning_history
    .__globals__["LEARNING_HISTORY_PATH"]
)

proposal_bytes_before_dashboard = (
    proposal_path.read_bytes()
)

learning_bytes_before_dashboard = (
    learning_path.read_bytes()
)

dashboard.app.config["TESTING"] = True

client = dashboard.app.test_client()

response = client.get(
    "/api/learning-engine"
)

dashboard_payload = (
    response.get_json()
)

proposal_unchanged = (
    proposal_path.read_bytes()
    == proposal_bytes_before_dashboard
)

learning_unchanged = (
    learning_path.read_bytes()
    == learning_bytes_before_dashboard
)

proposal = evaluation.get(
    "proposal"
)

evidence = evaluation.get(
    "proposal_evidence"
)

result = {
    "selection_rows": len(
        selection_dataset["rows"]
    ),
    "evaluation_status": (
        evaluation["status"]
    ),
    "history_recorded": (
        evaluation["history_recorded"]
    ),
    "history_id": (
        evaluation["history_id"]
    ),
    "proposal_evidence": {
        "ready": evidence["ready"],
        "development_rows": (
            evidence["development_rows"]
        ),
        "champion_rows": (
            evidence["champion_rows"]
        ),
        "usable_outcome_rows": (
            evidence["usable_outcome_rows"]
        ),
        "wins": evidence["wins"],
        "losses": evidence["losses"],
        "breakevens": (
            evidence["breakevens"]
        ),
        "blocking_reasons": (
            evidence["blocking_reasons"]
        ),
        "selection_dataset_fingerprint": (
            evidence[
                "selection_dataset_fingerprint"
            ]
        ),
    },
    "proposal": {
        "proposal_id": (
            proposal["proposal_id"]
        ),
        "candidate_id": (
            proposal["candidate_id"]
        ),
        "current_parameters": (
            proposal["current_parameters"]
        ),
        "proposed_parameters": (
            proposal["proposed_parameters"]
        ),
        "automatic_promotion_allowed": (
            proposal[
                "automatic_promotion_allowed"
            ]
        ),
    },
    "proposal_count": len(
        proposal_history
    ),
    "learning_count": len(
        learning_history
    ),
    "persisted_proposal_id": (
        proposal_history[0][
            "proposal_id"
        ]
    ),
    "persisted_learning": {
        "history_id": (
            learning_history[0][
                "history_id"
            ]
        ),
        "result": (
            learning_history[0][
                "result"
            ]
        ),
        "proposal_id": (
            learning_history[0][
                "proposal_id"
            ]
        ),
        "champion_version": (
            learning_history[0][
                "champion_version"
            ]
        ),
        "current_parameters": (
            learning_history[0][
                "current_parameters"
            ]
        ),
        "selection_dataset_fingerprint": (
            learning_history[0][
                "selection_dataset_fingerprint"
            ]
        ),
    },
    "dashboard_status_code": (
        response.status_code
    ),
    "dashboard": dashboard_payload,
    "proposal_unchanged_by_dashboard": (
        proposal_unchanged
    ),
    "learning_unchanged_by_dashboard": (
        learning_unchanged
    ),
    "proposal_path": str(
        proposal_path
    ),
    "learning_path": str(
        learning_path
    ),
}

print(
    "PHASE3_RESULT="
    + json.dumps(
        result,
        sort_keys=True,
    )
)
"""


def _run_isolated_phase3(
    data_dir: Path,
) -> dict:
    repo_root = (
        Path(__file__)
        .resolve()
        .parents[1]
    )

    env = os.environ.copy()

    env["DATA_DIR"] = str(
        data_dir
    )

    existing_pythonpath = env.get(
        "PYTHONPATH"
    )

    env["PYTHONPATH"] = (
        str(repo_root)
        if not existing_pythonpath
        else (
            str(repo_root)
            + os.pathsep
            + existing_pythonpath
        )
    )

    result = subprocess.run(
        [
            sys.executable,
            "-c",
            CHILD_PROGRAM,
        ],
        cwd=repo_root,
        env=env,
        text=True,
        capture_output=True,
        check=False,
    )

    if result.returncode != 0:
        raise AssertionError(
            "Isolated Phase 3 process failed.\n"
            f"STDOUT:\n{result.stdout}\n"
            f"STDERR:\n{result.stderr}"
        )

    marker = "PHASE3_RESULT="

    result_lines = [
        line
        for line in result.stdout.splitlines()
        if line.startswith(marker)
    ]

    if len(result_lines) != 1:
        raise AssertionError(
            "Expected exactly one Phase 3 "
            "result line.\n"
            f"STDOUT:\n{result.stdout}\n"
            f"STDERR:\n{result.stderr}"
        )

    return json.loads(
        result_lines[0][
            len(marker):
        ]
    )


def test_full_phase3_pipeline_persists_and_reaches_dashboard(
    tmp_path: Path,
):
    data_dir = (
        tmp_path
        / "phase3-integration-data"
    )

    result = _run_isolated_phase3(
        data_dir
    )

    # Protected dataset/evidence boundary.
    assert result["selection_rows"] == 25

    evidence = result[
        "proposal_evidence"
    ]

    assert evidence["ready"] is True
    assert evidence["development_rows"] == 25
    assert evidence["champion_rows"] == 25
    assert evidence["usable_outcome_rows"] == 25
    assert evidence["wins"] == 5
    assert evidence["losses"] == 20
    assert evidence["breakevens"] == 0
    assert evidence["blocking_reasons"] == []

    fingerprint = evidence[
        "selection_dataset_fingerprint"
    ]

    assert isinstance(
        fingerprint,
        str,
    )
    assert len(fingerprint) == 64

    # Automatic candidate/proposal boundary.
    assert (
        result["evaluation_status"]
        == "PROPOSAL_CREATED"
    )

    assert result["history_recorded"] is True

    proposal = result["proposal"]

    assert (
        proposal["candidate_id"]
        == "score_threshold_70"
    )

    assert (
        proposal["current_parameters"]
        == CURRENT_PARAMETERS
    )

    assert (
        proposal["proposed_parameters"]
        == {
            "score_threshold": 70,
        }
    )

    assert (
        proposal[
            "automatic_promotion_allowed"
        ]
        is False
    )

    # Durable proposal + Learning History boundary.
    assert result["proposal_count"] == 1
    assert result["learning_count"] == 1

    assert (
        result["persisted_proposal_id"]
        == proposal["proposal_id"]
    )

    persisted = result[
        "persisted_learning"
    ]

    assert (
        persisted["history_id"]
        == result["history_id"]
    )

    assert (
        persisted["result"]
        == "PROPOSAL_CREATED"
    )

    assert (
        persisted["proposal_id"]
        == proposal["proposal_id"]
    )

    assert (
        persisted["champion_version"]
        == "strategy_14"
    )

    assert (
        persisted["current_parameters"]
        == CURRENT_PARAMETERS
    )

    assert (
        persisted[
            "selection_dataset_fingerprint"
        ]
        == fingerprint
    )

    # Dashboard must read the actual persisted Learning
    # History through its production API path.
    assert (
        result["dashboard_status_code"]
        == 200
    )

    dashboard_data = result[
        "dashboard"
    ]

    assert (
        dashboard_data["available"]
        is True
    )

    assert (
        dashboard_data["evaluation_count"]
        == 1
    )

    assert (
        dashboard_data["champion_version"]
        == "strategy_14"
    )

    assert (
        dashboard_data["current_parameters"]
        == CURRENT_PARAMETERS
    )

    assert (
        dashboard_data["result"]
        == "PROPOSAL_CREATED"
    )

    assert (
        dashboard_data["proposal_id"]
        == proposal["proposal_id"]
    )

    assert (
        dashboard_data[
            "selection_dataset_fingerprint"
        ]
        == fingerprint
    )

    dashboard_evidence = (
        dashboard_data["evidence"]
    )

    assert dashboard_evidence["ready"] is True
    assert (
        dashboard_evidence[
            "development_rows"
        ]
        == 25
    )
    assert (
        dashboard_evidence[
            "usable_outcome_rows"
        ]
        == 25
    )
    assert dashboard_evidence["wins"] == 5
    assert dashboard_evidence["losses"] == 20
    assert dashboard_evidence["breakevens"] == 0
    assert (
        dashboard_evidence[
            "blocking_reasons"
        ]
        == []
    )

    # Dashboard remains read-only and does not expose
    # protected raw learning rows.
    assert (
        result[
            "proposal_unchanged_by_dashboard"
        ]
        is True
    )

    assert (
        result[
            "learning_unchanged_by_dashboard"
        ]
        is True
    )

    serialized_dashboard = json.dumps(
        dashboard_data,
        sort_keys=True,
    )

    assert "features" not in serialized_dashboard
    assert "labels" not in serialized_dashboard
    assert "closed_trades" not in serialized_dashboard
    assert "selection_dataset" not in dashboard_data
    assert "proposal_evidence" not in dashboard_data

    # Fresh-process DATA_DIR isolation must keep every
    # durable Step 19 artifact inside pytest's temp area.
    assert (
        Path(result["proposal_path"]).resolve()
        == (
            data_dir
            / "strategy_proposal_history.json"
        ).resolve()
    )

    assert (
        Path(result["learning_path"]).resolve()
        == (
            data_dir
            / "learning_history.json"
        ).resolve()
    )
