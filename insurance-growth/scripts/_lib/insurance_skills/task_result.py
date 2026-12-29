"""Task result helpers shared by the three skills."""

from __future__ import annotations

from datetime import datetime
from typing import Any

STATUSES = {"completed", "needs_input", "needs_review", "refused", "failed"}
SKILLS = {"insurance-growth", "insurance-sales", "insurance-advisor"}


def build_task_result(
    *,
    task_id: str,
    case_id: str,
    skill: str,
    status: str,
    jurisdiction: str,
    summary: str,
    facts: list[dict[str, str]] | None = None,
    inferences: list[dict[str, str]] | None = None,
    missing_inputs: list[str] | None = None,
    assumptions: list[str] | None = None,
    risks: list[str] | None = None,
    recommended_actions: list[dict[str, str]] | None = None,
    quality_checks: list[dict[str, str]] | None = None,
    human_review_required: bool = False,
    compliance_flags: list[str] | None = None,
    handoff_ref: str | None = None,
    generated_at: str | None = None,
) -> dict[str, Any]:
    if status not in STATUSES:
        raise ValueError(f"invalid status: {status}")
    if skill not in SKILLS:
        raise ValueError(f"invalid skill: {skill}")
    if status == "completed" and missing_inputs:
        raise ValueError("a completed result cannot have unresolved missing inputs")
    return {
        "task_id": task_id,
        "case_id": case_id,
        "skill": skill,
        "status": status,
        "jurisdiction": jurisdiction,
        "summary": summary,
        "facts": facts or [],
        "inferences": inferences or [],
        "missing_inputs": missing_inputs or [],
        "assumptions": assumptions or [],
        "risks": risks or [],
        "recommended_actions": recommended_actions
        or [{"action": "Review the result with a human advisor.", "owner": "human_reviewer", "priority": "next"}],
        "quality_checks": quality_checks or [],
        "handoff_ref": handoff_ref,
        "compliance_flags": compliance_flags or [],
        "human_review_required": bool(human_review_required),
        "generated_at": generated_at or datetime.now().astimezone().isoformat(timespec="seconds"),
    }
