#!/usr/bin/env python3
"""Deterministic quality gate for multi-platform insurance content.

This script does not verify truth or platform policy. It checks mechanical rules
that can be reproduced: required fields, fact references, prohibited promises,
editorial length ranges, copy similarity, placeholders, and a small style list.

Usage:
    python3 scripts/content_quality.py input.json
    python3 scripts/content_quality.py input.json --format json
    cat input.json | python3 scripts/content_quality.py - --strict
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from itertools import combinations
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
COMPLIANCE = ROOT / "references" / "compliance" / "regions.json"
PLATFORM_LIMITS = {
    "moments": (30, 800),
    "short_video": (50, 600),
    "xiaohongshu": (80, 1500),
    "wechat_article": (500, 6000),
    "long_video": (800, 12000),
}
PLATFORMS = set(PLATFORM_LIMITS)
FACT_ID = re.compile(r"^EV-[A-Z0-9][A-Z0-9_-]{2,63}$")
PLACEHOLDER = re.compile(r"(\{\{.*?\}\}|<TODO>|TODO:|待填写|此处插入|lorem ipsum)", re.I)
SOFT_PHRASES = (
    "赋能",
    "闭环",
    "全方位",
    "底层逻辑",
    "在当今",
    "随着时代的发展",
    "综上所述",
    "不难发现",
    "值得注意的是",
)
DEFAULT_PROHIBITED = (
    "保证收益",
    "稳赚不赔",
    "零风险高回报",
    "肯定赔",
    "百分之百理赔",
    "保证承保",
    "保证续保成功",
    "今天不买就来不及",
    "最后机会",
    "guaranteed return",
    "risk-free high return",
    "guaranteed claim approval",
    "guaranteed underwriting",
)
DEFAULT_PRESSURE = (
    "不买就是不负责任",
    "你不买会后悔",
    "必须现在决定",
    "仅限今天",
    "错过就没有",
    "别怪我没提醒",
)


def _finding(code: str, message: str, *, platform: str | None = None) -> dict[str, str]:
    item = {"code": code, "message": message}
    if platform:
        item["platform"] = platform
    return item


def _load_patterns() -> tuple[tuple[str, ...], tuple[str, ...]]:
    try:
        config = json.loads(COMPLIANCE.read_text(encoding="utf-8"))
        guardrails = config.get("shared_guardrails", {})
        prohibited = tuple(guardrails.get("prohibited_claims", DEFAULT_PROHIBITED))
        pressure = tuple(guardrails.get("pressure_patterns", DEFAULT_PRESSURE))
        return prohibited, pressure
    except (OSError, json.JSONDecodeError):
        return DEFAULT_PROHIBITED, DEFAULT_PRESSURE


def _normalise(text: str) -> str:
    return re.sub(r"\s+", "", text).lower()


def _shingles(text: str, size: int = 8) -> set[str]:
    value = _normalise(text)
    if len(value) <= size:
        return {value} if value else set()
    return {value[index : index + size] for index in range(len(value) - size + 1)}


def _jaccard(left: str, right: str) -> float:
    a, b = _shingles(left), _shingles(right)
    if not a and not b:
        return 0.0
    return round(len(a & b) / len(a | b), 4)


def _extract_numbers(text: str) -> set[str]:
    # Keep units adjacent to the digits, which preserves "3%" vs "3年".
    return set(re.findall(r"\d+(?:\.\d+)?(?:%|％|元|万|年|岁|个月|天)?", text))


def evaluate_content(payload: Any) -> dict[str, Any]:
    """Return a JSON-serialisable report. Never raises for malformed content."""

    errors: list[dict[str, str]] = []
    warnings: list[dict[str, str]] = []
    metrics: dict[str, Any] = {}

    if not isinstance(payload, dict):
        return {
            "status": "fail",
            "errors": [_finding("invalid_input", "Input must be a JSON object.")],
            "warnings": [],
            "metrics": {},
            "limits": "Deterministic checks only; no truth or platform-policy validation.",
        }

    if payload.get("jurisdiction") not in {"CN_MAINLAND", "HK", "GENERAL", "UNKNOWN"}:
        errors.append(_finding("invalid_jurisdiction", "jurisdiction must be a supported region tag."))

    facts = payload.get("source_facts")
    fact_map: dict[str, dict[str, Any]] = {}
    if not isinstance(facts, list) or not facts:
        errors.append(_finding("missing_source_facts", "Provide at least one source fact before writing."))
        facts = []
    for index, fact in enumerate(facts):
        if not isinstance(fact, dict):
            errors.append(_finding("invalid_fact", f"source_facts[{index}] must be an object."))
            continue
        fact_id = str(fact.get("fact_id", ""))
        if not FACT_ID.match(fact_id):
            errors.append(_finding("invalid_fact_id", f"source_facts[{index}] needs an EV-* fact_id."))
            continue
        if fact_id in fact_map:
            errors.append(_finding("duplicate_fact_id", f"Duplicate fact id: {fact_id}."))
        if not str(fact.get("statement", "")).strip():
            errors.append(_finding("empty_fact", f"Fact {fact_id} has no statement."))
        if not str(fact.get("source_ref", "")).strip():
            errors.append(_finding("fact_missing_source", f"Fact {fact_id} has no source_ref."))
        if not str(fact.get("as_of", "")).strip():
            warnings.append(_finding("fact_missing_date", f"Fact {fact_id} has no as_of date."))
        if fact.get("verified") is not True:
            warnings.append(
                _finding(
                    "unverified_fact",
                    f"Fact {fact_id} is not marked verified; label it as unverified or assumption.",
                )
            )
        fact_map[fact_id] = fact

    platforms = payload.get("platforms")
    if not isinstance(platforms, dict) or not platforms:
        errors.append(_finding("missing_platforms", "Provide at least one platform version."))
        platforms = {}

    unknown_platforms = set(platforms) - PLATFORMS
    for name in sorted(unknown_platforms):
        errors.append(_finding("unknown_platform", f"Unsupported platform: {name}."))

    prohibited, pressure = _load_patterns()
    bodies: dict[str, str] = {}
    all_numbers: set[str] = set()
    for name, draft in platforms.items():
        if name not in PLATFORMS:
            continue
        if not isinstance(draft, dict):
            errors.append(_finding("invalid_platform", "Platform draft must be an object.", platform=name))
            continue
        title = str(draft.get("title", "")).strip()
        body = str(draft.get("body", "")).strip()
        cta = str(draft.get("cta", "")).strip()
        refs = draft.get("fact_refs")
        if not title:
            errors.append(_finding("missing_title", "Missing title/opening.", platform=name))
        if len(body) < 20:
            errors.append(_finding("body_too_short", "Body is too short to convey the idea.", platform=name))
        if not cta:
            warnings.append(
                _finding("missing_cta", "No low-pressure next step; add a non-coercive CTA.", platform=name)
            )
        if not isinstance(refs, list) or not refs:
            errors.append(_finding("missing_fact_refs", "Cite at least one source fact.", platform=name))
            refs = []
        for ref in refs:
            if ref not in fact_map:
                errors.append(
                    _finding("unknown_fact_ref", f"Fact reference does not exist: {ref}.", platform=name)
                )

        combined = "\n".join((title, body, cta))
        for phrase in prohibited:
            if phrase.lower() in combined.lower():
                errors.append(
                    _finding("prohibited_claim", f"Remove prohibited promise: {phrase}.", platform=name)
                )
        for phrase in pressure:
            if phrase in combined:
                errors.append(
                    _finding("pressure_language", f"Remove coercive language: {phrase}.", platform=name)
                )
        if PLACEHOLDER.search(combined):
            errors.append(_finding("placeholder", "Replace unresolved placeholder text.", platform=name))
        for phrase in SOFT_PHRASES:
            if phrase in combined:
                warnings.append(
                    _finding("vague_language", f"Consider replacing vague phrase: {phrase}.", platform=name)
                )

        limit = PLATFORM_LIMITS[name]
        if not (limit[0] <= len(body) <= limit[1]):
            warnings.append(
                _finding(
                    "editorial_length",
                    f"Length {len(body)} is outside the editorial range {limit[0]}-{limit[1]} for this platform.",
                    platform=name,
                )
            )
        bodies[name] = body
        all_numbers |= _extract_numbers(combined)

    # Numbers in drafts should have a corresponding number in the fact ledger or
    # be recognisable audience/planning numbers. This is a warning, not truth.
    fact_text = " ".join(str(fact.get("statement", "")) for fact in fact_map.values())
    fact_numbers = _extract_numbers(fact_text)
    unsupported = sorted(number for number in all_numbers if number not in fact_numbers)
    if unsupported:
        warnings.append(
            _finding(
                "numbers_need_review",
                "Numbers not found in the fact ledger (verify or mark as illustrative): "
                + ", ".join(unsupported[:12]),
            )
        )

    similarities: dict[str, float] = {}
    for left, right in combinations(sorted(bodies), 2):
        score = _jaccard(bodies[left], bodies[right])
        similarities[f"{left}|{right}"] = score
        if score >= 0.90:
            errors.append(
                _finding(
                    "platforms_too_similar",
                    f"Copy similarity {score:.2f} is too high; rewrite for the platform instead of trimming.",
                )
            )
        elif score >= 0.75:
            warnings.append(
                _finding(
                    "platforms_similar",
                    f"Copy similarity {score:.2f} is high; differentiate the opening and structure.",
                )
            )

    if len(bodies) < 2:
        warnings.append(
            _finding("single_platform", "Only one platform supplied; verify this is intentional.")
        )

    if len(fact_map) and bodies:
        used = {
            ref
            for draft in platforms.values()
            if isinstance(draft, dict)
            for ref in (draft.get("fact_refs") or [])
        }
        unused = sorted(set(fact_map) - used)
        if unused:
            warnings.append(
                _finding("unused_facts", "Facts supplied but unused: " + ", ".join(unused))
            )

    metrics["pairwise_similarity"] = similarities
    metrics["body_lengths"] = {name: len(value) for name, value in bodies.items()}
    metrics["fact_refs"] = {
        name: list(draft.get("fact_refs") or [])
        for name, draft in platforms.items()
        if isinstance(draft, dict)
    }

    status = "fail" if errors else ("warn" if warnings else "pass")
    report: dict[str, Any] = {
        "task_id": payload.get("task_id"),
        "case_id": payload.get("case_id"),
        "status": status,
        "platforms_checked": sorted(bodies),
        "errors": errors,
        "warnings": warnings,
        "metrics": metrics,
        "limits": (
            "Deterministic checks only. Does not verify truth, product terms, platform policy, "
            "image rights, or customer consent. Human review remains required."
        ),
    }
    return report


def render_text(report: dict[str, Any]) -> str:
    lines = [f"status: {report['status']}"]
    for error in report.get("errors", []):
        lines.append(f"ERROR [{error['code']}] {error['message']}")
    for warning in report.get("warnings", []):
        lines.append(f"WARN  [{warning['code']}] {warning['message']}")
    lines.append(f"platforms: {', '.join(report.get('platforms_checked', [])) or 'none'}")
    lines.append(report.get("limits", ""))
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", help="Path to a JSON input file, or - for stdin.")
    parser.add_argument("--format", choices=("json", "text"), default="json")
    parser.add_argument("--strict", action="store_true", help="Treat warnings as failure.")
    args = parser.parse_args(argv)

    try:
        if args.input == "-":
            payload = json.load(sys.stdin)
        else:
            payload = json.loads(Path(args.input).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"error: cannot read JSON input: {exc}", file=sys.stderr)
        return 2

    report = evaluate_content(payload)
    if args.format == "json":
        print(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True))
    else:
        print(render_text(report))
    if report["status"] == "fail":
        return 1
    if args.strict and report["status"] == "warn":
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
