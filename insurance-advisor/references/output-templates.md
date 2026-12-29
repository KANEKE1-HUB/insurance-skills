# 专业输出模板

## 1. 退休规划报告骨架

```markdown
# 退休现金流与缺口报告

**案例**：CASE-...｜**地区**：...｜**币种**：...｜**基准日**：...

## 结论摘要
- 规划年龄：
- 生命周期支出：
- 来源收入：
- 资产提款：
- 未覆盖缺口：
- 首次缺口年龄 / 资产耗尽年龄：
- 覆盖比：

## 输入与假设
| 参数 | 值 | 来源/状态 |
|---|---:|---|
| 当前年龄 |  | 客户事实 |
| 退休年龄 |  | 客户假设 |
| 终点年龄 |  | 规划假设 |
| 年支出 |  | 客户陈述/预算 |
| 通胀 |  | 假设 |
| 社保/年金 |  | 非官方核定 |
| 资产收益 |  | 非保证假设 |

## 情景比较
| 情景 | 缺口 | 未覆盖 | 覆盖比 | 耗尽年龄 |
|---|---:|---:|---:|---:|

## 基准逐年现金流
（脚本输出表）

## 公式与模型约定
（引用脚本输出）

## 缺口解释
- 年度缺口出现的阶段：
- 资产何时耗尽：
- 长寿命/低收益/高通胀的敏感点：

## 四模块行动框架
### 生活
### 照护
### 医疗
### 传承

## 风险与限制
- 未建模：
- 资料来源限制：
- 地区/币种：
- 人工复核：

## 披露
本报告是情景计算，不是保险公司报价、社保核定、收益承诺或税务/法律意见。
```

## 2. 退休计算输入（虚构）

```json
{
  "case_id": "CASE-RET-DEMO",
  "jurisdiction": "CN_MAINLAND",
  "currency": "CNY",
  "as_of": "2026-11-10",
  "current_age": 45,
  "retirement_age": 60,
  "planning_end_age": 85,
  "annual_spending_today": 120000,
  "inflation_rate": 0.025,
  "sources": [
    {
      "name": "social_pension_assumption",
      "category": "statutory_pension",
      "certainty": "illustrative_input",
      "annual_amount_today": 60000,
      "start_age": 60,
      "end_age": 85,
      "growth_rate": 0.0
    },
    {
      "name": "part_time_income",
      "category": "employment",
      "certainty": "non_guaranteed",
      "annual_amount_today": 30000,
      "start_age": 60,
      "end_age": 75,
      "growth_rate": 0.01
    }
  ],
  "assets": [
    {
      "name": "savings",
      "balance_today": 500000,
      "annual_return": 0.02,
      "tax_rate": 0.0
    }
  ],
  "withdrawal_order": ["savings"]
}
```

## 3. 续保清单输入（虚构）

```json
{
  "case_id": "CASE-RENEW-DEMO",
  "jurisdiction": "GENERAL",
  "as_of": "2026-11-10",
  "currency": "CNY",
  "policy_label": "DEMO-MED-001",
  "policy_type": "medical",
  "renewal_date": "2026-12-15",
  "payment_date": "2026-12-10",
  "notice_lead_days": 30,
  "grace_period_days": 30,
  "renewal_terms_provided": false,
  "premium_change_notice": false,
  "contact_consent": "explicit",
  "channel": "text",
  "documents_verified": [],
  "unknowns": ["续保条款", "本期费率", "扣款账户"]
}
```

## 4. 续保输出摘要

```json
{
  "summary": {
    "renewal_date": "2026-12-15",
    "payment_date": "2026-12-10",
    "grace_deadline": "2027-01-09",
    "days_until_renewal": 35,
    "days_until_payment": 30,
    "status": "needs_review"
  },
  "risks": ["renewal_terms_unverified", "premium_and_rate_change_unverified"],
  "disclaimer": "This checklist does not confirm renewal, premium, underwriting, coverage continuation, or payment."
}
```

> 注意：脚本从缴费日推算宽限期，因为未读取合同；实际结果以合同为准。

## 5. 决策矩阵输入

见 [reports-and-decisions.md](reports-and-decisions.md)。

## 6. 专业交接摘要

```markdown
交接卡 HO-CASE-RET-001（CASE-RET-001）
从 insurance-advisor 到 insurance-sales
地区：UNKNOWN｜同意状态：explicit
任务：explain_retirement_gap_to_client
已核实事实：
- 基准情景下输入假设显示规划期内出现年度缺口 [EV-R-020]
- 资产收益 2% 为非保证假设 [EV-R-021]
未知字段：客户对风险的承受度、支出优先级、是否愿意调整退休年龄
建议下一步：sales 用客户语言解释假设与不确定性，不转化为产品承诺
执行方式：manual_handoff
人工复核：是（具体产品/适当性需持牌顾问）
注意：目标 Skill 未被自动调用。
```

## 7. Task Result JSON 骨架

```json
{
  "task_id": "TASK-R-001",
  "case_id": "CASE-R-001",
  "skill": "insurance-advisor",
  "status": "completed",
  "jurisdiction": "GENERAL",
  "summary": "已按给定假设完成基准/保守/压力情景现金流；不构成官方核定。",
  "facts": [],
  "inferences": [
    {
      "claim": "在基准假设下，资产可能在规划期内耗尽。",
      "basis": "确定性现金流模型；依赖输入假设。",
      "confidence": "medium",
      "verification_question": "这些支出、收益率和寿命假设是否由客户确认？"
    }
  ],
  "missing_inputs": [],
  "assumptions": ["2% 资产收益为非保证假设", "社保金额为输入假设"],
  "risks": ["模型未计税务、费用、医疗突发与照护成本。"],
  "recommended_actions": [
    {"action": "人工核对输入假设与合同/官方资料。", "owner": "human_reviewer", "priority": "now"}
  ],
  "quality_checks": [
    {"check": "deterministic_repeatable", "status": "pass"},
    {"check": "guaranteed_vs_non_guaranteed", "status": "pass"}
  ],
  "handoff_ref": null,
  "compliance_flags": ["calculation_assumptions"],
  "human_review_required": true,
  "generated_at": "2026-11-10T10:00:00+08:00"
}
```
