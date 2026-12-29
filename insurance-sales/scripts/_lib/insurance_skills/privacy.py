"""Minimal data maximisation guards.

The project never needs raw identifiers to do its work. This module finds common
sensitive patterns, redacts them, and removes explicit sensitive fields before a
handoff or example is written.

It is deliberately conservative: it does not attempt face/name recognition and
never claims that a document is fully anonymised. Human review is still needed.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, asdict
from typing import Any


@dataclass(frozen=True)
class Finding:
    kind: str
    masked: str
    field_path: str | None = None

    def to_dict(self) -> dict[str, Any]:
        result = asdict(self)
        if result["field_path"] is None:
            result.pop("field_path")
        return result


# Keep these patterns moderately conservative to avoid turning ordinary dates
# or plan numbers into false positives. Contextual fields are removed by key.
_PATTERNS: tuple[tuple[str, re.Pattern[str], str], ...] = (
    ("cn_mobile", re.compile(r"(?<!\d)1[3-9]\d{9}(?!\d)"), "1**********"),
    ("email", re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"), "[EMAIL]"),
    (
        "cn_id_number",
        re.compile(r"(?<!\d)\d{17}[\dXx](?!\d)"),
        "******************",
    ),
    (
        "bank_card_like",
        re.compile(r"(?<!\d)(?:\d[ -]?){15,18}\d(?!\d)"),
        "**** **** **** ****",
    ),
)

SENSITIVE_FIELD_NAMES: frozenset[str] = frozenset(
    {
        "name",
        "full_name",
        "real_name",
        "client_name",
        "customer_name",
        "phone",
        "mobile",
        "phone_number",
        "email",
        "address",
        "home_address",
        "id",
        "id_number",
        "national_id",
        "identity_number",
        "passport_number",
        "policy_number",
        "policy_no",
        "contract_number",
        "bank_account",
        "card_number",
        "wechat",
        "wechat_id",
        "medical_history",
        "diagnosis",
        "medication",
        "health_record",
        "password",
        "secret",
        "token",
        "otp",
    }
)

_SAFE_SUFFIXES = (
    "handoff_id",
    "case_id",
    "lead_id",
    "evidence_id",
    "task_id",
    "goal_id",
    "policy_type",
    "policy_status",
)


def _is_sensitive_key(key: str) -> bool:
    lowered = key.lower().strip()
    if lowered in SENSITIVE_FIELD_NAMES:
        return True
    if lowered.endswith(_SAFE_SUFFIXES):
        return False
    # Catch common composed fields such as customer_phone or diagnosis_notes.
    tokens = set(re.split(r"[^a-z0-9]+", lowered))
    return bool(tokens & SENSITIVE_FIELD_NAMES)


def scan_text(text: str, field_path: str | None = None) -> list[Finding]:
    """Return findings without including the original sensitive value."""

    findings: list[Finding] = []
    for kind, pattern, mask in _PATTERNS:
        for _match in pattern.finditer(text):
            findings.append(Finding(kind=kind, masked=mask, field_path=field_path))
    return findings


def redact_text(text: str, field_path: str | None = None) -> tuple[str, list[Finding]]:
    """Replace recognised values and return the safe text plus findings."""

    findings: list[Finding] = []
    redacted = text
    for kind, pattern, mask in _PATTERNS:
        matches = list(pattern.finditer(redacted))
        if matches:
            findings.extend(
                Finding(kind=kind, masked=mask, field_path=field_path) for _ in matches
            )
            redacted = pattern.sub(mask, redacted)
    return redacted, findings


def sanitize_payload(
    value: Any, _path: str = ""
) -> tuple[Any, list[Finding]]:
    """Recursively drop known sensitive keys and redact patterns in strings.

    Returns a new structure; the input object is not mutated.
    """

    findings: list[Finding] = []
    if isinstance(value, Mapping):
        cleaned: dict[str, Any] = {}
        for raw_key, raw_value in value.items():
            key = str(raw_key)
            path = f"{_path}.{key}" if _path else key
            if _is_sensitive_key(key):
                findings.append(
                    Finding(
                        kind="sensitive_field_removed",
                        masked="[FIELD REMOVED]",
                        field_path=path,
                    )
                )
                continue
            cleaned_value, child_findings = sanitize_payload(raw_value, path)
            cleaned[key] = cleaned_value
            findings.extend(child_findings)
        return cleaned, findings
    if isinstance(value, list | tuple):
        cleaned_items = []
        for index, item in enumerate(value):
            child, child_findings = sanitize_payload(item, f"{_path}[{index}]")
            cleaned_items.append(child)
            findings.extend(child_findings)
        return cleaned_items, findings
    if isinstance(value, str):
        return redact_text(value, _path or None)
    return value, findings


def has_sensitive_payload(payload: Any) -> bool:
    _, findings = sanitize_payload(payload)
    return bool(findings)


def summarize_findings(findings: Iterable[Finding]) -> dict[str, int]:
    summary: dict[str, int] = {}
    for finding in findings:
        summary[finding.kind] = summary.get(finding.kind, 0) + 1
    return summary
