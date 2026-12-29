"""Portable cross-skill handoff envelopes.

If a target skill cannot actually be invoked, callers must use manual_handoff and
must not claim the target returned a result.
"""

from __future__ import annotations

import re
from datetime import datetime
from typing import Any

from .privacy import sanitize_payload, scan_text

SKILLS = {"insurance-growth", "insurance-sales", "insurance-advisor"}
TARGETS = SKILLS | {"human-review"}
JURISDICTIONS = {"CN_MAINLAND", "HK", "GENERAL", "UNKNOWN"}
CONSENT = {"explicit", "inferred_limited", "not_provided", "withdrawn"}
MODES = {"direct_call", "manual_handoff"}
RISK_FLAGS = {
    "missing_source",
    "contradictory_facts",
    "jurisdiction_mismatch",
    "consent_limited",
    "sensitive_data_removed",
    "professional_review_required",
    "calculation_assumptions",
    "product_terms_unverified",
}
REQUIRED = {
    "handoff_id",
    "case_id",
    "source_skill",
    "target_skill",
    "task_intent",
    "jurisdiction",
    "verified_facts",
    "unknown_fields",
    "evidence_refs",
    "consent_status",
    "recommended_next_action",
    "human_review_required",
    "execution_mode",
    "handoff_summary",
    "created_at",
}
_ID_PATTERNS = {
    "handoff_id": re.compile(r"^HO-[A-Z0-9][A-Z0-9_-]{2,63}$"),
    "case_id": re.compile(r"^CASE-[A-Z0-9][A-Z0-9_-]{2,63}$"),
    "evidence_id": re.compile(r"^EV-[A-Z0-9][A-Z0-9_-]{2,63}$"),
}


def build_handoff(
    *,
    case_id: str,
    source_skill: str,
    target_skill: str,
    task_intent: str,
    jurisdiction: str,
    verified_facts: list[dict[str, str]],
    unknown_fields: list[str],
    evidence_refs: list[str],
    consent_status: str,
    recommended_next_action: str,
    handoff_summary: str,
    execution_mode: str = "manual_handoff",
    human_review_required: bool = False,
    risk_flags: list[str] | None = None,
    handoff_id: str | None = None,
    created_at: str | None = None,
) -> dict[str, Any]:
    """Build a handoff, redacting accidental identifiers and adding a risk flag."""

    if execution_mode not in MODES:
        raise ValueError(f"invalid execution_mode: {execution_mode}")
    if execution_mode == "direct_call" and not handoff_summary:
        raise ValueError("direct_call still requires a handoff_summary for auditability")
    if source_skill not in SKILLS:
        raise ValueError(f"invalid source_skill: {source_skill}")
    if target_skill not in TARGETS:
        raise ValueError(f"invalid target_skill: {target_skill}")
    if source_skill == target_skill:
        raise ValueError("source_skill and target_skill must differ")
    if jurisdiction not in JURISDICTIONS:
        raise ValueError(f"invalid jurisdiction: {jurisdiction}")
    if consent_status not in CONSENT:
        raise ValueError(f"invalid consent_status: {consent_status}")

    payload: dict[str, Any] = {
        "handoff_id": handoff_id or f"HO-{case_id.removeprefix('CASE-')}",
        "case_id": case_id,
        "source_skill": source_skill,
        "target_skill": target_skill,
        "task_intent": task_intent,
        "jurisdiction": jurisdiction,
        "verified_facts": verified_facts,
        "unknown_fields": unknown_fields,
        "evidence_refs": evidence_refs,
        "consent_status": consent_status,
        "recommended_next_action": recommended_next_action,
        "human_review_required": bool(human_review_required),
        "execution_mode": execution_mode,
        "handoff_summary": handoff_summary,
        "risk_flags": list(risk_flags or []),
        "created_at": created_at or datetime.now().astimezone().isoformat(timespec="seconds"),
    }
    safe_payload, findings = sanitize_payload(payload)
    if findings and "sensitive_data_removed" not in safe_payload["risk_flags"]:
        safe_payload["risk_flags"].append("sensitive_data_removed")
    errors, _ = validate_handoff(safe_payload)
    if errors:
        raise ValueError("; ".join(errors))
    return safe_payload


