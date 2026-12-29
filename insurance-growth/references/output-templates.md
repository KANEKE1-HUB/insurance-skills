# 输出模板

## 1. 完整内容任务（Markdown）

```markdown
# 内容任务：{{title}}

**地区**：{{jurisdiction}} ｜ **读者**：{{audience}} ｜ **用途**：{{public/private/internal}}
**同意状态**：{{consent_status}} ｜ **制作时间预算**：{{minutes}} 分钟

## 结论
{{能交付什么、不能确认什么、是否需要人工核对}}

## 事实台账
| ID | 事实/客户原话 | 来源类型 | 来源与日期 | 置信度 | 使用限制 |
|---|---|---|---|---|---|
| EV-G-001 |  |  |  |  |  |

## 假设与验证
- 假设：...｜依据：...｜置信度：...｜验证问题：...

## 定位/策略
- 目标读者：
- 核心问题：
- 交付物：
- 不做什么：
- 验证指标：

## 平台版本
### 朋友圈
**开头**：...
**正文**：...
**承接**：...
**事实引用**：EV-G-001

### 视频号/短视频
**时长**：...
**口播**：...
**画面**：...
**承接**：...
**事实引用**：...

### 小红书/图文
**标题**：...
**正文**：...
**版式**：...
**互动**：...
**事实引用**：...

## 发布前检查
- [ ] 来源与日期
- [ ] 保证/非保证
- [ ] 隐私与授权
- [ ] 禁用承诺
- [ ] 平台规则

## 需人工确认
- ...
```

## 2. 内容质量检查输入 JSON

用于 `scripts/content_quality.py`：

```json
{
  "task_id": "TASK-G-EXAMPLE",
  "case_id": "CASE-G-EXAMPLE",
  "jurisdiction": "UNKNOWN",
  "audience": "30-45 岁双职工家庭",
  "source_facts": [
    {
      "fact_id": "EV-G-001",
      "statement": "医疗险与意外险的保障范围不同，具体以合同条款为准。",
      "source_ref": "general-insurance-concept",
      "as_of": "2026-11-10",
      "verified": true
    }
  ],
  "platforms": {
    "moments": {
      "title": "先分清，再整理",
      "body": "整理旧保单时，先把医疗险和意外险分开看。它们解决的问题不同，具体责任要以合同为准。先列出家里每个人已有的保障，再决定是否需要补充。",
      "cta": "如果需要目录模板，可以留言；不需要个人信息。",
      "fact_refs": ["EV-G-001"]
    },
    "short_video": {
      "title": "医疗险不等于意外险",
      "body": "医疗险和意外险经常被混在一起。先看保障对象，再看触发条件。拿一张纸，把家里每个人的已有保障列出来，具体责任回到合同核对。",
      "cta": "先收藏这张清单，整理完再决定下一步。",
      "fact_refs": ["EV-G-001"]
    },
    "xiaohongshu": {
      "title": "保单整理先分清这两类保障",
      "body": "很多人整理保单时，会把医疗险和意外险当成同一类。可以按四步做：一，按人分组；二，写清保障责任；三，标出缴费时间；四，把不确定的条款记下来。具体责任以合同为准，不构成个体建议。",
      "cta": "你整理保单时最常卡在哪一步？",
      "fact_refs": ["EV-G-001"]
    }
  },
  "prohibited_scan": true
}
```

## 3. 内容质量检查输出 JSON

```json
{
  "task_id": "TASK-G-EXAMPLE",
  "status": "pass",
  "platforms_checked": ["moments", "short_video", "xiaohongshu"],
  "errors": [],
  "warnings": [],
  "metrics": {
    "pairwise_similarity": {"moments|short_video": 0.18},
    "fact_refs": {"moments": ["EV-G-001"]}
  },
  "limits": "Deterministic checks only. Human source and compliance review still required."
}
```

## 4. 线索交接摘要

```markdown
交接卡 HO-CASE-001（CASE-001）
从 insurance-growth 到 insurance-sales
地区：UNKNOWN｜同意状态：inferred_limited
任务：respond_to_inbound_question
已核实事实：
- 对方主动询问家庭保单整理，但未提供产品文件 [EV-G-010]
未知字段：地区、家庭结构、已有保障、预算范围
建议下一步：先确认地区与目标，不预设购买意愿
执行方式：manual_handoff
人工复核：暂不需要
注意：目标 Skill 未被自动调用；请将 JSON 与摘要一并交接。
```

对应 JSON 必须通过 `references/contracts/handoff.schema.json`。

## 5. Task Result JSON 骨架

```json
{
  "task_id": "TASK-G-001",
  "case_id": "CASE-G-001",
  "skill": "insurance-growth",
  "status": "completed",
  "jurisdiction": "UNKNOWN",
  "summary": "已生成三平台草稿，事实台账 1 条；产品与地区规则未核实。",
  "facts": [
    {"claim": "医疗险与意外险保障范围不同，具体以合同为准。", "evidence_ref": "EV-G-001", "confidence": "high"}
  ],
  "inferences": [],
  "missing_inputs": [],
  "assumptions": ["平台字数上限按编辑建议处理，发布前需查当期规则。"],
  "risks": ["未提供具体产品与地区，不能输出个体建议。"],
  "recommended_actions": [
    {"action": "人工核对事实台账与平台规则后再发布。", "owner": "advisor", "priority": "now"}
  ],
  "quality_checks": [
    {"check": "prohibited_claims", "status": "pass"}
  ],
  "handoff_ref": null,
  "compliance_flags": ["jurisdiction_generic"],
  "human_review_required": false,
  "generated_at": "2026-11-10T10:00:00+08:00"
}
```
