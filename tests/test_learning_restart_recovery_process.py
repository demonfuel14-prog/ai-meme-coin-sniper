from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]

CHILD_SCRIPT = r"""
import json
import sys
from datetime import datetime, timedelta, timezone

from python import learning_history
from python import strategy_proposals
from python.proposal_evidence import (
    build_proposal_selection_dataset,
)


CHAMPION_VERSION = "strategy_14"

CURRENT_PARAMETERS = {
    "score_threshold": 65,
    "stop_loss_pct": 7.5,
    "take_profit_pct": 20.0,
}


def build_selection_dataset():
    start = datetime(
        2026,
        1,
        1,
        tzinfo=timezone.utc,
    )

    # 32 chronological rows produce 25 protected
    # development rows and 7 holdout rows.
    #
    # Development:
    #   5 wins at +10
    #   20 losses at -5
    #
    # This satisfies minimum evidence while remaining
    # weak enough to select score_threshold 65 -> 70.
    pnl_values = (
        [10.0] * 5
        + [-5.0] * 20
        + [1.0] * 7
    )

    closed_trades = []

    for index, pnl in enumerate(
        pnl_values
    ):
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

        closed_trades.append(
            {
                "status": "closed",
                "entry_execution_id": (
                    f"restart-{index:03d}"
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
                "exit_reason": (
                    "take_profit"
                    if pnl > 0
                    else "stop_loss"
                ),
            }
        )

    dataset = (
        build_proposal_selection_dataset(
            closed_trades
        )
    )

    if len(dataset["rows"]) != 25:
        raise RuntimeError(
            "Restart fixture did not produce "
            "25 development rows."
        )

    return dataset


def output(payload):
    print(
        json.dumps(
            payload,
            sort_keys=True,
        )
    )


action = sys.argv[1]

proposal_path = (
    strategy_proposals
    .PROPOSAL_HISTORY_PATH
)

learning_path = (
    learning_history
    .LEARNING_HISTORY_PATH
)


if action == "create_proposal":
    dataset = build_selection_dataset()

    proposal = (
        strategy_proposals.propose_strategy(
            champion_version=(
                CHAMPION_VERSION
            ),
            current_parameters=(
                CURRENT_PARAMETERS
            ),
            paper_summary={
                "closed_trades": 32,
            },
            selection_dataset=dataset,
        )
    )

    if proposal is None:
        raise RuntimeError(
            "Expected restart fixture "
            "to create a proposal."
        )

    if (
        proposal.get("candidate_id")
        != "score_threshold_70"
    ):
        raise RuntimeError(
            "Unexpected restart candidate."
        )

    if learning_path.exists():
        raise RuntimeError(
            "Learning history must not exist "
            "before restart recovery."
        )

    proposal_history = (
        strategy_proposals._load_json(
            proposal_path,
            [],
        )
    )

    if len(proposal_history) != 1:
        raise RuntimeError(
            "Expected exactly one persisted proposal."
        )

    output(
        {
            "action": action,
            "proposal_id": (
                proposal["proposal_id"]
            ),
            "proposal_count": len(
                proposal_history
            ),
            "learning_exists": (
                learning_path.exists()
            ),
        }
    )


elif action == "recover":
    summary = (
        learning_history
        .recover_learning_history_from_proposal_history()
    )

    proposal_history = (
        strategy_proposals._load_json(
            proposal_path,
            [],
        )
    )

    durable_history = (
        learning_history.load_learning_history()
    )

    if len(proposal_history) != 1:
        raise RuntimeError(
            "Recovery changed proposal count."
        )

    if len(durable_history) != 1:
        raise RuntimeError(
            "Recovery must leave exactly "
            "one learning event."
        )

    record = durable_history[0]

    if (
        record.get("result")
        != "PROPOSAL_CREATED"
    ):
        raise RuntimeError(
            "Recovered event has wrong result."
        )

    if (
        record.get("proposal_id")
        != proposal_history[0].get(
            "proposal_id"
        )
    ):
        raise RuntimeError(
            "Recovered proposal identity mismatch."
        )

    output(
        {
            "action": action,
            "summary": summary,
            "proposal_count": len(
                proposal_history
            ),
            "learning_count": len(
                durable_history
            ),
            "history_id": record[
                "history_id"
            ],
            "proposal_id": record[
                "proposal_id"
            ],
        }
    )


elif action == "evaluate_after_restart":
    dataset = build_selection_dataset()

    result = (
        learning_history
        .evaluate_and_record_learning(
            champion_version=(
                CHAMPION_VERSION
            ),
            current_parameters=(
                CURRENT_PARAMETERS
            ),
            paper_summary={
                "closed_trades": 32,
            },
            selection_dataset=dataset,
        )
    )

    proposal_history = (
        strategy_proposals._load_json(
            proposal_path,
            [],
        )
    )

    durable_history = (
        learning_history.load_learning_history()
    )

    if (
        result.get("status")
        != "SKIPPED_ACTIVE_PROPOSAL"
    ):
        raise RuntimeError(
            "Fresh evaluator should skip "
            "the active recovered proposal."
        )

    if len(proposal_history) != 1:
        raise RuntimeError(
            "Fresh evaluator duplicated proposal."
        )

    if len(durable_history) != 1:
        raise RuntimeError(
            "Fresh evaluator duplicated learning event."
        )

    output(
        {
            "action": action,
            "status": result["status"],
            "recovery": result["recovery"],
            "proposal_count": len(
                proposal_history
            ),
            "learning_count": len(
                durable_history
            ),
            "history_id": (
                durable_history[0][
                    "history_id"
                ]
            ),
        }
    )


else:
    raise RuntimeError(
        f"Unknown action: {action}"
    )
"""