def validate_handoff(
    payload: Any, known_evidence_ids: set[str] | None = None
) -> tuple[list[str], list[str]]:
    """Return (errors, warnings). Validates the contract without third-party deps."""

    errors: list[str] = []
    warnings: list[str] = []
    if not isinstance(payload, dict):
        return ["handoff must be a JSON object"], warnings

    missing = REQUIRED - set(payload)
    errors.extend(f"missing required field: {name}" for name in sorted(missing))
    extras = set(payload) - REQUIRED - {"risk_flags", "client_context_ref"}
    errors.extend(f"unexpected field: {name}" for name in sorted(extras))
    if missing:
        return errors, warnings

    for key in ("handoff_id", "case_id"):
        if not isinstance(payload.get(key), str) or not _ID_PATTERNS[key].match(
            payload[key]
        ):
            errors.append(f"{key} has an invalid format")

    if payload.get("source_skill") not in SKILLS:
        errors.append("source_skill is invalid")
    if payload.get("target_skill") not in TARGETS:
        errors.append("target_skill is invalid")
    if payload.get("source_skill") == payload.get("target_skill"):
        errors.append("source_skill and target_skill must differ")
    if payload.get("jurisdiction") not in JURISDICTIONS:
        errors.append("jurisdiction is invalid")
    if payload.get("consent_status") not in CONSENT:
        errors.append("consent_status is invalid")
    if payload.get("execution_mode") not in MODES:
        errors.append("execution_mode is invalid")
    if not isinstance(payload.get("human_review_required"), bool):
        errors.append("human_review_required must be boolean")
    if not str(payload.get("task_intent", "")).strip():
        errors.append("task_intent must be non-empty")
    if not str(payload.get("recommended_next_action", "")).strip():
        errors.append("recommended_next_action must be non-empty")
    if not str(payload.get("handoff_summary", "")).strip():
        errors.append("handoff_summary must be non-empty")
    if payload.get("execution_mode") == "manual_handoff":
        # This is the explicit "no fake call" guard.
        summary = payload.get("handoff_summary", "")
        if "未调用" not in summary and "not called" not in summary.lower():
            errors.append(
                "manual_handoff summary must explicitly state that the target skill was not called"
            )
    if payload.get("consent_status") == "withdrawn" and payload.get("target_skill") != "human-review":
        errors.append("a withdrawn consent can only be handed off to human-review")

    evidence_refs = payload.get("evidence_refs")
    if not isinstance(evidence_refs, list) or not all(
        isinstance(item, str) and _ID_PATTERNS["evidence_id"].match(item)
        for item in evidence_refs
    ):
        errors.append("evidence_refs must be a list of EV-* identifiers")
        evidence_refs = []

    facts = payload.get("verified_facts")
    if not isinstance(facts, list):
        errors.append("verified_facts must be a list")
        facts = []
    for fact in facts:
        if not isinstance(fact, dict):
            errors.append("each verified_fact must be an object")
            continue
        if set(fact) != {"claim", "evidence_id"}:
            errors.append("verified_fact must contain exactly claim and evidence_id")
            continue
        if fact["evidence_id"] not in evidence_refs:
            errors.append(
                f"verified_fact references unknown evidence_ref: {fact['evidence_id']}"
            )
        if known_evidence_ids is not None and fact["evidence_id"] not in known_evidence_ids:
            errors.append(f"evidence_id not found in evidence store: {fact['evidence_id']}")

    if not evidence_refs and facts:
        errors.append("verified facts require evidence_refs")
    if not facts and not payload.get("unknown_fields"):
        warnings.append("handoff has neither verified facts nor explicit unknown fields")
    if not isinstance(payload.get("unknown_fields"), list) or not all(
        isinstance(item, str) for item in payload.get("unknown_fields", [])
    ):
        errors.append("unknown_fields must be a list of strings")

    risk_flags = payload.get("risk_flags", [])
    if not isinstance(risk_flags, list) or any(flag not in RISK_FLAGS for flag in risk_flags):
        errors.append("risk_flags contains an invalid value")
    high_risk = {"contradictory_facts", "product_terms_unverified", "professional_review_required"}
    if high_risk & set(risk_flags) and payload.get("human_review_required") is not True:
        errors.append(
            "high-risk handoff flags require human_review_required=true"
        )

    _, findings = sanitize_payload(payload)
    if findings:
        errors.append(
            "handoff contains sensitive fields or identifier patterns; redact before sharing"
        )
    for key in ("task_intent", "recommended_next_action", "handoff_summary"):
        if scan_text(str(payload.get(key, ""))):
            errors.append(f"{key} contains a recognisable identifier")
    if isinstance(payload.get("unknown_fields"), list):
        for item in payload["unknown_fields"]:
            if scan_text(str(item)):
                errors.append("unknown_fields contains a recognisable identifier")

    try:
        datetime.fromisoformat(str(payload.get("created_at", "")).replace("Z", "+00:00"))
    except ValueError:
        errors.append("created_at must be ISO 8601")

    return errors, warnings


def to_summary(payload: dict[str, Any]) -> str:
    """Human-readable, copy-paste summary. Does not imply a successful call."""

    facts = "\n".join(
        f"- {item['claim']} [{item['evidence_id']}]"
        for item in payload.get("verified_facts", [])
    ) or "- 暂无已核实事实"
    unknown = "、".join(payload.get("unknown_fields", [])) or "无"
    lines = [
        f"交接卡 {payload.get('handoff_id', '')}（{payload.get('case_id', '')}）",
        f"从 {payload.get('source_skill')} 到 {payload.get('target_skill')}",
        f"地区：{payload.get('jurisdiction')}｜同意状态：{payload.get('consent_status')}",
        f"任务：{payload.get('task_intent')}",
        "已核实事实：",
        facts,
        f"未知字段：{unknown}",
        f"建议下一步：{payload.get('recommended_next_action')}",
        f"执行方式：{payload.get('execution_mode')}",
        "人工复核：" + ("需要" if payload.get("human_review_required") else "暂不需要"),
    ]
    if payload.get("execution_mode") == "manual_handoff":
        lines.append("注意：目标 Skill 未被自动调用；请将此摘要与 JSON 一并交接。")
    return "\n".join(lines)
