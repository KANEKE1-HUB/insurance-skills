#!/usr/bin/env python3
"""Transparent weighted decision matrix for business decisions.

The weights belong to the decision-maker. The output is not an automatic decision
and cannot incorporate fortune-telling, protected traits, or unverifiable claims.

Usage:
    python3 scripts/decision_matrix.py input.json --format json
    python3 scripts/decision_matrix.py input.json --format markdown
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

VALID_DIRECTIONS = {"higher_is_better", "lower_is_better"}


def _err(field: str, message: str) -> dict[str, str]:
    return {"field": field, "message": message}


def validate_input(payload: Any) -> list[dict[str, str]]:
    errors: list[dict[str, str]] = []
    if not isinstance(payload, dict):
        return [_err("$", "Input must be a JSON object.")]
    if not isinstance(payload.get("decision"), str) or not payload["decision"].strip():
        errors.append(_err("decision", "Describe the decision."))
    criteria = payload.get("criteria")
    options = payload.get("options")
    if not isinstance(criteria, list) or len(criteria) < 2:
        errors.append(_err("criteria", "Provide at least two criteria."))
        criteria = []
    if not isinstance(options, list) or len(options) < 2:
        errors.append(_err("options", "Provide at least two options."))
        options = []

    criterion_ids: set[str] = set()
    for index, criterion in enumerate(criteria):
        prefix = f"criteria[{index}]"
        if not isinstance(criterion, dict):
            errors.append(_err(prefix, "Must be an object."))
            continue
        cid = criterion.get("id")
        if not isinstance(cid, str) or not cid.strip():
            errors.append(_err(f"{prefix}.id", "Must be non-empty."))
        elif cid in criterion_ids:
            errors.append(_err(f"{prefix}.id", "Must be unique."))
        else:
            criterion_ids.add(cid)
        if not isinstance(criterion.get("label"), str) or not criterion["label"].strip():
            errors.append(_err(f"{prefix}.label", "Must be non-empty."))
        weight = criterion.get("weight")
        if not isinstance(weight, (int, float)) or isinstance(weight, bool) or weight <= 0:
            errors.append(_err(f"{prefix}.weight", "Must be a positive number."))
        if criterion.get("direction") not in VALID_DIRECTIONS:
            errors.append(_err(f"{prefix}.direction", "Must be higher_is_better or lower_is_better."))
        if not isinstance(criterion.get("verifiable_metric"), str) or not criterion[
            "verifiable_metric"
        ].strip():
            errors.append(_err(f"{prefix}.verifiable_metric", "State how this will be measured."))

    option_ids: set[str] = set()
    for index, option in enumerate(options):
        prefix = f"options[{index}]"
        if not isinstance(option, dict):
            errors.append(_err(prefix, "Must be an object."))
            continue
        oid = option.get("id")
        if not isinstance(oid, str) or not oid.strip():
            errors.append(_err(f"{prefix}.id", "Must be non-empty."))
        elif oid in option_ids:
            errors.append(_err(f"{prefix}.id", "Must be unique."))
        else:
            option_ids.add(oid)
        if not isinstance(option.get("label"), str) or not option["label"].strip():
            errors.append(_err(f"{prefix}.label", "Must be non-empty."))
        scores = option.get("scores")
        if not isinstance(scores, dict):
            errors.append(_err(f"{prefix}.scores", "Must be an object keyed by criterion id."))
            continue
        if set(scores) != criterion_ids:
            errors.append(_err(f"{prefix}.scores", "Must score every criterion exactly once."))
        for key, value in scores.items():
            if not isinstance(value, (int, float)) or isinstance(value, bool):
                errors.append(_err(f"{prefix}.scores.{key}", "Must be numeric."))
        constraints = option.get("constraint_violations", [])
        if not isinstance(constraints, list):
            errors.append(_err(f"{prefix}.constraint_violations", "Must be a list."))

    if not isinstance(payload.get("weights_confirmed"), bool):
        errors.append(_err("weights_confirmed", "Must be boolean; true only if the decision-maker confirmed weights."))
    return errors


def calculate(payload: Any) -> dict[str, Any]:
    errors = validate_input(payload)
    if errors:
        return {"status": "error", "errors": errors}
    assert isinstance(payload, dict)
    criteria = payload["criteria"]
    options = payload["options"]
    weights = {criterion["id"]: float(criterion["weight"]) for criterion in criteria}
    total_weight = sum(weights.values())

    normalized: dict[str, dict[str, float]] = {}
    for criterion in criteria:
        values = [float(option["scores"][criterion["id"]]) for option in options]
        low, high = min(values), max(values)
        for option in options:
            score = float(option["scores"][criterion["id"]])
            if high == low:
                norm = 0.5
            elif criterion["direction"] == "higher_is_better":
                norm = (score - low) / (high - low)
            else:
                norm = (high - score) / (high - low)
            normalized.setdefault(option["id"], {})[criterion["id"]] = round(norm, 6)

    option_results = []
    for option in options:
        weighted = sum(
            normalized[option["id"]][criterion["id"]] * weights[criterion["id"]]
            for criterion in criteria
        ) / total_weight
        equal_weight = sum(
            normalized[option["id"]][criterion["id"]] for criterion in criteria
        ) / len(criteria)
        violations = list(option.get("constraint_violations", []))
        option_results.append(
            {
                "id": option["id"],
                "label": option["label"],
                "weighted_score": round(weighted, 4),
                "equal_weight_score": round(equal_weight, 4),
                "feasible": not violations,
                "constraint_violations": violations,
                "normalized_scores": normalized[option["id"]],
                "notes": option.get("notes", ""),
            }
        )

    by_weighted = sorted(
        option_results,
        key=lambda item: (item["feasible"], item["weighted_score"]),
        reverse=True,
    )
    for rank, item in enumerate(by_weighted, start=1):
        item["rank"] = rank
    weighted_rank = {item["id"]: item["rank"] for item in by_weighted}
    equal_rank = {
        item["id"]: rank
        for rank, item in enumerate(
            sorted(option_results, key=lambda item: item["equal_weight_score"], reverse=True),
            start=1,
        )
    }
    fragile = any(weighted_rank[item["id"]] != equal_rank[item["id"]] for item in option_results)

    warnings: list[str] = []
    if not payload["weights_confirmed"]:
        warnings.append(
            "Weights were not confirmed by the decision-maker. Treat the ranking as a draft and run a sensitivity discussion."
        )
    if fragile:
        warnings.append(
            "Ranking changes under equal weights. The conclusion is sensitive to subjective weighting."
        )
    if sum(weights.values()) != 1.0:
        warnings.append("Weights do not sum to 1.0; the model normalises by total weight.")
    infeasible = [item["id"] for item in option_results if not item["feasible"]]
    if infeasible:
        warnings.append(
            "Hard constraint violations: " + ", ".join(infeasible) + ". Do not select these without an explicit exception."
        )
    if not payload.get("non_quantified"):
        warnings.append("No non-quantified factors were recorded; add them for a complete decision record.")

    return {
        "schema_version": "1.0.0",
        "decision": payload["decision"],
        "as_of": payload.get("as_of"),
        "weights_confirmed": payload["weights_confirmed"],
        "criteria": [
            {
                "id": c["id"],
                "label": c["label"],
                "weight": c["weight"],
                "direction": c["direction"],
                "verifiable_metric": c["verifiable_metric"],
            }
            for c in criteria
        ],
        "options": option_results,
        "ranking": [item["id"] for item in by_weighted],
        "fragile": fragile,
        "non_quantified": payload.get("non_quantified", []),
        "warnings": warnings,
        "decision_note": (
            "This weighted matrix organises explicit judgments. It is not a recommendation, "
            "forecast, suitability decision, or substitute for accountable human judgment."
        ),
        "limits": [
            "Scores and weights are subjective inputs; the model does not validate them.",
            "Hard constraints must be checked against real evidence, not assumed.",
            "Do not use protected traits, fortune-telling, or unverifiable predictions as criteria.",
        ],
    }


def render_markdown(result: dict[str, Any]) -> str:
    if result.get("status") == "error":
        return "\n".join(f"ERROR [{e['field']}] {e['message']}" for e in result["errors"])
    lines = [
        "# 经营决策矩阵",
        "",
        f"**决策问题**：{result['decision']}",
        f"**基准日**：{result.get('as_of') or '未提供'} ｜ **权重已确认**：{'是' if result['weights_confirmed'] else '否'}",
        "",
        "## 标准与权重",
        "",
        "| 标准 | 权重 | 方向 | 可验证指标 |",
        "|---|---:|---|---|",
    ]
    for criterion in result["criteria"]:
        direction = "越高越好" if criterion["direction"] == "higher_is_better" else "越低越好"
        lines.append(
            f"| {criterion['label']} | {criterion['weight']} | {direction} | {criterion['verifiable_metric']} |"
        )
    lines.extend(["", "## 结果", "", "| 排名 | 方案 | 加权分 | 等权分 | 硬约束 |", "|---:|---|---:|---:|---|"])
    for option in sorted(result["options"], key=lambda item: item["rank"]):
        constraint = "通过" if option["feasible"] else "违反：" + "；".join(option["constraint_violations"])
        lines.append(
            f"| {option['rank']} | {option['label']} | {option['weighted_score']:.4f} | "
            f"{option['equal_weight_score']:.4f} | {constraint} |"
        )
    if result["warnings"]:
        lines.extend(["", "## 警告", ""])
        for warning in result["warnings"]:
            lines.append(f"- {warning}")
    if result["non_quantified"]:
        lines.extend(["", "## 不可量化因素", ""])
        for item in result["non_quantified"]:
            lines.append(f"- {item}")
    lines.extend(["", "## 限制", ""])
    for item in result["limits"]:
        lines.append(f"- {item}")
    lines.append("")
    lines.append(f"> {result['decision_note']}")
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
    result = calculate(payload)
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
