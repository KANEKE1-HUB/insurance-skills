"""Evidence helpers with explicit fact/inference separation."""

from __future__ import annotations

from datetime import date
from typing import Any

from .privacy import redact_text

CLAIM_TYPES = {
    "verified_fact",
    "client_statement",
    "advisor_inference",
    "assumption",
    "unknown",
}
SOURCE_TYPES = {
    "client_input",
    "policy_document",
    "official_source",
    "product_brochure",
    "verified_knowledge_base",
    "calculation",
    "model_inference",
    "none",
}


def make_evidence(
    evidence_id: str,
    claim: str,
    claim_type: str,
    source_type: str,
    source_ref: str,
    *,
    as_of: str | None = None,
    verified: bool = False,
    confidence: str = "medium",
    jurisdiction: str = "UNKNOWN",
    source_version: str | None = None,
    notes: str | None = None,
) -> dict[str, Any]:
    """Build an evidence record and enforce conservative verification rules."""

    if claim_type not in CLAIM_TYPES:
        raise ValueError(f"unsupported claim_type: {claim_type}")
    if source_type not in SOURCE_TYPES:
        raise ValueError(f"unsupported source_type: {source_type}")
    if claim_type in {"advisor_inference", "assumption", "unknown"} and verified:
        raise ValueError("inferences, assumptions, and unknowns cannot be marked verified")
    if not evidence_id.startswith("EV-"):
        raise ValueError("evidence_id must start with EV-")

    safe_claim, _ = redact_text(claim)
    safe_ref, _ = redact_text(source_ref)
    record: dict[str, Any] = {
        "evidence_id": evidence_id,
        "claim": safe_claim,
        "claim_type": claim_type,
        "source_type": source_type,
        "source_ref": safe_ref,
        "as_of": as_of or date.today().isoformat(),
        "verified": bool(verified),
        "confidence": confidence,
        "jurisdiction": jurisdiction,
    }
    if source_version:
        record["source_version"] = source_version
    if notes:
        safe_notes, _ = redact_text(notes)
        record["notes"] = safe_notes
    return record


def facts_only(evidence: list[dict[str, Any]]) -> list[dict[str, str]]:
    """Return only verified facts, preserving evidence references."""

    return [
        {"claim": item["claim"], "evidence_id": item["evidence_id"]}
        for item in evidence
        if item.get("claim_type") == "verified_fact" and item.get("verified") is True
    ]


def unverified_statements(evidence: list[dict[str, Any]]) -> list[dict[str, str]]:
    return [
        {"claim": item["claim"], "evidence_id": item["evidence_id"]}
        for item in evidence
        if not (item.get("claim_type") == "verified_fact" and item.get("verified") is True)
    ]


def evidence_index(evidence: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    return {item["evidence_id"]: item for item in evidence}
