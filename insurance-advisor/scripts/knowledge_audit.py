#!/usr/bin/env python3
"""Audit an insurance knowledge base against an L0-L5 maturity model.

L0 raw -> L1 source identified -> L2 structured -> L3 verified -> L4 retrieval
tested -> L5 maintained. This is an original maturity model for this project, not
a copy of any upstream rubric.

Usage:
    python3 scripts/knowledge_audit.py input.json --format json
    python3 scripts/knowledge_audit.py input.json --format markdown
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from pathlib import Path
from typing import Any

VALID_JURISDICTIONS = {"CN_MAINLAND", "HK", "GENERAL", "UNKNOWN"}
VALID_SOURCE_TYPES = {
    "official_source",
    "policy_document",
    "product_brochure",
    "internal_sop",
    "verified_knowledge_base",
    "model_generated",
}


def _err(field: str, message: str) -> dict[str, str]:
    return {"field": field, "message": message}


def _date(value: Any) -> date | None:
    if isinstance(value, str):
        try:
            return date.fromisoformat(value)
        except ValueError:
            return None
    return None


def validate_input(payload: Any) -> list[dict[str, str]]:
    errors: list[dict[str, str]] = []
    if not isinstance(payload, dict):
        return [_err("$", "Input must be a JSON object.")]
    if not isinstance(payload.get("collection"), str) or not payload["collection"].strip():
        errors.append(_err("collection", "Provide a collection name."))
    if _date(payload.get("as_of")) is None:
        errors.append(_err("as_of", "Provide an ISO date."))
    entries = payload.get("entries")
    if not isinstance(entries, list) or not entries:
        errors.append(_err("entries", "Provide at least one entry."))
        return errors
    ids: set[str] = set()
    for index, entry in enumerate(entries):
        prefix = f"entries[{index}]"
        if not isinstance(entry, dict):
            errors.append(_err(prefix, "Must be an object."))
            continue
        eid = entry.get("id")
        if not isinstance(eid, str) or not eid.strip():
            errors.append(_err(f"{prefix}.id", "Must be non-empty."))
        elif eid in ids:
            errors.append(_err(f"{prefix}.id", "Must be unique."))
        else:
            ids.add(eid)
        if not isinstance(entry.get("title"), str) or not entry["title"].strip():
            errors.append(_err(f"{prefix}.title", "Must be non-empty."))
        if entry.get("source_type") not in VALID_SOURCE_TYPES:
            errors.append(_err(f"{prefix}.source_type", "Unsupported source type."))
        if entry.get("jurisdiction") not in VALID_JURISDICTIONS:
            errors.append(_err(f"{prefix}.jurisdiction", "Unsupported jurisdiction."))
        if not isinstance(entry.get("claims", []), list):
            errors.append(_err(f"{prefix}.claims", "Must be a list."))
        if not isinstance(entry.get("tags", []), list):
            errors.append(_err(f"{prefix}.tags", "Must be a list."))
        if not isinstance(entry.get("structured"), bool):
            errors.append(_err(f"{prefix}.structured", "Must be boolean."))
        if not isinstance(entry.get("retrievable"), bool):
            errors.append(_err(f"{prefix}.retrievable", "Must be boolean."))
        if entry.get("review_due") is not None and _date(entry["review_due"]) is None:
            errors.append(_err(f"{prefix}.review_due", "Must be an ISO date or null."))
    tests = payload.get("retrieval_tests", [])
    if not isinstance(tests, list):
        errors.append(_err("retrieval_tests", "Must be a list."))
    else:
        for index, test in enumerate(tests):
            if not isinstance(test, dict) or not isinstance(test.get("passed"), bool):
                errors.append(_err(f"retrieval_tests[{index}]", "Must contain a boolean passed field."))
    return errors


def audit(payload: Any) -> dict[str, Any]:
    errors = validate_input(payload)
    if errors:
        return {"status": "error", "errors": errors}
    assert isinstance(payload, dict)
    as_of = date.fromisoformat(payload["as_of"])
    entry_results = []
    minimum_entry_level = 5

    for entry in payload["entries"]:
        level, gaps = _entry_level(entry, as_of)
        minimum_entry_level = min(minimum_entry_level, level)
        entry_results.append(
            {
                "id": entry["id"],
                "title": entry["title"],
                "level": level,
                "level_name": _level_name(level),
                "gaps": gaps,
                "overdue": bool(entry.get("review_due") and _date(entry["review_due"]) < as_of),
            }
        )

    tests = payload.get("retrieval_tests", [])
    tests_passed = bool(tests) and all(test["passed"] for test in tests)
    collection_level = minimum_entry_level
    all_retrievable = all(entry.get("retrievable") for entry in payload["entries"])
    if minimum_entry_level >= 3 and all_retrievable and tests_passed:
        collection_level = 4
    has_maintenance = bool(payload.get("owner")) and bool(payload.get("review_cycle_days"))
    entries_maintained = all(
        bool(entry.get("owner")) and bool(entry.get("review_due")) for entry in payload["entries"]
    )
    overdue = [item["id"] for item in entry_results if item["overdue"]]
    if collection_level >= 4 and has_maintenance and entries_maintained and not overdue:
        collection_level = 5

    warnings: list[str] = []
    if not tests:
        warnings.append("No retrieval tests supplied; the collection cannot reach L4.")
    elif not tests_passed:
        warnings.append("At least one retrieval test failed; the collection cannot reach L4.")
    if not has_maintenance:
        warnings.append("Owner and review_cycle_days are required for L5 maintenance.")
    if not entries_maintained:
        warnings.append("Every entry needs an owner and review_due date for L5 maintenance.")
    if overdue:
        warnings.append("Overdue review items: " + ", ".join(overdue))
    if any(item["level"] < 3 for item in entry_results):
        warnings.append("At least one entry is below L3 and must not be used as a verified professional source.")
    if any(entry.get("source_type") == "model_generated" for entry in payload["entries"]):
        warnings.append("Model-generated material is present; it must not be treated as a verified fact.")

    return {
        "schema_version": "1.0.0",
        "collection": payload["collection"],
        "as_of": as_of.isoformat(),
        "level": collection_level,
        "level_name": _level_name(collection_level),
        "entry_results": entry_results,
        "retrieval": {
            "tests": len(tests),
            "passed": sum(1 for test in tests if test["passed"]),
            "all_passed": tests_passed,
        },
        "maintenance": {
            "owner": payload.get("owner"),
            "review_cycle_days": payload.get("review_cycle_days"),
            "overdue_entries": overdue,
        },
        "warnings": warnings,
        "levels": {
            "L0": "Raw material; no reliable source identity.",
            "L1": "Source identified with date/version and jurisdiction.",
            "L2": "Structured, tagged, and retrievable at the section level.",
            "L3": "Claims verified against the source; conflicts handled; no unverified model claims.",
            "L4": "Retrieval tests pass and answers can cite their source.",
            "L5": "Owned, scheduled for review, and maintained without overdue entries.",
        },
        "limits": [
            "This audit checks metadata completeness, not substantive truth.",
            "A human must verify every claim against the cited source.",
            "L3+ material must retain version/date and applicable jurisdiction.",
        ],
    }


def _entry_level(entry: dict[str, Any], as_of: date) -> tuple[int, list[str]]:
    gaps: list[str] = []
    source_ref = entry.get("source_ref")
    source_version = entry.get("source_version")
    source_date = _date(entry.get("source_date"))
    owner = entry.get("owner")
    if not source_ref or not source_date or not source_version:
        gaps.append("Missing source_ref, source_date, or source_version (L1).")
        return 0, gaps
    level = 1
    if not entry.get("structured"):
        gaps.append("Entry is not structured (L2).")
        return level, gaps
    claims = entry.get("claims", [])
    if not claims:
        gaps.append("No claims defined; cannot reach L2/L3.")
        return level, gaps
    level = 2
    for claim in claims:
        if not isinstance(claim, dict):
            gaps.append("Claim is not an object.")
            return level, gaps
        if not claim.get("verified"):
            gaps.append(f"Claim not verified: {claim.get('text', '')[:80]}")
        if not claim.get("location"):
            gaps.append(f"Claim missing source location: {claim.get('text', '')[:80]}")
    if entry.get("conflicts"):
        gaps.append("Open conflicts prevent L3.")
    if any(not claim.get("verified") for claim in claims) or entry.get("conflicts"):
        return level, gaps
    level = 3
    if not entry.get("retrievable"):
        gaps.append("Not marked retrievable (L4 requires retrieval).")
    if not owner:
        gaps.append("No owner (L5 requires maintenance ownership).")
    if not entry.get("review_due"):
        gaps.append("No review_due (L5 requires review scheduling).")
    if level == 3 and entry.get("review_due") and _date(entry["review_due"]) < as_of:
        gaps.append("Review is overdue.")
    return level, gaps


def _level_name(level: int) -> str:
    return {
        0: "L0 原始资料",
        1: "L1 来源可识别",
        2: "L2 结构化",
        3: "L3 已核实",
        4: "L4 可检索可引用",
        5: "L5 可维护",
    }[level]


def render_markdown(result: dict[str, Any]) -> str:
    if result.get("status") == "error":
        return "\n".join(f"ERROR [{e['field']}] {e['message']}" for e in result["errors"])
    lines = [
        "# 知识库成熟度审计",
        "",
        f"**集合**：{result['collection']} ｜ **基准日**：{result['as_of']} ｜ "
        f"**成熟度**：{result['level_name']}",
        "",
        "## 条目",
        "",
        "| ID | 标题 | 等级 | 过期 | 缺口 |",
        "|---|---|---|---|---|",
    ]
    for item in result["entry_results"]:
        gaps = "；".join(item["gaps"]) or "无"
        lines.append(
            f"| {item['id']} | {item['title']} | {item['level_name']} | "
            f"{'是' if item['overdue'] else '否'} | {gaps} |"
        )
    lines.extend(["", "## 检索测试", ""])
    lines.append(
        f"- 测试数：{result['retrieval']['tests']}；通过：{result['retrieval']['passed']}；"
        f"全部通过：{'是' if result['retrieval']['all_passed'] else '否'}"
    )
    lines.extend(["", "## 维护", ""])
    lines.append(f"- 负责人：{result['maintenance']['owner'] or '未指定'}")
    lines.append(f"- 复核周期：{result['maintenance']['review_cycle_days'] or '未指定'} 天")
    if result["warnings"]:
        lines.extend(["", "## 警告", ""])
        for warning in result["warnings"]:
            lines.append(f"- {warning}")
    lines.extend(["", "## 限制", ""])
    for limit in result["limits"]:
        lines.append(f"- {limit}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", help="Path to JSON input, or - for stdin.")
    parser.add_argument("--format", choices=("json", "markdown"), default="json")
    args = parser.parse_args(argv)
    try:
        if args.input == "-":
            payload = json.load(sys.stdin)
        else:
            payload = json.loads(Path(args.input).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"error: cannot read JSON input: {exc}", file=sys.stderr)
        return 2
    result = audit(payload)
    if result.get("status") == "error":
        if args.format == "markdown":
            print(render_markdown(result))
        else:
            print(json.dumps(result, ensure_ascii=False, indent=2))
        return 2
    if args.format == "markdown":
        print(render_markdown(result))
    else:
        print(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
