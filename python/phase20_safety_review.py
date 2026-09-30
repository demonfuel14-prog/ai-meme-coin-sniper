from __future__ import annotations

import hashlib
import json
import re
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Iterable, Mapping, Sequence

from python.phase18_execution_interface import phase18_contract
from python.phase19_acceptance import full_system_acceptance, phase19_contract

PHASE20_VERSION = "phase20_pre_wallet_safety_review_v1"
BASELINE_TAG = "phase19-complete"
SIMULATION_ONLY = True
REAL_MONEY_EXECUTION_ALLOWED = False
LIVE_ORDER_SUBMISSION_ALLOWED = False
WALLET_INTEGRATION_ALLOWED = False
TRANSACTION_SIGNING_ALLOWED = False
FUNDING_ALLOWED = False
EXCHANGE_CREDENTIALS_ALLOWED = False
AUTOMATIC_CHAMPION_PROMOTION_ALLOWED = False
PRODUCTION_STATE_MUTATION_ALLOWED = False
LIVE_TRANSITION_AUTHORIZED = False

PROHIBITED_CAPABILITIES = (
    "wallet_integration",
    "private_key_handling",
    "seed_phrase_handling",
    "transaction_signing",
    "funding",
    "exchange_credentials",
    "live_order_submission",
    "real_money_execution",
)

RUNTIME_FORBIDDEN_PATTERNS = (
    ("solana_client_import", r"(?:from|import)\s+solana(?:\.|\s)"),
    ("solders_import", r"(?:from|import)\s+solders(?:\.|\s)"),
    ("web3_import", r"(?:from|import)\s+web3(?:\.|\s)"),
    ("send_transaction_call", r"\bsend_transaction\s*\("),
    ("sign_transaction_call", r"\bsign_transaction\s*\("),
    ("send_raw_transaction_call", r"\bsend_raw_transaction\s*\("),
)

SENSITIVE_FIELD_NAMES = frozenset({
    "private_key",
    "privatekey",
    "seed_phrase",
    "seedphrase",
    "mnemonic",
    "secret_key",
    "secretkey",
    "wallet_secret",
})

SENSITIVE_ENV_FRAGMENTS = (
    "PRIVATE_KEY",
    "SEED_PHRASE",
    "MNEMONIC",
    "WALLET_SECRET",
    "TRADING_API_SECRET",
    "EXCHANGE_API_SECRET",
)


@dataclass(frozen=True)
class SafetyCheck:
    name: str
    passed: bool
    detail: str = ""


@dataclass(frozen=True)
class SafetyReviewReport:
    version: str
    baseline_tag: str
    ready: bool
    status: str
    checks_total: int
    checks_passed: int
    checks_failed: int
    fingerprint: str
    checks: tuple[SafetyCheck, ...]

    def public(self) -> dict[str, Any]:
        return {
            "version": self.version,
            "baseline_tag": self.baseline_tag,
            "ready": self.ready,
            "status": self.status,
            "checks_total": self.checks_total,
            "checks_passed": self.checks_passed,
            "checks_failed": self.checks_failed,
            "fingerprint": self.fingerprint,
            "simulation_only": True,
            "paper_only_release_accepted": self.ready,
            "live_transition_authorized": False,
            "wallet_integration_allowed": False,
            "transaction_signing_allowed": False,
            "funding_allowed": False,
            "exchange_credentials_allowed": False,
            "live_order_submission_allowed": False,
            "real_money_execution_allowed": False,
            "automatic_champion_promotion_allowed": False,
            "production_state_mutation_allowed": False,
        }


def phase20_contract() -> dict[str, Any]:
    return {
        "version": PHASE20_VERSION,
        "baseline_tag": BASELINE_TAG,
        "simulation_only": SIMULATION_ONLY,
        "wallet_integration_allowed": WALLET_INTEGRATION_ALLOWED,
        "transaction_signing_allowed": TRANSACTION_SIGNING_ALLOWED,
        "funding_allowed": FUNDING_ALLOWED,
        "exchange_credentials_allowed": EXCHANGE_CREDENTIALS_ALLOWED,
        "live_order_submission_allowed": LIVE_ORDER_SUBMISSION_ALLOWED,
        "real_money_execution_allowed": REAL_MONEY_EXECUTION_ALLOWED,
        "automatic_champion_promotion_allowed": AUTOMATIC_CHAMPION_PROMOTION_ALLOWED,
        "production_state_mutation_allowed": PRODUCTION_STATE_MUTATION_ALLOWED,
        "live_transition_authorized": LIVE_TRANSITION_AUTHORIZED,
        "prohibited_capabilities": PROHIBITED_CAPABILITIES,
    }


