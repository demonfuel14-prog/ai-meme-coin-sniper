"""Phase 24 Profitability Add-On 5: Token Risk Intelligence.

This module bridges the already-validated Phase 10 TokenRiskGate into the
Phase 24 profitability research surface.

It is deliberately research-only:
- it does not change production entries;
- it does not mutate the Champion;
- it does not automatically select parameters;
- it does not enable real-money execution;
- it does not fabricate unavailable on-chain evidence.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, Mapping

from python.token_risk_contract import UNAVAILABLE_RISK_CHECKS
from python.token_risk_gate import TokenRiskGate


TOKEN_RISK_INTELLIGENCE_VERSION = "token_risk_intelligence_v1"

SAFETY = {
    "research_only": True,
    "simulation_only": True,
    "controls_entries": False,
    "production_champion_mutation_allowed": False,
    "automatic_production_promotion_allowed": False,
    "live_execution_allowed": False,
    "fabricates_unavailable_onchain_evidence": False,
}

CLASSIFICATION_ORDER = {
    "BLOCK": 0,
    "WARN": 1,
    "PASS": 2,
}


def _project_root(root: str | Path | None = None) -> Path:
    if root is not None:
        return Path(root)

    return Path(__file__).resolve().parents[1]


def _candidate_observation_paths(root: Path) -> list[Path]:
    candidates: list[Path] = []

    data_dir = os.environ.get("DATA_DIR")
    if data_dir:
        candidates.append(
            Path(data_dir) / "phase22_market_observations.json"
        )

    candidates.extend(
        [
            root / "python" / "phase22_market_observations.json",
            root / "phase22_market_observations.json",
        ]
    )

    unique: list[Path] = []
    seen: set[str] = set()

    for path in candidates:
        key = str(path.resolve())

        if key not in seen:
            seen.add(key)
            unique.append(path)

    return unique


def load_observation_state(
    root: str | Path | None = None,
) -> tuple[dict[str, Any], str | None, str | None]:
    project_root = _project_root(root)

    for path in _candidate_observation_paths(project_root):
        if not path.exists():
            continue

        try:
            payload = json.loads(
                path.read_text(encoding="utf-8-sig")
            )
        except Exception as exc:
            return (
                {},
                str(path),
                f"{type(exc).__name__}: {exc}",
            )

        if not isinstance(payload, dict):
            return (
                {},
                str(path),
                "observation state is not a JSON object",
            )

        return payload, str(path), None

    return {}, None, None


def _observation_list(payload: Any) -> list[Mapping[str, Any]]:
    if isinstance(payload, list):
        return [
            item
            for item in payload
            if isinstance(item, Mapping)
        ]

    if not isinstance(payload, Mapping):
        return []

    observations = payload.get("observations")

    if isinstance(observations, list):
        return [
            item
            for item in observations
            if isinstance(item, Mapping)
        ]

    if any(
        key in payload
        for key in (
            "price",
            "liquidity_usd",
            "volume_24h_usd",
            "buys_24h",
            "sells_24h",
        )
    ):
        return [payload]

    return []


def _latest_rows(
    state: Mapping[str, Any],
) -> list[tuple[str, Mapping[str, Any]]]:
    raw_tokens = state.get("tokens", {})

    if not isinstance(raw_tokens, Mapping):
        return []

    rows: list[tuple[str, Mapping[str, Any]]] = []

    for address, payload in raw_tokens.items():
        observations = _observation_list(payload)

        if not observations:
            continue

        rows.append(
            (
                str(address),
                observations[-1],
            )
        )

    return rows


def normalize_phase10_row(
    address: str,
    raw: Mapping[str, Any],
) -> dict[str, Any]:
    """Map a live observation onto the exact Phase 10 contract.

    Missing values remain missing/invalid values rather than being invented.
    The existing Phase 10 integrity detector therefore fails closed.
    """

    return {
        "timestamp": raw.get("timestamp", ""),
        "address": raw.get("address") or address,
        "name": raw.get("name", ""),
        "symbol": raw.get("symbol", ""),
        "price": raw.get("price"),
        "liquidity_usd": raw.get("liquidity_usd"),
        "volume_24h_usd": raw.get("volume_24h_usd"),
        "buys_24h": raw.get("buys_24h"),
        "sells_24h": raw.get("sells_24h"),
    }


def _serialize_finding(finding: Any) -> dict[str, Any]:
    return {
        "code": finding.code,
        "severity": finding.severity,
        "score": finding.score,
        "observed_value": finding.observed_value,
        "threshold": finding.threshold,
        "description": finding.description,
    }


def assess_observation(
    row: Mapping[str, Any],
    *,
    gate: TokenRiskGate | None = None,
) -> dict[str, Any]:
    risk_gate = gate or TokenRiskGate()
    decision = risk_gate.evaluate(dict(row))
    assessment = decision.assessment

    findings = [
        _serialize_finding(item)
        for item in assessment.findings
    ]

    return {
        "timestamp": assessment.timestamp,
        "address": assessment.address,
        "symbol": assessment.symbol,
        "risk_score": assessment.risk_score,
        "classification": assessment.classification,
        "phase10_entry_allowed": bool(
            decision.entry_allowed
        ),
        "simulated_entry_research_allowed": bool(
            decision.entry_allowed
        ),
        "research_entry_gate": (
            "BLOCKED_BY_TOKEN_RISK"
            if not decision.entry_allowed
            else "RISK_CLEARED"
        ),
        "findings": findings,
        "finding_codes": [
            item["code"]
            for item in findings
        ],
        "unavailable_checks": list(
            assessment.unavailable_checks
        ),
    }


def _assessment_error(
    address: str,
    raw: Mapping[str, Any],
    exc: Exception,
) -> dict[str, Any]:
    return {
        "timestamp": raw.get("timestamp", ""),
        "address": address,
        "symbol": raw.get("symbol", ""),
        "risk_score": 100,
        "classification": "BLOCK",
        "phase10_entry_allowed": False,
        "simulated_entry_research_allowed": False,
        "research_entry_gate": "BLOCKED_BY_TOKEN_RISK",
        "findings": [
            {
                "code": "TOKEN_RISK_ASSESSMENT_ERROR",
                "severity": "BLOCK",
                "score": 100,
                "observed_value": None,
                "threshold": "successful_phase10_assessment",
                "description": (
                    "Phase 10 token-risk assessment failed closed: "
                    f"{type(exc).__name__}"
                ),
            }
        ],
        "finding_codes": [
            "TOKEN_RISK_ASSESSMENT_ERROR"
        ],
        "unavailable_checks": list(
            UNAVAILABLE_RISK_CHECKS
        ),
    }


def build_token_risk_intelligence(
    root: str | Path | None = None,
    *,
    observation_state: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    source_path: str | None = None
    source_error: str | None = None

    if observation_state is None:
        state, source_path, source_error = (
            load_observation_state(root)
        )
    else:
        state = dict(observation_state)

    latest = _latest_rows(state)
    gate = TokenRiskGate()

    tokens: list[dict[str, Any]] = []

    for address, raw in latest:
        row = normalize_phase10_row(
            address,
            raw,
        )

        try:
            assessment = assess_observation(
                row,
                gate=gate,
            )
        except Exception as exc:
            assessment = _assessment_error(
                address,
                raw,
                exc,
            )

        tokens.append(assessment)

    tokens.sort(
        key=lambda item: (
            CLASSIFICATION_ORDER.get(
                item["classification"],
                99,
            ),
            -int(item["risk_score"]),
            str(item["symbol"]),
            str(item["address"]),
        )
    )

    counts = {
        "PASS": 0,
        "WARN": 0,
        "BLOCK": 0,
    }

    for item in tokens:
        classification = item["classification"]

        if classification in counts:
            counts[classification] += 1

    blocked = counts["BLOCK"]
    warned = counts["WARN"]
    passed = counts["PASS"]

    if source_error:
        status = "source_error"
    elif not tokens:
        status = "collecting"
    else:
        status = "ready"

    return {
        "version": TOKEN_RISK_INTELLIGENCE_VERSION,
        "status": status,
        "source_path": source_path,
        "source_error": source_error,
        "tracked_tokens": len(tokens),
        "classification_counts": counts,
        "pass_count": passed,
        "warn_count": warned,
        "block_count": blocked,
        "risk_cleared_count": passed + warned,
        "risk_blocked_count": blocked,
        "tokens": tokens,
        "unavailable_checks": list(
            UNAVAILABLE_RISK_CHECKS
        ),
        "unavailable_checks_policy": (
            "Explicitly unavailable; never fabricated."
        ),
        "phase10": {
            "gate": "token_risk_gate_v1",
            "engine": "token_risk_engine_v1",
            "classification_model": [
                "PASS",
                "WARN",
                "BLOCK",
            ],
            "used_before_simulated_entry_research": True,
        },
        "safety": dict(SAFETY),
    }
