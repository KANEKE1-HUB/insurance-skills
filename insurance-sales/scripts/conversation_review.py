#!/usr/bin/env python3
"""Deterministic first-pass review of an insurance sales conversation.

The output is a *hypothesis* with quoted evidence, missing information, privacy
findings, and a safe draft reply. It is not a psychological assessment and does
not predict purchase.

Usage:
    python3 scripts/conversation_review.py input.json
    python3 scripts/conversation_review.py input.json --format text
    cat input.json | python3 scripts/conversation_review.py -
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIR / "_lib"))

from insurance_skills.privacy import redact_text  # noqa: E402

VALID_SPEAKERS = {"client", "advisor"}
VALID_JURISDICTIONS = {"CN_MAINLAND", "HK", "GENERAL", "UNKNOWN"}
VALID_CONSENT = {"explicit", "inferred_limited", "not_provided", "withdrawn"}

SIGNALS: dict[str, tuple[str, ...]] = {
    "stop": ("不需要", "别联系", "不要联系", "不要再发", "没兴趣", "不考虑了", "stop contacting"),
    "price": ("贵", "费用", "预算", "负担", "交不起", "价格", "便宜"),
    "considering": ("再考虑", "考虑一下", "再想想", "想一想", "过几天", "再看看"),
    "existing": ("已经有了", "买过", "有保险", "已有保障", "有保单"),
    "family": ("家人", "老公", "老婆", "父母", "孩子", "商量", "不同意"),
    "claim": ("理赔", "拒赔", "赔付", "赔不了"),
    "underwriting": ("核保", "健康告知", "体检", "病史", "加费", "除外"),
    "compare": ("对比", "比较", "别家", "其他公司", "另一家"),
    "service": ("续保", "续期", "缴费", "保单", "保全", "地址变更", "受益人"),
    "decision": ("决定", "签单", "投保", "付款", "怎么买"),
    "request_info": ("多少钱", "价格", "推荐", "有什么", "怎么买"),
}
COERCIVE = (
    "现在不买以后",
    "不买就来不及",
    "最后机会",
    "仅限今天",
    "不买就是",
    "别人都买了",
    "先交了再说",
    "反正可以退",
    "错过就没有",
)
MISSING_DEFAULTS = (
    ("预算口径", ("预算", "年缴", "月缴", "缴费", "收入")),
    ("保障目标", ("目标", "担心", "解决")),
    ("已有保障", ("已有保障", "有保单", "买过", "已有")),
    ("决策角色", ("家人", "商量", "决定")),
    ("比较对象", ("比较", "对比", "别家")),
    ("决定时间", ("时间", "什么时候", "再想")),
)
CRITICAL_FIELDS = {"预算口径", "保障目标", "已有保障"}
STAGE_RANK = {
    "not_a_fit": 100,
    "service_request": 80,
    "considering": 60,
    "decision_pending": 70,
    "exploring": 40,
    "new_signal": 20,
    "needs_clarification": 10,
}


def _contains(text: str, phrases: tuple[str, ...]) -> list[str]:
    lowered = text.lower()
    return [phrase for phrase in phrases if phrase.lower() in lowered]


def _finding(code: str, message: str) -> dict[str, str]:
    return {"code": code, "message": message}


def review_conversation(payload: Any) -> dict[str, Any]:
    if not isinstance(payload, dict):
        return _error("invalid_input", "Input must be a JSON object.")

    jurisdiction = payload.get("jurisdiction", "UNKNOWN")
    consent = payload.get("consent_status", "not_provided")
    if jurisdiction not in VALID_JURISDICTIONS:
        return _error("invalid_jurisdiction", "jurisdiction must be CN_MAINLAND, HK, GENERAL, or UNKNOWN.")
    if consent not in VALID_CONSENT:
        return _error("invalid_consent", "consent_status is invalid.")

    raw_messages = payload.get("messages")
    if not isinstance(raw_messages, list):
        return _error("missing_messages", "Provide a messages array.")
    messages: list[dict[str, str]] = []
    privacy_findings: dict[str, int] = {}
    for index, message in enumerate(raw_messages):
        if not isinstance(message, dict) or message.get("speaker") not in VALID_SPEAKERS:
            return _error("invalid_message", f"messages[{index}] needs speaker client/advisor and text.")
        text = message.get("text")
        if not isinstance(text, str) or not text.strip():
            return _error("empty_message", f"messages[{index}] has empty text.")
        safe_text, findings = redact_text(text)
        for finding in findings:
            privacy_findings[finding.kind] = privacy_findings.get(finding.kind, 0) + 1
        messages.append(
            {
                "speaker": message["speaker"],
                "text": safe_text,
                "message_id": str(message.get("message_id") or f"M{index + 1:03d}"),
            }
        )

    client_messages = [message for message in messages if message["speaker"] == "client"]
    advisor_messages = [message for message in messages if message["speaker"] == "advisor"]
    client_text = "\n".join(message["text"] for message in client_messages)
    advisor_text = "\n".join(message["text"] for message in advisor_messages)
    detected = {
        name: _contains(client_text, phrases) for name, phrases in SIGNALS.items()
    }
    advisor_pressure = _contains(advisor_text, COERCIVE)

    stage, confidence, alternatives = _infer_stage(detected, client_messages, client_text)

    known_text = " ".join(str(item) for item in payload.get("known_fields", []))
    missing = [
        field
        for field, markers in MISSING_DEFAULTS
        if not any(marker in known_text or marker in client_text for marker in markers)
    ]
    if jurisdiction == "UNKNOWN":
        missing.insert(0, "所在地区")

    risks: list[str] = []
    if advisor_pressure:
        risks.append("advisor_pressure_language")
    if privacy_findings:
        risks.append("sensitive_data_removed")
    if any(detected[key] for key in ("claim", "underwriting")):
        risks.append("professional_review_required")
    if consent in {"not_provided", "inferred_limited"}:
        risks.append("consent_limited")
    if detected["stop"] or consent == "withdrawn":
        risks.append("stop_requested")
    if detected["price"] and detected["considering"]:
        risks.append("price_objection_unclarified")
    if not client_messages:
        risks.append("no_client_statement")

    human_review = (
        any(detected[key] for key in ("claim", "underwriting"))
        or consent == "withdrawn"
        or bool(advisor_pressure)
    )
    if detected["stop"] or consent == "withdrawn":
        proceed = "red"
    elif missing and (set(missing) & CRITICAL_FIELDS or len(client_messages) <= 1):
        proceed = "yellow"
    elif len(client_messages) >= 2 and consent == "explicit":
        proceed = "green"
    else:
        proceed = "yellow"

    questions = _questions(detected, stage, missing)
    reference_reply = _draft_reply(detected, stage, proceed, consent)
    if detected["stop"] or consent == "withdrawn":
        status = "needs_review" if human_review else "completed"
    elif human_review:
        status = "needs_review"
    elif proceed == "yellow":
        status = "needs_input"
    else:
        status = "completed"

    quality_checks = [
        {"check": "no_purchase_certainty", "status": "pass"},
        {
            "check": "facts_and_inferences_separated",
            "status": "pass" if stage != "unknown" else "warn",
        },
        {
            "check": "no_coercive_language",
            "status": "fail" if advisor_pressure else "pass",
        },
        {
            "check": "privacy_redaction",
            "status": "warn" if privacy_findings else "pass",
        },
        {
            "check": "consent_recorded",
            "status": "pass" if consent == "explicit" else "warn",
        },
    ]

    return {
        "task_id": payload.get("task_id"),
        "case_id": payload.get("case_id"),
        "status": status,
        "jurisdiction": jurisdiction,
        "consent_status": consent,
        "stage_hypothesis": {
            "stage": stage,
            "confidence": confidence,
            "evidence": [message["text"] for message in client_messages[:5]],
            "alternative_explanations": alternatives,
            "disclaimer": (
                "This is a hypothesis derived from quoted language, not a fact about the "
                "client's mind, intent, or likelihood to buy."
            ),
        },
        "signals": {
            name: hits for name, hits in detected.items() if hits
        },
        "missing_information": list(dict.fromkeys(missing)),
        "suggested_questions": questions,
        "reference_reply": reference_reply,
        "proceed": proceed,
        "next_action": _next_action(proceed, stage, missing),
        "risk_flags": risks,
        "advisor_pressure_phrases": advisor_pressure,
        "privacy_findings": privacy_findings,
        "human_review_required": human_review,
        "quality_checks": quality_checks,
        "metrics": {
            "messages": len(messages),
            "client_turns": len(client_messages),
            "advisor_turns": len(advisor_messages),
            "advisor_questions": advisor_text.count("?"),
        },
        "limits": (
            "Deterministic signal scan only. It cannot verify product facts, consent, "
            "or the client's actual reasons. A human must review before sending."
        ),
    }


def _infer_stage(
    detected: dict[str, list[str]], client_messages: list[dict[str, str]], client_text: str
) -> tuple[str, str, list[str]]:
    confidence = "medium" if len(client_messages) >= 2 else "low"
    if detected["stop"]:
        return (
            "not_a_fit",
            "high",
            ["客户可能明确拒绝", "也可能只是拒绝当前沟通方式"],
        )
    if detected["service"] and not detected["decision"]:
        return "service_request", confidence, ["服务请求", "也可能同时有新的保障需求"]
    if detected["considering"]:
        return (
            "considering",
            confidence,
            ["预算约束", "保障价值不清", "缴费期压力", "需要家人商量", "礼貌结束"],
        )
    if detected["decision"]:
        return "decision_pending", confidence, ["正在决定流程", "只是询问如何购买", "尚未完成适当性确认"]
    if detected["compare"] or detected["existing"]:
        return "exploring", confidence, ["比较方案", "整理已有保障", "只是信息收集"]
    if detected["price"] or detected["request_info"]:
        return "new_signal", confidence, ["首次询价", "了解概念", "比较预算"]
    if len(client_messages) <= 1:
        return "needs_clarification", "low", ["信息不足", "只是打招呼", "尚未表达需求"]
    return "needs_clarification", "low", ["对话未出现明确阶段信号"]


def _questions(
    detected: dict[str, list[str]], stage: str, missing: list[str]
) -> list[dict[str, str]]:
    questions: list[dict[str, str]] = []
    if detected["stop"]:
        questions.append(
            {
                "question": "我确认一下：你希望我停止主动联系，对吗？",
                "purpose": "尊重退出，避免继续打扰。",
            }
        )
        return questions
    if detected["price"]:
        questions.append(
            {
                "question": "你说的“贵”，是总保费超出预算，还是担心要缴很多年？",
                "purpose": "区分总预算、年度支出与长期缴费压力，避免直接假设只是价格问题。",
            }
        )
    if "保障目标" in missing:
        questions.append(
            {
                "question": "这次最想先解决的是什么担心？比如已有保障看不清、家庭责任变化，还是费用安排。",
                "purpose": "确认目标，避免先讲产品。",
            }
        )
    if "已有保障" in missing:
        questions.append(
            {
                "question": "目前家里已有哪类保障？不需要提供保单号或个人信息，按类别说就可以。",
                "purpose": "判断是否需要整理已有保障，同时保护隐私。",
            }
        )
    if detected["family"]:
        questions.append(
            {
                "question": "需要一起做决定的人，最关心的是费用、保障范围，还是理赔流程？",
                "purpose": "识别决策角色和信息需求，不假设家人反对。",
            }
        )
    if detected["claim"] or detected["underwriting"]:
        questions.append(
            {
                "question": "你担心的是条款条件、资料流程，还是具体的核保/理赔结果？",
                "purpose": "把可解释的流程问题与必须人工确认的结论分开。",
            }
        )
    return questions[:3]


def _draft_reply(
    detected: dict[str, list[str]], stage: str, proceed: str, consent: str
) -> str:
    if detected["stop"] or consent == "withdrawn":
        return (
            "理解，你不用继续回复，我也不会主动跟进。如果以后你自己想了解，可以随时联系；"
            "需要的话我可以把公开资料留给你。"
        )
    if detected["price"]:
        return (
            "可以，先不用急着定。我想确认一下：你说的“贵”，是总保费超出预算，还是担心要缴很多年？"
            "这两种情况对应的调整方式不一样。不方便说具体数字也没关系，只告诉我更接近哪一种就可以。"
        )
    if detected["considering"]:
        return (
            "可以，先慢慢看，不需要现在决定。为了不让你重复看资料，我想确认一下：你现在最想再弄清楚的是"
            "费用、保障范围，还是需要和家人商量？如果暂时不想聊，也可以先停在这里。"
        )
    if detected["service"]:
        return (
            "收到。我先按服务事项处理，麻烦你提供与这件事有关的资料类别即可，不需要发身份证、保单号或完整病历。"
            "我会先列出需要核对的项目，再告诉你下一步。"
        )
    return (
        "可以。我先确认一下你的目标，再决定要不要继续：你现在最想解决的是什么问题？"
        "如果不方便展开也没关系，我可以先给一个通用的梳理思路。"
    )


def _next_action(proceed: str, stage: str, missing: list[str]) -> str:
    if proceed == "red":
        return "停止主动跟进，确认退出意愿；只在客户主动联系时回应。"
    if stage == "service_request":
        return "先完成服务事项，列出资料清单；不要将其改写为销售机会。"
    if proceed == "yellow":
        return "先发送一个区分性澄清问题，不推荐具体产品；补齐关键信息后再判断。"
    return "在客户同意范围内继续澄清，并保留事实/推断标签；不预测成交。"


def _error(code: str, message: str) -> dict[str, Any]:
    return {
        "status": "error",
        "errors": [_finding(code, message)],
        "limits": "No analysis performed.",
    }


def render_text(report: dict[str, Any]) -> str:
    if report.get("status") == "error":
        return "\n".join(f"ERROR [{item['code']}] {item['message']}" for item in report["errors"])
    stage = report["stage_hypothesis"]
    lines = [
        f"status: {report['status']}",
        f"stage: {stage['stage']} ({stage['confidence']})",
        f"proceed: {report['proceed']}",
        "evidence:",
    ]
    lines.extend(f"  - {item}" for item in stage["evidence"])
    lines.append("missing: " + ", ".join(report["missing_information"]))
    lines.append("reference reply: " + report["reference_reply"])
    if report["risk_flags"]:
        lines.append("risks: " + ", ".join(report["risk_flags"]))
    lines.append(report["limits"])
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", help="Path to JSON input, or - for stdin.")
    parser.add_argument("--format", choices=("json", "text"), default="json")
    args = parser.parse_args(argv)
    try:
        if args.input == "-":
            payload = json.load(sys.stdin)
        else:
            payload = json.loads(Path(args.input).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"error: cannot read JSON input: {exc}", file=sys.stderr)
        return 2
    report = review_conversation(payload)
    if args.format == "json":
        print(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True))
    else:
        print(render_text(report))
    return 1 if report.get("status") == "error" else 0


if __name__ == "__main__":
    raise SystemExit(main())
