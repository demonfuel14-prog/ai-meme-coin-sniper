from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, Mapping

IDENTITY_VERSION = "production_identity_v1"


def build_deployment_identity(data_dir: Path, *, environ: Mapping[str, str] | None = None) -> dict[str, Any]:
    env = dict(os.environ if environ is None else environ)
    lineage_path = Path(data_dir) / "production_paper_epoch.json"
    lineage = {}
    if lineage_path.is_file():
        lineage = json.loads(lineage_path.read_text(encoding="utf-8-sig"))
    return {
        "version": IDENTITY_VERSION,
        "git_commit": env.get("RAILWAY_GIT_COMMIT_SHA"),
        "git_branch": env.get("RAILWAY_GIT_BRANCH"),
        "deployment_id": env.get("RAILWAY_DEPLOYMENT_ID"),
        "service_name": env.get("RAILWAY_SERVICE_NAME"),
        "environment_name": env.get("RAILWAY_ENVIRONMENT_NAME"),
        "volume_mount_path": env.get("RAILWAY_VOLUME_MOUNT_PATH"),
        "epoch_id": lineage.get("epoch_id"),
        "epoch_created_by_revision": lineage.get("code_revision"),
        "validation_run_id": lineage.get("validation_run_id"),
        "simulation_only": lineage.get("mode") == "simulation_only",
        "automatic_champion_promotion_allowed": lineage.get("automatic_champion_promotion_allowed", False),
    }