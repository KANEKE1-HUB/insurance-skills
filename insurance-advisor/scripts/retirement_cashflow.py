#!/usr/bin/env python3
"""Deterministic retirement cashflow and funding-gap model.

The model is deliberately jurisdiction-neutral. It does not calculate statutory
pensions, MPF/ORSO benefits, tax, or product values. All source amounts are
inputs. It produces nominal annual cashflows, funding gaps, asset withdrawals,
shortfalls, and three stress scenarios.

Usage:
    python3 scripts/retirement_cashflow.py input.json --format json
    python3 scripts/retirement_cashflow.py input.json --format markdown
    cat input.json | python3 scripts/retirement_cashflow.py - --format json
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

MODEL_VERSION = "retirement-cashflow/1.0.0"
VALID_JURISDICTIONS = {"CN_MAINLAND", "HK", "GENERAL", "UNKNOWN"}
VALID_CERTAINTY = {
    "guaranteed",
    "statutory_estimate",
    "non_guaranteed",
    "illustrative_input",
    "unknown",
}
DEFAULT_SCENARIOS = {
    "base": {},
    "conservative": {
        "spending_multiplier": 1.10,
        "inflation_delta": 0.01,
        "return_delta": -0.01,
        "end_age_delta": 0,
    },
    "stress": {
        "spending_multiplier": 1.20,
        "inflation_delta": 0.02,
        "return_delta": -0.02,
        "end_age_delta": 5,
    },
}
MAX_AGE = 120


class CalculationError(ValueError):
    def __init__(self, errors: list[dict[str, str]]):
        super().__init__("; ".join(item["message"] for item in errors))
        self.errors = errors


def _error(field: str, message: str) -> dict[str, str]:
    return {"field": field, "message": message}


def _number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def validate_input(payload: Any) -> list[dict[str, str]]:
    errors: list[dict[str, str]] = []
    if not isinstance(payload, dict):
        return [_error("$", "Input must be a JSON object.")]

    jurisdiction = payload.get("jurisdiction")
    if jurisdiction not in VALID_JURISDICTIONS:
        errors.append(_error("jurisdiction", "Must be CN_MAINLAND, HK, GENERAL, or UNKNOWN."))
    currency = payload.get("currency")
    if not isinstance(currency, str) or not (3 <= len(currency) <= 8):
        errors.append(_error("currency", "Provide an explicit currency code such as CNY or HKD."))

    for field in ("current_age", "retirement_age", "planning_end_age"):
        value = payload.get(field)
        if not isinstance(value, int) or isinstance(value, bool):
            errors.append(_error(field, "Must be an integer age."))
        elif not 18 <= value <= MAX_AGE:
            errors.append(_error(field, f"Must be between 18 and {MAX_AGE}."))
    current = payload.get("current_age")
    retirement = payload.get("retirement_age")
    end = payload.get("planning_end_age")
    if all(isinstance(value, int) for value in (current, retirement, end)):
        if retirement < current:
            errors.append(_error("retirement_age", "Must be greater than or equal to current_age."))
        if end < retirement:
            errors.append(_error("planning_end_age", "Must be greater than or equal to retirement_age."))
        if end < current:
            errors.append(_error("planning_end_age", "Must not be before current_age."))

    spending = payload.get("annual_spending_today")
    if not _number(spending) or spending <= 0:
        errors.append(_error("annual_spending_today", "Must be a positive annual amount."))
    inflation = payload.get("inflation_rate")
    if not _number(inflation) or not -0.20 <= inflation <= 0.50:
        errors.append(_error("inflation_rate", "Must be a number between -0.20 and 0.50."))

    sources = payload.get("sources")
    if not isinstance(sources, list):
        errors.append(_error("sources", "Must be a list; use [] if there is no external income."))
        sources = []
    names: set[str] = set()
    for index, source in enumerate(sources):
        prefix = f"sources[{index}]"
        if not isinstance(source, dict):
            errors.append(_error(prefix, "Must be an object."))
            continue
        name = source.get("name")
        if not isinstance(name, str) or not name.strip():
            errors.append(_error(f"{prefix}.name", "Must be a non-empty name."))
        elif name in names:
            errors.append(_error(f"{prefix}.name", "Source names must be unique."))
        else:
            names.add(name)
        if source.get("category") not in {
            "statutory_pension",
            "annuity",
            "rental",
            "investment_income",
            "employment",
            "other",
        }:
            errors.append(_error(f"{prefix}.category", "Unsupported source category."))
        amount = source.get("annual_amount_today")
        if not _number(amount) or amount < 0:
            errors.append(_error(f"{prefix}.annual_amount_today", "Must be zero or positive."))
        if source.get("certainty") not in VALID_CERTAINTY:
            errors.append(_error(f"{prefix}.certainty", "Unsupported certainty label."))
        for field in ("start_age", "end_age"):
            value = source.get(field)
            if not isinstance(value, int) or isinstance(value, bool) or not 18 <= value <= MAX_AGE:
                errors.append(_error(f"{prefix}.{field}", f"Must be an integer 18-{MAX_AGE}."))
        if isinstance(source.get("start_age"), int) and isinstance(source.get("end_age"), int):
            if source["start_age"] > source["end_age"]:
                errors.append(_error(f"{prefix}.start_age", "Must not exceed end_age."))
        growth = source.get("growth_rate", 0.0)
        if not _number(growth) or not -0.20 <= growth <= 0.30:
            errors.append(_error(f"{prefix}.growth_rate", "Must be between -0.20 and 0.30."))

    assets = payload.get("assets")
    if not isinstance(assets, list) or not assets:
        errors.append(_error("assets", "Provide at least one asset entry (balance may be zero)."))
        assets = []
    asset_names: set[str] = set()
    for index, asset in enumerate(assets):
        prefix = f"assets[{index}]"
        if not isinstance(asset, dict):
            errors.append(_error(prefix, "Must be an object."))
            continue
        name = asset.get("name")
        if not isinstance(name, str) or not name.strip():
            errors.append(_error(f"{prefix}.name", "Must be a non-empty name."))
        elif name in asset_names:
            errors.append(_error(f"{prefix}.name", "Asset names must be unique."))
        else:
            asset_names.add(name)
        balance = asset.get("balance_today")
        if not _number(balance) or balance < 0:
            errors.append(_error(f"{prefix}.balance_today", "Must be zero or positive."))
        annual_return = asset.get("annual_return")
        if not _number(annual_return) or not -0.50 <= annual_return <= 0.50:
            errors.append(_error(f"{prefix}.annual_return", "Must be between -0.50 and 0.50."))
        tax_rate = asset.get("tax_rate", 0.0)
        if not _number(tax_rate) or not 0 <= tax_rate <= 1:
            errors.append(_error(f"{prefix}.tax_rate", "Must be between 0 and 1."))

    order = payload.get("withdrawal_order")
    if not isinstance(order, list) or not order:
        errors.append(_error("withdrawal_order", "Provide a non-empty withdrawal order."))
    elif len(order) != len(set(order)) or set(order) != asset_names:
        errors.append(
            _error(
                "withdrawal_order",
                "Must list every asset name exactly once and no unknown names.",
            )
        )

    scenarios = payload.get("scenarios", {})
    if not isinstance(scenarios, dict):
        errors.append(_error("scenarios", "Must be an object of named scenario modifiers."))
    else:
        for name, modifiers in scenarios.items():
            if name not in DEFAULT_SCENARIOS:
                errors.append(
                    _error(
                        f"scenarios.{name}",
                        "Only base, conservative, and stress scenarios are supported.",
                    )
                )
                continue
            if name == "base":
                if modifiers not in ({}, None):
                    errors.append(_error("scenarios.base", "The base scenario cannot be modified."))
                continue
            if not isinstance(modifiers, dict):
                errors.append(_error(f"scenarios.{name}", "Must be an object."))
                continue
            unknown = set(modifiers) - {
                "spending_multiplier",
                "inflation_delta",
                "return_delta",
                "end_age_delta",
            }
            if unknown:
                errors.append(
                    _error(f"scenarios.{name}", "Unknown modifiers: " + ", ".join(sorted(unknown)))
                )
            for key, lower, upper in (
                ("spending_multiplier", 0.1, 5.0),
                ("inflation_delta", -0.2, 0.2),
                ("return_delta", -0.2, 0.2),
                ("end_age_delta", 0, 30),
            ):
                if key in modifiers:
                    value = modifiers[key]
                    if not _number(value) or not lower <= value <= upper:
                        errors.append(
                            _error(f"scenarios.{name}.{key}", f"Must be between {lower} and {upper}.")
                        )
    return errors


def _scenario_definitions(payload: dict[str, Any]) -> dict[str, dict[str, float]]:
    supplied = payload.get("scenarios") or {}
    definitions: dict[str, dict[str, float]] = {}
    for name, defaults in DEFAULT_SCENARIOS.items():
        if name == "base":
            definitions[name] = {
                "spending_multiplier": 1.0,
                "inflation_delta": 0.0,
                "return_delta": 0.0,
                "end_age_delta": 0.0,
            }
            continue
        custom = supplied.get(name, {})
        merged = {**defaults, **custom}
        definitions[name] = {
            "spending_multiplier": float(merged["spending_multiplier"]),
            "inflation_delta": float(merged["inflation_delta"]),
            "return_delta": float(merged["return_delta"]),
            "end_age_delta": float(merged["end_age_delta"]),
        }
    return definitions


def _inputs_snapshot(payload: dict[str, Any]) -> dict[str, Any]:
    keys = (
        "case_id",
        "jurisdiction",
        "currency",
        "as_of",
        "current_age",
        "retirement_age",
        "planning_end_age",
        "annual_spending_today",
        "inflation_rate",
        "sources",
        "assets",
        "withdrawal_order",
        "assumptions",
    )
    return {key: payload.get(key) for key in keys if key in payload}


def calculate(payload: Any) -> dict[str, Any]:
    errors = validate_input(payload)
    if errors:
        raise CalculationError(errors)
    assert isinstance(payload, dict)

    current_age = int(payload["current_age"])
    retirement_age = int(payload["retirement_age"])
    planning_end_age = int(payload["planning_end_age"])
    inflation = float(payload["inflation_rate"])
    currency = payload["currency"]
    jurisdiction = payload["jurisdiction"]
    sources = payload["sources"]
    assets = payload["assets"]
    order = payload["withdrawal_order"]
    scenario_defs = _scenario_definitions(payload)

    warnings: list[str] = []
    if jurisdiction == "UNKNOWN":
        warnings.append(
            "Jurisdiction is UNKNOWN: this is a generic model and cannot support local pension, tax, or regulatory conclusions."
        )
    if jurisdiction == "CN_MAINLAND":
        warnings.append(
            "No statutory pension formula is applied. Input source amounts are assumptions, not a social-insurance determination."
        )
    if jurisdiction == "HK":
        warnings.append(
            "No MPF/ORSO projection is applied. Input source amounts are assumptions, not scheme projections."
        )
    if (jurisdiction == "CN_MAINLAND" and currency != "CNY") or (
        jurisdiction == "HK" and currency != "HKD"
    ):
        warnings.append(
            "Currency differs from the usual local currency; do not add local benefit figures without an explicit conversion and date."
        )
    for source in sources:
        if source.get("certainty") in {"non_guaranteed", "illustrative_input", "unknown"}:
            warnings.append(
                f"Source '{source['name']}' is {source['certainty']}; its amounts are not guaranteed."
            )
        if source.get("end_age", 0) > planning_end_age:
            warnings.append(
                f"Source '{source['name']}' ends after the planning horizon and is truncated by the model."
            )

    scenario_results = {}
    for name, modifiers in scenario_defs.items():
        scenario_results[name] = _run_scenario(
            payload,
            name=name,
            modifiers=modifiers,
            current_age=current_age,
            retirement_age=retirement_age,
            planning_end_age=planning_end_age,
            inflation=inflation,
            currency=currency,
            sources=sources,
            assets=assets,
            order=order,
        )

    result = {
        "schema_version": "1.0.0",
        "model": MODEL_VERSION,
        "case_id": payload.get("case_id"),
        "jurisdiction": jurisdiction,
        "currency": currency,
        "as_of": payload.get("as_of"),
        "inputs": _inputs_snapshot(payload),
        "model_conventions": [
            "Annual, nominal amounts; the planning horizon includes planning_end_age.",
            "Retirement spending starts at retirement_age. Spending at age a = annual_spending_today * (1 + inflation)^(a - current_age) * spending_multiplier.",
            "Each source amount at age a = annual_amount_today * (1 + source_growth_rate)^(a - current_age), counted only while start_age <= a <= end_age.",
            "Cashflows and withdrawals occur at the start of each year; remaining assets then grow at net_return = annual_return * (1 - tax_rate).",
            "Assets are withdrawn in the stated order. If they are insufficient, the unmet amount is a shortfall and is never financed by an implicit loan.",
            "A cash surplus is added to the first asset in withdrawal_order before growth.",
            "No product fees, surrender penalties, income tax, healthcare shocks, bequest targets, or jurisdiction-specific pension formulas are modelled.",
        ],
        "formulas": [
            {
                "name": "spending_nominal",
                "expression": "annual_spending_today * (1 + inflation)^(age - current_age) * spending_multiplier",
            },
            {
                "name": "source_income_nominal",
                "expression": "annual_amount_today * (1 + growth_rate)^(age - current_age)",
            },
            {
                "name": "annual_gap",
                "expression": "max(0, spending_nominal - source_income_nominal)",
            },
            {
                "name": "asset_growth",
                "expression": "balance_after_flows * (1 + annual_return * (1 - tax_rate))",
            },
            {
                "name": "funded_ratio",
                "expression": "(lifetime_spending - lifetime_shortfall) / lifetime_spending",
            },
        ],
        "scenario_definitions": scenario_defs,
        "scenarios": scenario_results,
        "warnings": _dedupe(warnings),
        "limits": [
            "This is a scenario model, not an insurer quote, statutory pension determination, investment forecast, or tax calculation.",
            "All source amounts and returns are inputs. Verify them against official or contractual documents before use.",
            "The model does not recommend products or make suitability decisions.",
        ],
    }
    return result


def _run_scenario(
    payload: dict[str, Any],
    *,
    name: str,
    modifiers: dict[str, float],
    current_age: int,
    retirement_age: int,
    planning_end_age: int,
    inflation: float,
    currency: str,
    sources: list[dict[str, Any]],
    assets: list[dict[str, Any]],
    order: list[str],
) -> dict[str, Any]:
    scenario_end = min(MAX_AGE, int(planning_end_age + modifiers["end_age_delta"]))
    scenario_inflation = inflation + modifiers["inflation_delta"]
    balances = {asset["name"]: float(asset["balance_today"]) for asset in assets}
    asset_specs = {asset["name"]: asset for asset in assets}
    yearly: list[dict[str, Any]] = []
    totals = {
        "spending": 0.0,
        "income": 0.0,
        "gap": 0.0,
        "withdrawals": 0.0,
        "shortfall": 0.0,
        "surplus": 0.0,
    }
    first_gap_age = None
    last_gap_age = None
    depletion_age = None
    max_annual_gap = 0.0

    for age in range(current_age, scenario_end + 1):
        is_retirement = age >= retirement_age
        spending = 0.0
        if is_retirement:
            spending = (
                float(payload["annual_spending_today"])
                * (1 + scenario_inflation) ** (age - current_age)
                * modifiers["spending_multiplier"]
            )

        income_rows = []
        income_total = 0.0
        for source in sources:
            if source["start_age"] <= age <= source["end_age"]:
                amount = float(source["annual_amount_today"]) * (
                    1 + float(source.get("growth_rate", 0.0))
                ) ** (age - current_age)
                income_rows.append(
                    {
                        "name": source["name"],
                        "category": source["category"],
                        "certainty": source["certainty"],
                        "amount": round(amount, 2),
                    }
                )
                income_total += amount

        net = income_total - spending
        withdrawals = 0.0
        shortfall = 0.0
        surplus = 0.0
        if net >= 0:
            surplus = net
            if order:
                balances[order[0]] += surplus
        else:
            need = -net
            for asset_name in order:
                taken = min(balances[asset_name], need)
                balances[asset_name] -= taken
                withdrawals += taken
                need -= taken
                if need <= 0:
                    break
            shortfall = need

        if spending > 0:
            gap = max(0.0, spending - income_total)
            if gap > 0:
                first_gap_age = age if first_gap_age is None else first_gap_age
                last_gap_age = age
                max_annual_gap = max(max_annual_gap, gap)
            if shortfall > 0 and depletion_age is None:
                depletion_age = age

        for asset_name, balance in list(balances.items()):
            spec = asset_specs[asset_name]
            net_return = float(spec["annual_return"]) * (1 - float(spec.get("tax_rate", 0.0)))
            net_return += modifiers["return_delta"]
            net_return = max(net_return, -0.99)
            balances[asset_name] = max(0.0, balance * (1 + net_return))

        totals["spending"] += spending
        totals["income"] += income_total
        totals["gap"] += max(0.0, spending - income_total)
        totals["withdrawals"] += withdrawals
        totals["shortfall"] += shortfall
        totals["surplus"] += surplus

        yearly.append(
            {
                "age": age,
                "is_retirement": is_retirement,
                "spending_nominal": round(spending, 2),
                "income_nominal": round(income_total, 2),
                "income_by_source": income_rows,
                "gap_nominal": round(max(0.0, spending - income_total), 2),
                "withdrawals": round(withdrawals, 2),
                "shortfall": round(shortfall, 2),
                "surplus": round(surplus, 2),
                "assets_end": round(sum(balances.values()), 2),
            }
        )

    lifetime_spending = round(totals["spending"], 2)
    lifetime_shortfall = round(totals["shortfall"], 2)
    funded_ratio = (
        round((totals["spending"] - totals["shortfall"]) / totals["spending"], 4)
        if totals["spending"] > 0
        else 1.0
    )
    summary = {
        "scenario": name,
        "start_age": current_age,
        "end_age": scenario_end,
        "retirement_age": retirement_age,
        "retirement_years": max(0, scenario_end - retirement_age + 1),
        "years_modelled": scenario_end - current_age + 1,
        "spending_multiplier": modifiers["spending_multiplier"],
        "inflation_rate": round(scenario_inflation, 6),
        "return_delta": modifiers["return_delta"],
        "end_age_delta": int(modifiers["end_age_delta"]),
        "lifetime_spending": lifetime_spending,
        "lifetime_income": round(totals["income"], 2),
        "lifetime_gap_before_assets": round(totals["gap"], 2),
        "lifetime_asset_withdrawals": round(totals["withdrawals"], 2),
        "lifetime_shortfall": lifetime_shortfall,
        "lifetime_surplus": round(totals["surplus"], 2),
        "funded_ratio": funded_ratio,
        "first_gap_age": first_gap_age,
        "last_gap_age": last_gap_age,
        "depletion_age": depletion_age,
        "uncovered_years": sum(1 for row in yearly if row["shortfall"] > 0),
        "max_annual_gap": round(max_annual_gap, 2),
        "terminal_assets": round(sum(balances.values()), 2),
        "currency": currency,
        "asset_ending_balances": {
            name: round(balance, 2) for name, balance in balances.items()
        },
    }
    return {
        "name": name,
        "modifiers": modifiers,
        "summary": summary,
        "yearly": yearly,
    }


def _dedupe(values: list[str]) -> list[str]:
    return list(dict.fromkeys(values))


def _money(value: float, currency: str) -> str:
    return f"{value:,.2f} {currency}"


def render_markdown(result: dict[str, Any]) -> str:
    lines = [
        "# 退休现金流与缺口报告（确定性模型）",
        "",
        f"**模型**：{result['model']} ｜ **地区**：{result['jurisdiction']} ｜ "
        f"**币种**：{result['currency']} ｜ **基准日**：{result.get('as_of') or '未提供'}",
        "",
        "## 结论摘要",
        "",
    ]
    summary = result["scenarios"]["base"]["summary"]
    lines.extend(
        [
            f"- 基准情景规划年龄：{summary['start_age']}–{summary['end_age']} 岁（含终点）。",
            f"- 退休后年数：{summary['retirement_years']} 年。",
            f"- 生命周期支出（名义）：{_money(summary['lifetime_spending'], result['currency'])}。",
            f"- 来源收入（名义）：{_money(summary['lifetime_income'], result['currency'])}。",
            f"- 资产提款（名义）：{_money(summary['lifetime_asset_withdrawals'], result['currency'])}。",
            f"- 未覆盖缺口（名义）：{_money(summary['lifetime_shortfall'], result['currency'])}。",
            f"- 资金覆盖比：{summary['funded_ratio']:.2%}。",
            f"- 首次缺口年龄：{summary['first_gap_age'] or '无'}；"
            f"资产耗尽年龄：{summary['depletion_age'] or '未耗尽'}。",
        ]
    )
    lines.extend(["", "## 关键假设", ""])
    for item in result["model_conventions"]:
        lines.append(f"- {item}")
    if result.get("warnings"):
        lines.extend(["", "## 警告与限制", ""])
        for item in result["warnings"]:
            lines.append(f"- {item}")

    lines.extend(
        [
            "",
            "## 情景比较",
            "",
            "| 情景 | 支出倍数 | 通胀 | 终点年龄 | 生命周期缺口 | 未覆盖缺口 | 覆盖比 | 耗尽年龄 |",
            "|---|---:|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for name, scenario in result["scenarios"].items():
        s = scenario["summary"]
        lines.append(
            f"| {name} | {s['spending_multiplier']:.2f} | {s['inflation_rate']:.2%} | "
            f"{s['end_age']} | {_money(s['lifetime_gap_before_assets'], result['currency'])} | "
            f"{_money(s['lifetime_shortfall'], result['currency'])} | "
            f"{s['funded_ratio']:.2%} | {s['depletion_age'] or '未耗尽'} |"
        )

    lines.extend(["", "## 基准情景逐年现金流", ""])
    lines.append(
        "| 年龄 | 支出 | 来源收入 | 缺口 | 资产提款 | 未覆盖 | 盈余 | 年末资产 |"
    )
    lines.append("|---:|---:|---:|---:|---:|---:|---:|---:|")
    for row in result["scenarios"]["base"]["yearly"]:
        lines.append(
            f"| {row['age']} | {_money(row['spending_nominal'], result['currency'])} | "
            f"{_money(row['income_nominal'], result['currency'])} | "
            f"{_money(row['gap_nominal'], result['currency'])} | "
            f"{_money(row['withdrawals'], result['currency'])} | "
            f"{_money(row['shortfall'], result['currency'])} | "
            f"{_money(row['surplus'], result['currency'])} | "
            f"{_money(row['assets_end'], result['currency'])} |"
        )

    lines.extend(["", "## 公式", ""])
    for formula in result["formulas"]:
        lines.append(f"- `{formula['name']}` = `{formula['expression']}`")

    lines.extend(["", "## 重要限制", ""])
    for item in result["limits"]:
        lines.append(f"- {item}")
    lines.extend(
        [
            "",
            "> 本报告是情景计算，不是保险公司报价、社保核定、收益承诺或税务/法律意见。"
            "所有来源金额、收益率与支出均为输入假设；请以合同、官方文件和持牌专业人士意见为准。",
        ]
    )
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

    try:
        result = calculate(payload)
    except CalculationError as exc:
        print(
            json.dumps(
                {"status": "error", "errors": exc.errors, "model": MODEL_VERSION},
                ensure_ascii=False,
                indent=2,
            ),
            file=sys.stderr,
        )
        return 2

    if args.format == "markdown":
        print(render_markdown(result))
    else:
        print(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
