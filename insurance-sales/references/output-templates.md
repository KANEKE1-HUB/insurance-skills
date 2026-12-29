# 销售输出模板

## 1. 聊天分析 JSON 输入

用于 `scripts/conversation_review.py`：

```json
{
  "task_id": "TASK-S-EXAMPLE",
  "case_id": "CASE-S-EXAMPLE",
  "jurisdiction": "UNKNOWN",
  "consent_status": "explicit",
  "objective": "判断阶段并准备参考回复",
  "messages": [
    {"speaker": "client", "text": "我再考虑一下，现在主要觉得保费有点贵。"},
    {"speaker": "advisor", "text": "这个产品保障很全，现在不买以后可能就没这个条件了。"}
  ],
  "known_fields": ["客户主动咨询", "客户提到保费贵"],
  "source_refs": ["EV-S-001"]
}
```

## 2. 聊天分析输出 JSON

```json
{
  "task_id": "TASK-S-EXAMPLE",
  "case_id": "CASE-S-EXAMPLE",
  "status": "needs_input",
  "stage_hypothesis": {
    "stage": "considering",
    "confidence": "medium",
    "evidence": ["我再考虑一下，现在主要觉得保费有点贵。"],
    "alternative_explanations": ["预算约束", "价值不确定", "缴费期压力", "礼貌结束"],
    "disclaimer": "阶段是假设，不是客户心理事实，也不能预测购买。"
  },
  "missing_information": ["预算口径", "保障目标", "已有保障", "决策人", "比较对象"],
  "risk_flags": ["advisor_pressure_language"],
  "suggested_questions": [
    "你说的贵，是总保费超出预算，还是担心要缴很多年？"
  ],
  "reference_reply": "可以，先不用急着定……",
  "proceed": "yellow",
  "next_action": "先做一次区分性澄清，不推荐具体产品。",
  "human_review_required": false
}
```

## 3. 客户版方案解释模板

```markdown
# 方案说明（草稿）

## 你告诉我的目标
> “……”（客户原话，已脱敏）

## 这份方案能做什么
| 项目 | 内容 | 依据 | 状态 |
|---|---|---|---|
| 责任 |  |  | 合同约定 / 待确认 |
| 缴费期 |  |  |  |
| 非保证利益 |  |  | 非保证 |

## 这份方案不能覆盖/不能确认什么
- ...

## 费用与缴费
- 币种：
- 口径：年缴/月缴、是否含附加险
- 待确认：

## 和已有保障的关系
- 已知：
- 待核对：

## 需要你确认
1. ...
2. ...

## 你可以选择
- 继续补齐资料；
- 先暂停，不需要现在决定；
- 约一次只做澄清的沟通。

> 以上不是个体核保、理赔或收益结论；具体以合同、保险公司书面答复和当地适用规则为准。
```

## 4. 产品对比表模板（资料不完整）

```markdown
# 计划书对比（仅限已提供资料）

**地区**：...｜**币种**：...｜**资料日期/版本**：...

## 可核实
| 项目 | A | B | 依据 |
|---|---|---|---|
| 缴费期 |  |  |  |
| 已提供责任类别 |  |  |  |

## 待确认
| 项目 | 为什么重要 | 需要文件 |
|---|---|---|
| 除外责任 | 决定什么情况不赔 | 完整条款 |
| 等待期 | 影响早期出险 | 条款/计划书 |
| 现金价值 | 影响退保与流动性 | 利益演示/条款 |
| 保证/非保证 | 影响预期 | 产品说明/条款 |

## 不可比较
- ...

## 结论
目前不能仅凭“项目多/保费低”判断哪个更好。补齐同口径资料后再比较。

> 本对比不构成产品推荐、核保或理赔结论。
```

## 5. 交接摘要

```markdown
交接卡 HO-CASE-S-001（CASE-S-001）
从 insurance-sales 到 insurance-advisor
地区：UNKNOWN｜同意状态：explicit
任务：verify_policy_terms_and_compare
已核实事实：
- 客户主动询问两份计划书的差异 [EV-S-010]
- A 计划书提供缴费期，未提供除外责任 [EV-S-011]
未知字段：完整条款、现金价值、保证/非保证说明、地区
建议下一步：由 advisor 核对条款；sales 负责客户版解释
执行方式：manual_handoff
人工复核：是（产品条款与适当性）
注意：目标 Skill 未被自动调用。
```

必须通过 `references/contracts/handoff.schema.json`。

## 6. 复盘模板

```markdown
# 销售复盘

## 事实时间线
| 时间 | 角色 | 原话/动作 | 证据 |
|---|---|---|---|

## 阶段与证据
- 假设：...
- 支持证据：...
- 替代解释：...

## 卡点
- 类型：信息 / 理解 / 信任 / 决策 / 流程 / 匹配 / 合规
- 证据：...

## 教练反馈
### 做得好
### 需要调整
### 下一次只练一个点
目标 / 练习句 / 成功标准

## 下一步
- 主要：
- 备选：
- 停止条件：

## 合规检查
- [ ] 无成交/核保/理赔/收益承诺
- [ ] 无强迫或操纵
- [ ] 隐私已脱敏
- [ ] 推断未写成事实
```

## 7. Task Result JSON 骨架

```json
{
  "task_id": "TASK-S-001",
  "case_id": "CASE-S-001",
  "skill": "insurance-sales",
  "status": "needs_input",
  "jurisdiction": "UNKNOWN",
  "summary": "当前只能判断为考虑中，需先澄清费用担忧的具体口径。",
  "facts": [
    {"claim": "客户明确说再考虑一下，并提到保费有点贵。", "evidence_ref": "EV-S-001", "confidence": "high"}
  ],
  "inferences": [
    {
      "claim": "费用担忧可能来自总预算或长期缴费压力。",
      "basis": "客户只说贵，没有说明比较口径。",
      "confidence": "low",
      "verification_question": "更担心总额、每年支出，还是缴费年限？"
    }
  ],
  "missing_inputs": ["预算口径", "保障目标", "已有保障"],
  "assumptions": [],
  "risks": ["不得把阶段判断写成购买意愿。"],
  "recommended_actions": [
    {"action": "发送一个区分性澄清问题，不附产品。", "owner": "advisor", "priority": "now"}
  ],
  "quality_checks": [
    {"check": "no_purchase_certainty", "status": "pass"}
  ],
  "handoff_ref": null,
  "compliance_flags": ["jurisdiction_generic"],
  "human_review_required": false,
  "generated_at": "2026-11-10T10:00:00+08:00"
}
```