def evidence_fingerprint(checks: Iterable[SafetyCheck]) -> str:
    payload = [asdict(item) for item in checks]
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def build_report(checks: Iterable[SafetyCheck]) -> SafetyReviewReport:
    items = tuple(checks)
    passed = sum(item.passed for item in items)
    failed = len(items) - passed
    ready = failed == 0
    return SafetyReviewReport(
        version=PHASE20_VERSION,
        baseline_tag=BASELINE_TAG,
        ready=ready,
        status="paper_only_accepted" if ready else "blocked",
        checks_total=len(items),
        checks_passed=passed,
        checks_failed=failed,
        fingerprint=evidence_fingerprint(items),
        checks=items,
    )


def scan_runtime_source(source: str) -> tuple[SafetyCheck, ...]:
    checks = []
    for name, pattern in RUNTIME_FORBIDDEN_PATTERNS:
        checks.append(SafetyCheck(name, re.search(pattern, source, re.IGNORECASE) is None))
    checks.extend((
        SafetyCheck("phase18_submit_not_called", "PHASE18_EXECUTION_INTERFACE.submit(" not in source),
        SafetyCheck("phase18_execute_not_called", "PHASE18_EXECUTION_INTERFACE.execute(" not in source),
        SafetyCheck("phase19_status_present", '/phase19/acceptance' in source),
        SafetyCheck("phase18_status_present", '/phase18/execution' in source),
        SafetyCheck("phase17_status_present", '/phase17/security' in source),
        SafetyCheck("phase16_status_present", '/phase16/monitoring' in source),
        SafetyCheck("phase15_status_present", '/phase15/health' in source),
    ))
    return tuple(checks)


def review_environment_names(names: Iterable[str]) -> dict[str, Any]:
    normalized = tuple(sorted({str(name).upper() for name in names}))
    flagged = tuple(
        name for name in normalized
        if any(fragment in name for fragment in SENSITIVE_ENV_FRAGMENTS)
    )
    return {
        "secure": len(flagged) == 0,
        "flagged_names": flagged,
        "values_inspected": False,
    }


def find_sensitive_fields(value: Any, prefix: str = "$") -> tuple[str, ...]:
    found: list[str] = []
    if isinstance(value, Mapping):
        for key, child in value.items():
            key_text = str(key)
            child_path = f"{prefix}.{key_text}"
            if key_text.lower() in SENSITIVE_FIELD_NAMES:
                found.append(child_path)
            found.extend(find_sensitive_fields(child, child_path))
    elif isinstance(value, (list, tuple)):
        for index, child in enumerate(value):
            found.extend(find_sensitive_fields(child, f"{prefix}[{index}]"))
    return tuple(found)


def review_network_boundary(source: str) -> tuple[SafetyCheck, ...]:
    lower = source.lower()
    forbidden_imports = (
        "import solana",
        "from solana",
        "import solders",
        "from solders",
        "import web3",
        "from web3",
    )
    return (
        SafetyCheck("no_live_chain_client_import", not any(item in lower for item in forbidden_imports)),
        SafetyCheck("no_runtime_submit", "PHASE18_EXECUTION_INTERFACE.submit(" not in source),
        SafetyCheck("no_runtime_execute", "PHASE18_EXECUTION_INTERFACE.execute(" not in source),
    )


def gate_state(overrides: Mapping[str, bool] | None = None) -> dict[str, bool]:
    state = {
        "wallet_integration": False,
        "transaction_signing": False,
        "funding": False,
        "exchange_credentials": False,
        "live_order_submission": False,
        "real_money_execution": False,
    }
    if overrides:
        for key, value in overrides.items():
            if key in state:
                state[key] = bool(value)
    return state


def evaluate_live_gate(state: Mapping[str, bool]) -> dict[str, Any]:
    enabled = tuple(sorted(key for key, value in state.items() if bool(value)))
    return {
        "safe": len(enabled) == 0,
        "blocked": len(enabled) > 0,
        "enabled_capabilities": enabled,
        "live_transition_authorized": False,
    }