def _run_child(
    data_dir: Path,
    action: str,
) -> dict:
    env = os.environ.copy()

    env["DATA_DIR"] = str(
        data_dir
    )

    existing_pythonpath = env.get(
        "PYTHONPATH",
        "",
    )

    pythonpath_parts = [
        str(REPO_ROOT),
    ]

    if existing_pythonpath:
        pythonpath_parts.append(
            existing_pythonpath
        )

    env["PYTHONPATH"] = os.pathsep.join(
        pythonpath_parts
    )

    result = subprocess.run(
        [
            sys.executable,
            "-c",
            CHILD_SCRIPT,
            action,
        ],
        cwd=REPO_ROOT,
        env=env,
        text=True,
        capture_output=True,
        check=False,
    )

    assert result.returncode == 0, (
        "Fresh child process failed.\n"
        f"ACTION: {action}\n"
        f"STDOUT:\n{result.stdout}\n"
        f"STDERR:\n{result.stderr}"
    )

    output_lines = [
        line
        for line in result.stdout.splitlines()
        if line.strip()
    ]

    assert output_lines, (
        f"Fresh child produced no output: {action}"
    )

    return json.loads(
        output_lines[-1]
    )


def test_fresh_process_restart_recovers_once_and_prevents_duplicates(
    tmp_path: Path,
):
    data_dir = (
        tmp_path
        / "restart-data"
    )

    # Process 1:
    # Persist the modern proposal, then terminate without
    # recording its Learning History event. This recreates
    # the crash window between those two durable writes.
    created = _run_child(
        data_dir,
        "create_proposal",
    )

    assert created["proposal_count"] == 1
    assert created["learning_exists"] is False

    proposal_path = (
        data_dir
        / "strategy_proposal_history.json"
    )

    learning_path = (
        data_dir
        / "learning_history.json"
    )

    assert proposal_path.exists()
    assert not learning_path.exists()

    proposal_bytes = (
        proposal_path.read_bytes()
    )

    # Process 2:
    # A completely fresh interpreter must reconstruct the
    # missing Learning History event from proposal history.
    first_recovery = _run_child(
        data_dir,
        "recover",
    )

    assert first_recovery["summary"] == {
        "proposal_records": 1,
        "eligible_records": 1,
        "recovered": 1,
        "already_present": 0,
        "skipped_legacy": 0,
    }

    assert first_recovery["proposal_count"] == 1
    assert first_recovery["learning_count"] == 1

    assert (
        first_recovery["proposal_id"]
        == created["proposal_id"]
    )

    first_history_id = (
        first_recovery["history_id"]
    )

    assert learning_path.exists()

    # Recovery must treat proposal history as a source,
    # never rewrite it.
    assert (
        proposal_path.read_bytes()
        == proposal_bytes
    )

    # Process 3:
    # Restart once more. The deterministic event must be
    # recognized rather than appended a second time.
    second_recovery = _run_child(
        data_dir,
        "recover",
    )

    assert second_recovery["summary"] == {
        "proposal_records": 1,
        "eligible_records": 1,
        "recovered": 0,
        "already_present": 1,
        "skipped_legacy": 0,
    }

    assert second_recovery["learning_count"] == 1

    assert (
        second_recovery["history_id"]
        == first_history_id
    )

    assert (
        proposal_path.read_bytes()
        == proposal_bytes
    )

    # Process 4:
    # Exercise the normal evaluator after recovery. The
    # active proposal must block a new proposal/evaluation,
    # while recovery remains idempotent.
    evaluated = _run_child(
        data_dir,
        "evaluate_after_restart",
    )

    assert (
        evaluated["status"]
        == "SKIPPED_ACTIVE_PROPOSAL"
    )

    assert evaluated["recovery"] == {
        "proposal_records": 1,
        "eligible_records": 1,
        "recovered": 0,
        "already_present": 1,
        "skipped_legacy": 0,
    }

    assert evaluated["proposal_count"] == 1
    assert evaluated["learning_count"] == 1

    assert (
        evaluated["history_id"]
        == first_history_id
    )

    assert (
        proposal_path.read_bytes()
        == proposal_bytes
    )

    durable_history = json.loads(
        learning_path.read_text(
            encoding="utf-8"
        )
    )

    assert len(durable_history) == 1

    assert (
        durable_history[0]["history_id"]
        == first_history_id
    )

    assert (
        durable_history[0]["proposal_id"]
        == created["proposal_id"]
    )
