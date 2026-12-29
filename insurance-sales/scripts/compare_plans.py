#!/usr/bin/env python3
"""Compare only what is verifiable in incomplete insurance plan documents.

No field is inferred. Missing clauses are marked pending. The output never
declares one plan "better" because that requires suitability and terms that the
script does not have.

Usage:
    python3 scripts/compare_plans.py input.json --format json
    python3 scripts/compare_plans.py input.json --format markdown
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

VALID_JURISDICTIONS = {"CN_MAINLAND", "HK", "GENERAL", "UNKNOWN"}
FIELDS = {
    "product_jurisdiction": "产品经营地区",
    "currency": "币种",
    "document_date": "资料日期/版本",
    "premium_term_years": "缴费期（年）",
    "premium_amount": "保费金额（口径需注明）",
    "coverage_term": "保障期间",
    "benefits": "保障责任",
    "exclusions": "除外责任",
    "waiting_period": "等待期",
    "cash_value": "现金价值/退保价值",
    "guaranteed_benefits": "保证利益说明",
    "non_guaranteed_benefits": "非保证利益说明",
    "renewal_terms": "续保条件",
}
REQUIRED_FIELDS = set(FIELDS)


def _err(field: str, message: str) -> dict[str, str]:
    return {"field": field, "message": message}


def validate_input(payload: Any) -> list[dict[str, str]]:
    errors: list[dict[str, str]] = []
    if not isinstance(payload, dict):
        return [_err("$", "Input must be a JSON object.")]
    if payload.get("jurisdiction") not in VALID_JURISDICTIONS:
        errors.append(_err("jurisdiction", "Must be CN_MAINLAND, HK, GENERAL, or UNKNOWN."))
    if not isinstance(payload.get("currency"), str) or not payload["currency"].strip():
        errors.append(_err("currency", "Provide the comparison currency."))
    plans = payload.get("plans")
    if not isinstance(plans, list) or len(plans) < 2:
        errors.append(_err("plans", "Provide at least two plans."))
        return errors
    ids: set[str] = set()
    for index, plan in enumerate(plans):
        prefix = f"plans[{index}]"
        if not isinstance(plan, dict):
            errors.append(_err(prefix, "Must be an object."))
            continue
        pid = plan.get("id")
        if not isinstance(pid, str) or not pid.strip():
            errors.append(_err(f"{prefix}.id", "Must be non-empty."))
        elif pid in ids:
            errors.append(_err(f"{prefix}.id", "Must be unique."))
        else:
            ids.add(pid)
        if not isinstance(plan.get("label"), str) or not plan["label"].strip():
            errors.append(_err(f"{prefix}.label", "Must be non-empty."))
        if not isinstance(plan.get("terms"), dict):
            errors.append(_err(f"{prefix}.terms", "Must be an object."))
        refs = plan.get("document_refs", [])
        if not isinstance(refs, list):
            errors.append(_err(f"{prefix}.document_refs", "Must be a list."))
    return errors


def _present(value: Any) -> bool:
    if value is None:
        return False
    if isinstance(value, str):
        return bool(value.strip())
    if isinstance(value, (list, dict)):
        return bool(value)
    return True


def compare(payload: Any) -> dict[str, Any]:
    errors = validate_input(payload)
    if errors:
        return {"status": "error", "errors": errors}
    assert isinstance(payload, dict)
    plans = payload["plans"]
    fields = []
    for key, label in FIELDS.items():
        values = {plan["id"]: plan["terms"].get(key) for plan in plans}
        present = {plan_id: _present(value) for plan_id, value in values.items()}
        if all(present.values()):
            status = "comparable"
            note = "All supplied plans contain this field; verify source consistency."
        elif any(present.values()):
            status = "pending"
            note = "At least one plan is missing this field; do not infer it."
        else:
            status = "pending"
            note = "No plan supplied this field."
        fields.append(
            {
                "key": key,
                "label": label,
                "values": values,
                "present": present,
                "status": status,
                "note": note,
            }
        )

    warnings: list[str] = []
    missing_refs = [plan["id"] for plan in plans if not plan.get("document_refs")]
    if missing_refs:
        warnings.append("Plans without document references: " + ", ".join(missing_refs))
    unknown_terms = [
        plan["id"]
        for plan in plans
        if set(plan["terms"]) - REQUIRED_FIELDS
    ]
    if unknown_terms:
        warnings.append(
            "Unknown term keys present (not compared): "
            + ", ".join(sorted({key for plan in plans for key in set(plan["terms"]) - REQUIRED_FIELDS}))
        )
    currencies = {
        plan["terms"].get("currency")
        for plan in plans
        if plan["terms"].get("currency")
    }
    if len(currencies) > 1:
        warnings.append("Plans appear to use different currencies; do not compare amounts without conversion and date.")
    jurisdictions = {
        plan["terms"].get("product_jurisdiction")
        for plan in plans
        if plan["terms"].get("product_jurisdiction")
    }
    if len(jurisdictions) > 1:
        warnings.append("Plans appear to come from different jurisdictions; separate the analyses.")
    if payload["jurisdiction"] == "UNKNOWN":
        warnings.append("Comparison jurisdiction is UNKNOWN; no local regulatory, tax, or product rules are applied.")

    pending = [field["label"] for field in fields if field["status"] != "comparable"]
    comparable = [field["label"] for field in fields if field["status"] == "comparable"]
    result = {
        "schema_version": "1.0.0",
        "case_id": payload.get("case_id"),
        "jurisdiction": payload["jurisdiction"],
        "currency": payload["currency"],
        "plans": [
            {"id": plan["id"], "label": plan["label"], "document_refs": plan.get("document_refs", [])}
            for plan in plans
        ],
        "fields": fields,
        "comparable_fields": comparable,
        "pending_fields": pending,
        "warnings": warnings,
        "conclusion": (
            "This output lists only supplied and missing comparison fields. It cannot establish "
            "which plan is better, suitable, or cheaper on a like-for-like basis."
        ),
        "next_steps": [
            "Obtain the complete current terms, including exclusions, waiting periods, cash value, and guaranteed/non-guaranteed illustrations.",
            "Confirm the same jurisdiction, currency, coverage period, and premium basis before comparing.",
            "Have a licensed professional review suitability and any regulated advice.",
        ],
        "limits": [
            "Missing fields are not inferred from marketing summaries.",
            "Presence of a field does not prove its accuracy; verify against the source document.",
            "No underwriting, claims, suitability, or product recommendation is provided.",
        ],
    }
    return result


def render_markdown(result: dict[str, Any]) -> str:
    if result.get("status") == "error":
        return "\n".join(f"ERROR [{e['field']}] {e['message']}" for e in result["errors"])
    plan_labels = {plan["id"]: plan["label"] for plan in result["plans"]}
    lines = [
        "# 保险计划书对比（仅限已提供资料）",
        "",
        f"**案例**：{result.get('case_id') or '未提供'} ｜ **地区**：{result['jurisdiction']} ｜ "
        f"**币种**：{result['currency']}",
        "",
        "## 可核实项",
        "",
        "| 对比项 | " + " | ".join(plan_labels.values()) + " | 状态 |",
        "|---|" + "---|" * len(plan_labels) + "---|",
    ]
    for field in result["fields"]:
        values = []
        for plan_id in plan_labels:
            value = field["values"][plan_id]
            if not field["present"][plan_id]:
                values.append("待确认")
            elif isinstance(value, list) and all(isinstance(item, dict) for item in value):
                values.append("；".join(str(item.get("name", "未命名责任")) for item in value))
            elif isinstance(value, (dict, list)):
                values.append(json.dumps(value, ensure_ascii=False))
            else:
                values.append(str(value))
        status = "可比" if field["status"] == "comparable" else "待确认"
        lines.append(f"| {field['label']} | " + " | ".join(values) + f" | {status} |")
    lines.extend(["", "## 待确认清单", ""])
    for label in result["pending_fields"]:
        lines.append(f"- {label}")
    if result["warnings"]:
        lines.extend(["", "## 警告", ""])
        for warning in result["warnings"]:
            lines.append(f"- {warning}")
    lines.extend(["", "## 结论", "", result["conclusion"], "", "## 下一步", ""])
    for step in result["next_steps"]:
        lines.append(f"1. {step}")
    lines.extend(["", "## 重要限制", ""])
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
    result = compare(payload)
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
