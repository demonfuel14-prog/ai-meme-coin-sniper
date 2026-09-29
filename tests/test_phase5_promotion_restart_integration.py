"""Phase 5 cross-process Champion promotion/restart integration.

The scenarios intentionally cross real Python process boundaries to prove
that persisted Champion, audit, recovery, rollback-snapshot, and rollback
state survive process restart correctly.

No automatic promotion, automatic rollback, unattended promotion, or
real-money execution is enabled by these tests.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys

from python.champion_config_store import (
    load_champion_config,
)
from python.champion_promotion_contract import (
    AUTOMATIC_CHAMPION_PROMOTION_ALLOWED,
    AUTOMATIC_ROLLBACK_ALLOWED,
    REAL_MONEY_EXECUTION_ALLOWED,
    ROLLBACK_REQUIRES_MANUAL_APPROVAL,
    UNATTENDED_PROMOTION_ALLOWED,
)
from python.promotion_audit import (
    load_promotion_audit_history,
)
from python.rollback_audit import (
    load_rollback_audit_history,
)
from python.rollback_snapshot import (
    load_rollback_snapshot_history,
)


FRESH_PROCESS_DRIVER = r'''
from __future__ import annotations

import importlib.util
import json
from pathlib import Path
import sys


action = sys.argv[1]
base_path = Path(sys.argv[2])
repo_root = Path(sys.argv[3])

sys.path.insert(0, str(repo_root))


def load_step18_support():
    support_path = (
        repo_root
        / "tests"
        / "test_phase5_promotion_rollback_scenarios.py"
    )

    spec = importlib.util.spec_from_file_location(
        "_phase5_step18_support",
        support_path,
    )

    if spec is None or spec.loader is None:
        raise RuntimeError(
            "Could not load Step 18 integration support."
        )

    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    return module


support = load_step18_support()
paths = support._paths(base_path)


def promotion_inputs():
    return support._promotion_inputs()


if action == "promote":
    (
        experiment,
        proposal,
        request,
        source,
        result,
    ) = support._promote(paths)

    assert result["status"] == "COMPLETED"
    assert result["transaction_executed"] is True
    assert (
        result["champion_mutation_performed"]
        is True
    )

    champion = support.load_champion_config(
        paths["champion"]
    )

    assert (
        champion["champion_version"]
        == "strategy_15"
    )

    assert (
        champion["parameters"]
        == request["candidate_parameters"]
    )

    assert (
        len(
            support.load_promotion_audit_history(
                paths["promotion_audit"]
            )
        )
        == 1
    )

    assert (
        len(
            support.load_rollback_snapshot_history(
                paths["rollback_snapshot"]
            )
        )
        == 1
    )

    print(
        json.dumps(
            {
                "action": action,
                "champion_version": (
                    champion["champion_version"]
                ),
                "status": result["status"],
            }
        )
    )


elif action == "runtime_promoted":
    from python.champion_runtime import (
        RUNTIME_SOURCE_CANONICAL,
        resolve_runtime_champion_config,
    )

    (
        _experiment,
        _proposal,
        request,
    ) = promotion_inputs()

    runtime = resolve_runtime_champion_config(
        legacy_champion_version=(
            request["from_champion_version"]
        ),
        legacy_parameters=(
            request["from_parameters"]
        ),
        champion_path=paths["champion"],
    )

    assert (
        runtime["source"]
        == RUNTIME_SOURCE_CANONICAL
    )
    assert (
        runtime["canonical_config_present"]
        is True
    )
    assert (
        runtime["champion_version"]
        == "strategy_15"
    )
    assert (
        runtime["parameters"]
        == request["candidate_parameters"]
    )
    assert (
        runtime["champion_mutation_performed"]
        is False
    )
    assert (
        runtime[
            "automatic_champion_promotion_allowed"
        ]
        is False
    )
    assert (
        runtime["unattended_promotion_allowed"]
        is False
    )
    assert (
        runtime["real_money_execution_allowed"]
        is False
    )
    assert (
        runtime["automatic_rollback_allowed"]
        is False
    )

    print(
        json.dumps(
            {
                "action": action,
                "champion_version": (
                    runtime["champion_version"]
                ),
                "source": runtime["source"],
            }
        )
    )


elif action == "promotion_replay":
    (
        experiment,
        proposal,
        request,
    ) = promotion_inputs()

    result = support._execute_promotion(
        paths,
        experiment,
        proposal,
        request,
    )

    assert result["status"] == "COMPLETED"
    assert result["idempotent_replay"] is True
    assert result["transaction_executed"] is False
    assert (
        result["champion_mutation_performed"]
        is False
    )

    assert (
        len(
            support.load_promotion_audit_history(
                paths["promotion_audit"]
            )
        )
        == 1
    )

    assert (
        len(
            support.load_rollback_snapshot_history(
                paths["rollback_snapshot"]
            )
        )
        == 1
    )

    print(
        json.dumps(
            {
                "action": action,
                "idempotent_replay": True,
            }
        )
    )


elif action == "promotion_crash":
    import python.champion_promotion_transaction as tx

    from python.champion_promotion_transaction import (
        PromotionTransactionError,
    )
    from python.champion_promotion_contract import (
        PROMOTION_TX_RECOVERY_REQUIRED,
    )
    from python.promotion_audit import (
        PromotionAuditError,
    )

    (
        experiment,
        proposal,
        request,
    ) = promotion_inputs()

    support._initialize_source(
        paths,
        request,
    )

    def fail_audit(**_kwargs):
        raise PromotionAuditError(
            "Step 19 deterministic process crash"
        )

    tx.append_promotion_audit_record = fail_audit

    try:
        support._execute_promotion(
            paths,
            experiment,
            proposal,
            request,
        )

    except PromotionTransactionError as exc:
        assert (
            exc.status
            == PROMOTION_TX_RECOVERY_REQUIRED
        )

    else:
        raise AssertionError(
            "Promotion crash scenario did not fail."
        )

    champion = support.load_champion_config(
        paths["champion"]
    )

    assert (
        champion["champion_version"]
        == "strategy_15"
    )

    assert (
        support.load_promotion_audit_history(
            paths["promotion_audit"]
        )
        == []
    )

    assert (
        len(
            support.load_rollback_snapshot_history(
                paths["rollback_snapshot"]
            )
        )
        == 1
    )

    print(
        json.dumps(
            {
                "action": action,
                "champion_version": (
                    champion["champion_version"]
                ),
                "recovery_required": True,
            }
        )
    )


elif action == "promotion_recover":
    (
        experiment,
        proposal,
        request,
    ) = promotion_inputs()

    champion_before = (
        paths["champion"].read_bytes()
    )

    result = support._execute_promotion(
        paths,
        experiment,
        proposal,
        request,
    )

    assert result["status"] == "COMPLETED"
    assert result["idempotent_replay"] is True
    assert result["transaction_executed"] is False
    assert (
        result["champion_mutation_performed"]
        is False
    )

    assert (
        paths["champion"].read_bytes()
        == champion_before
    )

    assert (
        len(
            support.load_promotion_audit_history(
                paths["promotion_audit"]
            )
        )
        == 1
    )

    assert (
        len(
            support.load_rollback_snapshot_history(
                paths["rollback_snapshot"]
            )
        )
        == 1
    )

    print(
        json.dumps(
            {
                "action": action,
                "recovered": True,
                "champion_mutated": False,
            }
        )
    )


elif action == "rollback_crash":
    import python.manual_rollback as rollback_module

    from python.manual_rollback import (
        ManualRollbackError,
    )
    from python.rollback_audit import (
        RollbackAuditError,
    )

    snapshots = (
        support.load_rollback_snapshot_history(
            paths["rollback_snapshot"]
        )
    )

    assert len(snapshots) == 1
    snapshot = snapshots[0]

    request = support._create_rollback_request(
        paths,
        snapshot,
    )

    request_path = (
        base_path / "step19_rollback_request.json"
    )

    request_path.write_text(
        json.dumps(
            request,
            indent=2,
            sort_keys=True,
        ),
        encoding="utf-8",
    )

    def fail_audit(**_kwargs):
        raise RollbackAuditError(
            "Step 19 deterministic rollback crash"
        )

    rollback_module.append_rollback_audit_record = (
        fail_audit
    )

    try:
        support._execute_rollback(
            paths,
            request,
        )

    except ManualRollbackError:
        pass

    else:
        raise AssertionError(
            "Rollback crash scenario did not fail."
        )

    champion = support.load_champion_config(
        paths["champion"]
    )

    assert (
        champion
        == snapshot["source_champion"]
    )

    assert (
        support.load_rollback_audit_history(
            paths["rollback_audit"]
        )
        == []
    )

    assert paths["rollback_recovery"].exists()

    print(
        json.dumps(
            {
                "action": action,
                "champion_version": (
                    champion["champion_version"]
                ),
                "recovery_required": True,
            }
        )
    )


elif action == "rollback_recover":
    request_path = (
        base_path / "step19_rollback_request.json"
    )

    request = json.loads(
        request_path.read_text(
            encoding="utf-8"
        )
    )

    champion_before = (
        paths["champion"].read_bytes()
    )

    support._execute_rollback(
        paths,
        request,
    )

    assert (
        paths["champion"].read_bytes()
        == champion_before
    )

    history = (
        support.load_rollback_audit_history(
            paths["rollback_audit"]
        )
    )

    assert len(history) == 1

    snapshots = (
        support.load_rollback_snapshot_history(
            paths["rollback_snapshot"]
        )
    )

    assert len(snapshots) == 1

    champion = support.load_champion_config(
        paths["champion"]
    )

    assert (
        champion
        == snapshots[0]["source_champion"]
    )

    print(
        json.dumps(
            {
                "action": action,
                "recovered": True,
                "champion_version": (
                    champion["champion_version"]
                ),
            }
        )
    )


elif action == "rollback_replay":
    request_path = (
        base_path / "step19_rollback_request.json"
    )

    request = json.loads(
        request_path.read_text(
            encoding="utf-8"
        )
    )

    champion_before = (
        paths["champion"].read_bytes()
    )
    audit_before = (
        paths["rollback_audit"].read_bytes()
    )

    support._execute_rollback(
        paths,
        request,
    )

    assert (
        paths["champion"].read_bytes()
        == champion_before
    )
    assert (
        paths["rollback_audit"].read_bytes()
        == audit_before
    )

    assert (
        len(
            support.load_rollback_audit_history(
                paths["rollback_audit"]
            )
        )
        == 1
    )

    print(
        json.dumps(
            {
                "action": action,
                "audit_records": 1,
            }
        )
    )


elif action == "runtime_rolled_back":
    from python.champion_runtime import (
        RUNTIME_SOURCE_CANONICAL,
        resolve_runtime_champion_config,
    )

    (
        _experiment,
        _proposal,
        request,
    ) = promotion_inputs()

    runtime = resolve_runtime_champion_config(
        legacy_champion_version=(
            "legacy_should_not_win"
        ),
        legacy_parameters=(
            request["candidate_parameters"]
        ),
        champion_path=paths["champion"],
    )

    assert (
        runtime["source"]
        == RUNTIME_SOURCE_CANONICAL
    )
    assert (
        runtime["canonical_config_present"]
        is True
    )
    assert (
        runtime["champion_version"]
        == "strategy_14"
    )
    assert (
        runtime["parameters"]
        == request["from_parameters"]
    )
    assert (
        runtime["champion_mutation_performed"]
        is False
    )

    print(
        json.dumps(
            {
                "action": action,
                "champion_version": (
                    runtime["champion_version"]
                ),
                "source": runtime["source"],
            }
        )
    )


else:
    raise RuntimeError(
        f"Unknown Step 19 action: {action}"
    )
'''


def _assert_global_safety():
    assert (
        AUTOMATIC_CHAMPION_PROMOTION_ALLOWED
        is False
    )
    assert UNATTENDED_PROMOTION_ALLOWED is False
    assert REAL_MONEY_EXECUTION_ALLOWED is False
    assert AUTOMATIC_ROLLBACK_ALLOWED is False
    assert ROLLBACK_REQUIRES_MANUAL_APPROVAL is True


def _run_fresh_process(
    action,
    base_path,
):
    repo_root = Path(__file__).resolve().parents[1]

    environment = os.environ.copy()

    existing_pythonpath = environment.get(
        "PYTHONPATH"
    )

    if existing_pythonpath:
        environment["PYTHONPATH"] = (
            str(repo_root)
            + os.pathsep
            + existing_pythonpath
        )
    else:
        environment["PYTHONPATH"] = str(
            repo_root
        )

    completed = subprocess.run(
        [
            sys.executable,
            "-c",
            FRESH_PROCESS_DRIVER,
            action,
            str(base_path),
            str(repo_root),
        ],
        cwd=repo_root,
        env=environment,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )

    assert completed.returncode == 0, (
        f"Fresh process action {action!r} failed.\n"
        f"STDOUT:\n{completed.stdout}\n"
        f"STDERR:\n{completed.stderr}"
    )

    output_lines = [
        line.strip()
        for line in completed.stdout.splitlines()
        if line.strip()
    ]

    assert output_lines, (
        f"Fresh process action {action!r} "
        "produced no output."
    )

    payload = json.loads(
        output_lines[-1]
    )

    assert payload["action"] == action

    return payload


def _paths(base_path):
    return {
        "champion": (
            base_path / "champion_config.json"
        ),
        "promotion_audit": (
            base_path / "promotion_audit_history.json"
        ),
        "promotion_recovery": (
            base_path / "promotion_recovery_state.json"
        ),
        "rollback_snapshot": (
            base_path / "rollback_snapshot_history.json"
        ),
        "rollback_audit": (
            base_path / "rollback_audit_history.json"
        ),
        "rollback_recovery": (
            base_path / "rollback_recovery_state.json"
        ),
    }


def test_fresh_process_promotion_runtime_rollback_restart_round_trip(
    tmp_path,
):
    """Normal promotion survives restart; rollback does too."""

    _assert_global_safety()

    paths = _paths(tmp_path)

    promoted = _run_fresh_process(
        "promote",
        tmp_path,
    )

    assert (
        promoted["champion_version"]
        == "strategy_15"
    )

    champion_after_promotion = (
        paths["champion"].read_bytes()
    )

    runtime = _run_fresh_process(
        "runtime_promoted",
        tmp_path,
    )

    assert (
        runtime["champion_version"]
        == "strategy_15"
    )

    # Runtime resolution must remain read-only.
    assert (
        paths["champion"].read_bytes()
        == champion_after_promotion
    )

    replay = _run_fresh_process(
        "promotion_replay",
        tmp_path,
    )

    assert replay["idempotent_replay"] is True

    assert (
        paths["champion"].read_bytes()
        == champion_after_promotion
    )

    assert (
        len(
            load_promotion_audit_history(
                paths["promotion_audit"]
            )
        )
        == 1
    )

    assert (
        len(
            load_rollback_snapshot_history(
                paths["rollback_snapshot"]
            )
        )
        == 1
    )

    rollback_crash = _run_fresh_process(
        "rollback_crash",
        tmp_path,
    )

    assert (
        rollback_crash["champion_version"]
        == "strategy_14"
    )

    restored_after_crash = (
        paths["champion"].read_bytes()
    )

    assert (
        load_rollback_audit_history(
            paths["rollback_audit"]
        )
        == []
    )

    recovered = _run_fresh_process(
        "rollback_recover",
        tmp_path,
    )

    assert (
        recovered["champion_version"]
        == "strategy_14"
    )

    # Recovery must not perform a second Champion write.
    assert (
        paths["champion"].read_bytes()
        == restored_after_crash
    )

    assert (
        len(
            load_rollback_audit_history(
                paths["rollback_audit"]
            )
        )
        == 1
    )

    runtime_after_rollback = (
        _run_fresh_process(
            "runtime_rolled_back",
            tmp_path,
        )
    )

    assert (
        runtime_after_rollback[
            "champion_version"
        ]
        == "strategy_14"
    )

    assert (
        paths["champion"].read_bytes()
        == restored_after_crash
    )

    rollback_audit_before = (
        paths["rollback_audit"].read_bytes()
    )

    _run_fresh_process(
        "rollback_replay",
        tmp_path,
    )

    assert (
        paths["rollback_audit"].read_bytes()
        == rollback_audit_before
    )

    assert (
        len(
            load_promotion_audit_history(
                paths["promotion_audit"]
            )
        )
        == 1
    )

    assert (
        len(
            load_rollback_snapshot_history(
                paths["rollback_snapshot"]
            )
        )
        == 1
    )

    assert (
        len(
            load_rollback_audit_history(
                paths["rollback_audit"]
            )
        )
        == 1
    )

    final_champion = load_champion_config(
        paths["champion"]
    )

    assert (
        final_champion["champion_version"]
        == "strategy_14"
    )

    _assert_global_safety()


def test_post_commit_promotion_crash_recovers_after_fresh_process_restart(
    tmp_path,
):
    """A committed Champion survives a process crash before audit."""

    _assert_global_safety()

    paths = _paths(tmp_path)

    crashed = _run_fresh_process(
        "promotion_crash",
        tmp_path,
    )

    assert (
        crashed["champion_version"]
        == "strategy_15"
    )
    assert crashed["recovery_required"] is True

    committed_before_restart = (
        paths["champion"].read_bytes()
    )

    assert (
        load_promotion_audit_history(
            paths["promotion_audit"]
        )
        == []
    )

    assert (
        len(
            load_rollback_snapshot_history(
                paths["rollback_snapshot"]
            )
        )
        == 1
    )

    recovered = _run_fresh_process(
        "promotion_recover",
        tmp_path,
    )

    assert recovered["recovered"] is True
    assert recovered["champion_mutated"] is False

    # Restart recovery must prove the existing commit,
    # not mutate Champion for a second time.
    assert (
        paths["champion"].read_bytes()
        == committed_before_restart
    )

    assert (
        len(
            load_promotion_audit_history(
                paths["promotion_audit"]
            )
        )
        == 1
    )

    assert (
        len(
            load_rollback_snapshot_history(
                paths["rollback_snapshot"]
            )
        )
        == 1
    )

    runtime = _run_fresh_process(
        "runtime_promoted",
        tmp_path,
    )

    assert (
        runtime["champion_version"]
        == "strategy_15"
    )

    assert (
        paths["champion"].read_bytes()
        == committed_before_restart
    )

    _assert_global_safety()
