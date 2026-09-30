from collections.abc import Mapping
from dataclasses import asdict, dataclass, is_dataclass
import hashlib
import json
import math


PAPER_SOAK_FINGERPRINT_VERSION = "paper_soak_fingerprint_v1"


@dataclass(frozen=True)
class PaperSoakDriftReport:
    matches: bool
    reference_fingerprint: str
    current_fingerprint: str


def canonicalize_paper_soak_evidence(value):
    if is_dataclass(value):
        return canonicalize_paper_soak_evidence(asdict(value))

    if isinstance(value, Mapping):
        return {
            str(key): canonicalize_paper_soak_evidence(item)
            for key, item in sorted(
                value.items(),
                key=lambda pair: str(pair[0]),
            )
        }

    if isinstance(value, (tuple, list)):
        return [
            canonicalize_paper_soak_evidence(item)
            for item in value
        ]

    if isinstance(value, float):
        if not math.isfinite(value):
            raise ValueError(
                "non-finite values cannot be fingerprinted"
            )

        if value == 0:
            return 0.0

        return value

    if value is None or isinstance(value, (str, int, bool)):
        return value

    raise TypeError(
        f"unsupported evidence type: {type(value).__name__}"
    )


def canonical_paper_soak_json(value):
    return json.dumps(
        canonicalize_paper_soak_evidence(value),
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    )


def paper_soak_fingerprint(value):
    payload = canonical_paper_soak_json(value).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def detect_paper_soak_drift(reference, current):
    reference_fingerprint = paper_soak_fingerprint(reference)
    current_fingerprint = paper_soak_fingerprint(current)

    return PaperSoakDriftReport(
        matches=reference_fingerprint == current_fingerprint,
        reference_fingerprint=reference_fingerprint,
        current_fingerprint=current_fingerprint,
    )
