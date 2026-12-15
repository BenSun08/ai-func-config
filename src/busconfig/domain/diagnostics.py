"""Stable diagnostic categories for display without changing signed records."""

_CODES = {
    "ATTRIBUTE_BODY_DISAGREEMENT": "ATTRIBUTE_BODY_CONFLICT",
    "INVALID_SCHEMA": "MODEL_SCHEMA_INVALID",
    "INVALID_EVIDENCE_ID": "MODEL_EVIDENCE_INVALID",
    "UNVERIFIED_BEHAVIOR": "UNSUPPORTED_BEHAVIOR_CHECK",
}


def public_issue_code(detail: str) -> str:
    """Translate an existing diagnostic. Classification grants no new authority."""
    return _CODES.get(detail, detail)
