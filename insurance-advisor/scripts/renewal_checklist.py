#!/usr/bin/env python3
"""Deterministic renewal / payment reminder checklist.

This script schedules service reminders from explicit dates. It does not verify
renewal eligibility, premium, underwriting, or coverage continuation.

Usage:
    python3 scripts/renewal_checklist.py input.json --format json
    python3 scripts/renewal_checklist.py input.json --format markdown
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import date, timedelta
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIR / "_lib"))

from insurance_skills.privacy import scan_text  # noqa: E402

VALID_JURISDICTIONS = {"CN_MAINLAND", "HK", "GENERAL", "UNKNOWN"}
VALID_CONSENT = {"explicit", "inferred_limited", "not_provided", "withdrawn"}
CHECK_ITEMS = {
    "renewal_clause": "合同中的续保/续期条款（是否保证续保、是否需核保）",
    "premium_notice": "本期保费金额与费率变化通知",
    "payment_channel": "扣款账户或缴费渠道是否仍有效",
    "coverage_continuity": "保障期间、等待期与责任是否连续",
    "contact_consent": "客户同意接收提醒的方式与频率",
    "privacy": "提醒内容不含保单号、证件号、健康信息",
    "grace_terms": "宽限期/中止/复效条款",
}


def _err(field: str, message: str) -> dict[str, str]:
    return {"field": field, "message": message}


def _parse_date(value: Any, field: str) -> tuple[date | None, dict[str, str] | None]:
    if not isinstance(value, str):
        return None, _err(field, "Must be an ISO date (YYYY-MM-DD).")
    try:
        return date.fromisoformat(value), None
    except ValueError:
        return None, _err(field, "Must be an ISO date (YYYY-MM-DD).")


def validate_input(payload: Any) -> list[dict[str, str]]:
    errors: list[dict[str, str]] = []
    if not isinstance(payload, dict):
        return [_err("$", "Input must be a JSON object.")]
    if payload.get("jurisdiction") not in VALID_JURISDICTIONS:
        errors.append(_err("jurisdiction", "Must be CN_MAINLAND, HK, GENERAL, or UNKNOWN."))
    if payload.get("contact_consent") not in VALID_CONSENT:
        errors.append(_err("contact_consent", "Unsupported consent status."))
    for field in ("as_of", "renewal_date", "payment_date"):
        _, error = _parse_date(payload.get(field), field)
        if error:
            errors.append(error)
    for field in ("notice_lead_days", "grace_period_days"):
        value = payload.get(field, 0)
        if not isinstance(value, int) or isinstance(value, bool) or not 0 <= value <= 365:
            errors.append(_err(field, "Must be an integer 0-365."))
    if not isinstance(payload.get("policy_label", ""), str) or not payload.get("policy_label", "").strip():
        errors.append(_err("policy_label", "Provide a pseudonymous label, never a real policy number."))
    for field in ("renewal_terms_provided", "premium_change_notice"):
        if not isinstance(payload.get(field), bool):
            errors.append(_err(field, "Must be boolean."))
    if not isinstance(payload.get("documents_verified", []), list):
        errors.append(_err("documents_verified", "Must be a list of verified check keys."))
    if not isinstance(payload.get("unknowns", []), list):
        errors.append(_err("unknowns", "Must be a list."))
    for key, value in payload.items():
        if isinstance(value, str) and scan_text(value):
            errors.append(_err(key, "Contains a recognisable personal identifier; remove it."))
    return errors


def build_checklist(payload: Any) -> dict[str, Any]:
    errors = validate_input(payload)
    if errors:
        return {"status": "error", "errors": errors}
    assert isinstance(payload, dict)

    as_of = date.fromisoformat(payload["as_of"])
    renewal = date.fromisoformat(payload["renewal_date"])
    payment = date.fromisoformat(payload["payment_date"])
    notice_lead = payload["notice_lead_days"]
    grace_days = payload["grace_period_days"]
    grace_deadline = payment + timedelta(days=grace_days)
    notice_date = renewal - timedelta(days=notice_lead)

    milestones = [
        _milestone("first_reminder", notice_date, as_of, "首次服务提醒（按配置提前天数）"),
        _milestone("payment_due", payment, as_of, "缴费日"),
        _milestone("renewal_date", renewal, as_of, "续期日/保障周年日"),
        _milestone("grace_deadline", grace_deadline, as_of, "宽限期截止（按缴费日推算）"),
    ]

    verified = set(payload.get("documents_verified", []))
    checks: list[dict[str, str]] = []
    for key, label in CHECK_ITEMS.items():
        if key in verified:
            status = "verified"
        else:
            status = "pending"
        checks.append({"key": key, "item": label, "status": status})

    risks: list[str] = []
    if not payload["renewal_terms_provided"]:
        risks.append("renewal_terms_unverified")
    if not payload["premium_change_notice"]:
        risks.append("premium_and_rate_change_unverified")
    if payload["contact_consent"] != "explicit":
        risks.append("contact_consent_limited")
    if not payload["documents_verified"]:
        risks.append("documents_not_verified")
    if payment > renewal:
        risks.append("payment_after_renewal_date")
    if as_of > grace_deadline:
        risks.append("all_dates_passed")
    if payload.get("channel") not in {"text", "call", "in_person", "email", None, ""}:
        risks.append("unverified_channel")

    communication = _communication(payload)
    status = "needs_review" if risks else "completed"
    if payload["contact_consent"] == "withdrawn":
        status = "stopped"

    result = {
        "schema_version": "1.0.0",
        "case_id": payload.get("case_id"),
        "jurisdiction": payload["jurisdiction"],
        "policy_label": payload["policy_label"],
        "policy_type": payload.get("policy_type", "unknown"),
        "as_of": as_of.isoformat(),
        "currency": payload.get("currency", "UNSPECIFIED"),
        "milestones": milestones,
        "checks": checks,
        "risks": risks,
        "communication_drafts": communication,
        "summary": {
            "renewal_date": renewal.isoformat(),
            "payment_date": payment.isoformat(),
            "grace_deadline": grace_deadline.isoformat(),
            "days_until_renewal": (renewal - as_of).days,
            "days_until_payment": (payment - as_of).days,
            "status": status,
        },
        "disclaimer": (
            "This checklist only arranges reminders and document checks. It does not confirm "
            "renewal, premium, underwriting, coverage continuation, or payment. Verify the current "
            "contract, insurer notice, and applicable rules before communicating or acting."
        ),
        "limits": [
            "Grace deadline is computed from the payment date because contract terms were not supplied to the script.",
            "No policy number, identity number, health record, or payment credential is needed or accepted.",
            "Contact must respect the recorded consent and any opt-out request.",
        ],
    }
    return result


def _milestone(key: str, value: date, as_of: date, label: str) -> dict[str, Any]:
    delta = (value - as_of).days
    if delta < 0:
        state = "past"
    elif delta == 0:
        state = "today"
    else:
        state = "upcoming"
    return {
        "key": key,
        "label": label,
        "date": value.isoformat(),
        "days_from_as_of": delta,
        "state": state,
    }


def _communication(payload: dict[str, Any]) -> dict[str, str]:
    if payload.get("contact_consent") == "withdrawn":
        return {
            "reminder": "客户已要求停止联系。不要发送提醒；仅在客户主动联系时按服务流程处理。",
            "payment": "不发送。",
            "completion": "记录退出请求，不再主动跟进。",
        }
    if payload.get("contact_consent") != "explicit":
        return {
            "reminder": "尚未确认客户同意主动提醒。先确认偏好与允许的联系方式；不要推送营销内容。",
            "payment": "如客户主动询问，可提供缴费日期与官方渠道；不索要账号或验证码。",
            "completion": "记录同意状态；未获同意前不主动发送。",
        }
    return {
        "reminder": (
            "提醒：你的保单服务节点临近。为避免遗漏，请核对本期缴费日期、缴费渠道和保障期间。"
            "具体续保条件、保费是否变化及保障是否延续，以合同和保险公司书面通知为准；"
            "本提醒不构成续保承诺。"
        ),
        "payment": (
            "如你已完成缴费，请通过保险公司官方渠道确认到账；不要向任何人提供密码、验证码或完整银行卡信息。"
        ),
        "completion": (
            "服务记录：已发送提醒，待客户确认缴费/续保结果；不将“已提醒”记录为“已续保”。"
        ),
    }


def render_markdown(result: dict[str, Any]) -> str:
    if result.get("status") == "error":
        return "\n".join(f"ERROR [{e['field']}] {e['message']}" for e in result["errors"])
    lines = [
        "# 续保与缴费提醒清单",
        "",
        f"**案例**：{result.get('case_id') or '未提供'} ｜ **标签**：{result['policy_label']} ｜ "
        f"**地区**：{result['jurisdiction']} ｜ **基准日**：{result['as_of']}",
        "",
        "## 时间线",
        "",
        "| 节点 | 日期 | 距基准日 | 状态 |",
        "|---|---:|---:|---|",
    ]
    labels = {
        "past": "已过/需立即处理",
        "today": "今天",
        "upcoming": "未到",
    }
    for item in result["milestones"]:
        lines.append(
            f"| {item['label']} | {item['date']} | {item['days_from_as_of']} 天 | {labels[item['state']]} |"
        )
    lines.extend(["", "## 核对清单", ""])
    for item in result["checks"]:
        mark = "x" if item["status"] == "verified" else " "
        lines.append(f"- [{mark}] {item['item']}")
    if result["risks"]:
        lines.extend(["", "## 风险与未确认", ""])
        for item in result["risks"]:
            lines.append(f"- {item}")
    lines.extend(["", "## 客户沟通草稿（发送前人工核对）", ""])
    lines.append("**首次提醒**")
    lines.append("")
    lines.append(result["communication_drafts"]["reminder"])
    lines.append("")
    lines.append("**缴费确认**")
    lines.append("")
    lines.append(result["communication_drafts"]["payment"])
    lines.extend(["", "## 重要说明", ""])
    lines.append(result["disclaimer"])
    for item in result["limits"]:
        lines.append(f"- {item}")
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
    result = build_checklist(payload)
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
