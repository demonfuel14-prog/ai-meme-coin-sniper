import json
import subprocess
import sys

from python.execution_failure_stress import (
    simulate_execution_failures,
)
from python.stress_batch import (
    run_seed_batch,
)
from python.stress_status import (
    read_stress_status,
)
from python.stress_storage import (
    load_stress_document,
    save_stress_document,
)


def test_durable_stress_evidence_round_trip(
    tmp_path,
):
    batch = run_seed_batch(
        [
            1,
            2,
            3,
        ],
        lambda seed:
            simulate_execution_failures(
                attempts=20,
                failure_probability=0.2,
                seed=seed,
                scenario_id="integration",
            ),
    )

    path = (
        tmp_path
        / f"{batch.batch_id}.json"
    )

    save_stress_document(
        path,
        batch,
    )

    loaded = load_stress_document(
        path
    )

    assert (
        loaded["batch"]["batch_id"]
        == batch.batch_id
    )

    status = read_stress_status(
        tmp_path
    )

    assert (
        status["status"]
        == "HEALTHY"
    )

    assert (
        status["read_only"]
        is True
    )


def test_tampered_stress_evidence_fails_closed(
    tmp_path,
):
    batch = run_seed_batch(
        [1],
        lambda seed: {
            "seed": seed,
        },
    )

    path = (
        tmp_path
        / f"{batch.batch_id}.json"
    )

    save_stress_document(
        path,
        batch,
    )

    document = json.loads(
        path.read_text()
    )

    document[
        "batch"
    ][
        "fingerprint"
    ] = "tampered"

    path.write_text(
        json.dumps(
            document
        )
    )

    assert (
        read_stress_status(
            tmp_path
        )["status"]
        == "DEGRADED"
    )


def test_phase11_and_phase12_import_together():
    code = (
        "import python.portfolio_risk_manager; "
        "import python.risk_managed_backtest; "
        "import python.stress_storage; "
        "import python.stress_status; "
        "import python.stress_batch; "
        "print('OK')"
    )

    result = subprocess.run(
        [
            sys.executable,
            "-c",
            code,
        ],
        capture_output=True,
        text=True,
        check=True,
    )

    assert (
        result.stdout.strip()
        == "OK"
    )