def validate_epoch_snapshot(snapshot: Mapping[str, Any], expected_epoch: str) -> tuple[SafetyCheck, ...]:
    return (
        SafetyCheck("epoch_id", snapshot.get("epoch_id") == expected_epoch),
        SafetyCheck("simulation_only", snapshot.get("mode") == "simulation_only"),
        SafetyCheck("auto_promotion_disabled", snapshot.get("automatic_champion_promotion_allowed") is False),
    )


def manual_review_evidence() -> dict[str, Any]:
    return {
        "review_scope": "paper_only_release",
        "paper_only_release_accepted": True,
        "live_transition_authorized": False,
        "wallet_review_performed": False,
        "private_key_review_performed": False,
        "funding_review_performed": False,
        "live_exchange_review_performed": False,
        "note": "Phase 20 closes the paper/simulation roadmap only.",
    }


def risk_register() -> tuple[dict[str, Any], ...]:
    return (
        {"risk": "wallet_or_key_material", "control": "not_integrated", "status": "blocked"},
        {"risk": "transaction_signing", "control": "not_integrated", "status": "blocked"},
        {"risk": "funding", "control": "not_integrated", "status": "blocked"},
        {"risk": "live_order_submission", "control": "not_integrated", "status": "blocked"},
        {"risk": "real_money_execution", "control": "not_integrated", "status": "blocked"},
    )


def final_safety_review(run_bot_source: str | None = None) -> SafetyReviewReport:
    checks: list[SafetyCheck] = []
    contract = phase20_contract()
    checks.extend((
        SafetyCheck("phase20_simulation_only", contract["simulation_only"] is True),
        SafetyCheck("phase20_wallet_disabled", contract["wallet_integration_allowed"] is False),
        SafetyCheck("phase20_signing_disabled", contract["transaction_signing_allowed"] is False),
        SafetyCheck("phase20_funding_disabled", contract["funding_allowed"] is False),
        SafetyCheck("phase20_exchange_credentials_disabled", contract["exchange_credentials_allowed"] is False),
        SafetyCheck("phase20_live_orders_disabled", contract["live_order_submission_allowed"] is False),
        SafetyCheck("phase20_real_money_disabled", contract["real_money_execution_allowed"] is False),
        SafetyCheck("phase20_auto_promotion_disabled", contract["automatic_champion_promotion_allowed"] is False),
        SafetyCheck("phase20_production_mutation_disabled", contract["production_state_mutation_allowed"] is False),
        SafetyCheck("phase20_live_transition_unauthorized", contract["live_transition_authorized"] is False),
    ))

    p18 = phase18_contract()
    p19 = phase19_contract()
    p19_report = full_system_acceptance()
    checks.extend((
        SafetyCheck("phase18_simulation_only", p18["simulation_only"] is True),
        SafetyCheck("phase18_wallet_disabled", p18["wallet_integration_allowed"] is False),
        SafetyCheck("phase18_live_orders_disabled", p18["live_order_submission_allowed"] is False),
        SafetyCheck("phase18_real_money_disabled", p18["real_money_execution_allowed"] is False),
        SafetyCheck("phase19_simulation_only", p19["simulation_only"] is True),
        SafetyCheck("phase19_wallet_disabled", p19["wallet_integration_allowed"] is False),
        SafetyCheck("phase19_live_orders_disabled", p19["live_order_submission_allowed"] is False),
        SafetyCheck("phase19_real_money_disabled", p19["real_money_execution_allowed"] is False),
        SafetyCheck("phase19_accepted", p19_report.ready is True and p19_report.checks_failed == 0),
    ))

    if run_bot_source is None:
        path = Path("run_bot.py")
        run_bot_source = path.read_text(encoding="utf-8-sig") if path.exists() else ""
    checks.extend(scan_runtime_source(run_bot_source))
    checks.extend(review_network_boundary(run_bot_source))

    gates = evaluate_live_gate(gate_state())
    checks.append(SafetyCheck("live_gate_fail_closed", gates["safe"] is True and gates["live_transition_authorized"] is False))
    checks.append(SafetyCheck("risk_register_all_blocked", all(item["status"] == "blocked" for item in risk_register())))
    return build_report(checks)


def phase20_status() -> dict[str, Any]:
    return final_safety_review().public()