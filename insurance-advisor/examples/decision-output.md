# 经营决策矩阵

**决策问题**：在有限人力下选择客户服务试点方案（虚构）
**基准日**：2026-11-10 ｜ **权重已确认**：否

## 标准与权重

| 标准 | 权重 | 方向 | 可验证指标 |
|---|---:|---|---|
| 启动成本 | 0.3 | 越低越好 | 前 4 周实际支出（CNY） |
| 学习速度 | 0.5 | 越高越好 | 2 周内完成的合格澄清访谈数 |
| 交付与合规返工 | 0.2 | 越低越好 | 需人工返工的事项数 |

## 结果

| 排名 | 方案 | 加权分 | 等权分 | 硬约束 |
|---:|---|---:|---:|---|
| 1 | 小范围试点 | 0.5000 | 0.6667 | 通过 |
| 2 | 直接扩张 | 0.5000 | 0.3333 | 违反：超过现有交付人力 |

## 警告

- Weights were not confirmed by the decision-maker. Treat the ranking as a draft and run a sensitivity discussion.
- Hard constraint violations: pilot_b. Do not select these without an explicit exception.

## 不可量化因素

- 团队学习意愿
- 客户隐私审查时间

## 限制

- Scores and weights are subjective inputs; the model does not validate them.
- Hard constraints must be checked against real evidence, not assumed.
- Do not use protected traits, fortune-telling, or unverifiable predictions as criteria.

> This weighted matrix organises explicit judgments. It is not a recommendation, forecast, suitability decision, or substitute for accountable human judgment.
