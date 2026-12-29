# 退休养老规划与确定性现金流

## 1. 能力边界

本模型回答：

- 在给定支出、通胀、收入来源、资产和收益假设下，逐年龄的现金流如何？
- 何时出现年度缺口？资产何时可能耗尽？累计未覆盖缺口多少？
- 支出上升、通胀上升、收益下降、寿命延长时，结果如何变化？

本模型**不**回答：

- 社保养老金官方核定金额；
- 具体产品收益、分红、结算利率、现金价值；
- 税务、法律、医疗、照护费用的专业结论；
- 应该买哪个产品；
- 任何保证收益或保证领取。

社保/年金金额必须作为输入假设，不能由本模型推算成官方结果。

## 2. 输入字段

```json
{
  "case_id": "CASE-RET-001",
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
      "name": "social_pension_input",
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
  "withdrawal_order": ["savings"],
  "assumptions": {
    "spending_includes_healthcare": false,
    "bequest_target": 0
  }
}
```

### 字段说明

| 字段 | 单位/范围 | 说明 |
|---|---|---|
| `current_age` | 整数 18–120 | 计算起点 |
| `retirement_age` | 整数，≥当前年龄 | 退休支出开始年龄 |
| `planning_end_age` | 整数，≥退休年龄 | 含终点年龄 |
| `annual_spending_today` | 正数，币种单位/年 | 当前口径的退休年支出；不含未列明项目 |
| `inflation_rate` | -0.20–0.50 | 支出通胀；负值代表通缩假设 |
| `sources[].annual_amount_today` | ≥0 | 按当前币种和当前口径输入的**假设** |
| `sources[].growth_rate` | -0.20–0.30 | 来源自身的名义增长率 |
| `start_age`/`end_age` | 18–120 | 来源覆盖期间，含端点 |
| `assets[].balance_today` | ≥0 | 当前可动用资产 |
| `annual_return` | -0.50–0.50 | 非保证年化收益假设 |
| `tax_rate` | 0–1 | 对收益的有效税率简化 |
| `withdrawal_order` | 资产名列表 | 必须覆盖所有资产一次 |
| `currency` | 明确代码 | 不得混用不同币种而不换算 |

## 3. 计算公式

### 3.1 退休支出

```
spending(age) = annual_spending_today
                × (1 + inflation_rate)^(age - current_age)
                × spending_multiplier
```

- 只在 `age ≥ retirement_age` 时计入。
- 金额为**名义金额**（当年币值）。
- `spending_multiplier` 在基准情景为 1，保守/压力情景为 1.10/1.20（可覆盖）。

### 3.2 来源收入

```
source_income(age) = annual_amount_today
                     × (1 + source_growth_rate)^(age - current_age)
```

- 仅当 `start_age ≤ age ≤ end_age` 时计入。
- 不自动把社保、分红、租金等视为保证收入。
- 不同来源的 `certainty` 必须保留。

### 3.3 年度缺口

```
gap(age) = max(0, spending(age) - total_source_income(age))
surplus(age) = max(0, total_source_income(age) - spending(age))
```

### 3.4 资产

模型采用“年初现金流、年末计收益”的约定：

```
if surplus: add surplus to first asset in withdrawal_order
if gap: withdraw from assets in order until gap covered
shortfall = remaining unmet gap after all assets are zero
for each asset:
    net_return = annual_return × (1 - tax_rate) + scenario_return_delta
    ending_balance = max(0, balance_after_flows × (1 + net_return))
```

- 资产不足时，缺口不自动变成贷款；记为 `shortfall`。
- 不建模产品费用、退保惩罚、所得税、医疗突发、遗产目标。
- 资产全部为同一币种；多币种需先换算并注明日期。

### 3.5 覆盖比

```
funded_ratio = (lifetime_spending - lifetime_shortfall) / lifetime_spending
```

- 1.00 表示在模型假设内无未覆盖缺口。
- 大于 0 的 `lifetime_shortfall` 表示资产和来源收入不足。
- 覆盖比不是收益率，也不是成功率；它依赖全部假设。

## 4. 默认情景

| 情景 | 支出倍数 | 通胀调整 | 收益调整 | 终点年龄 |
|---|---:|---:|---:|---:|
| base | 1.00 | 0 | 0 | 输入值 |
| conservative | 1.10 | +1.0pp | -1.0pp | +0 |
| stress | 1.20 | +2.0pp | -2.0pp | +5 年 |

可在输入 `scenarios.conservative` / `scenarios.stress` 覆盖修饰项。`base` 不允许修改，避免“基准”被悄悄调参。

`end_age_delta` 使压力情景的终点年龄延长，但不是寿命预测；它只是“如果活得更久”的敏感性测试。

## 5. 输出字段

- `inputs`：输入快照。
- `model_conventions`：时间、名义/实际、提款顺序、收益计算等约定。
- `formulas`：可审计公式。
- `scenario_definitions`：每个情景的修饰项。
- `scenarios.<name>.summary`：
  - 生命周期支出、来源收入、缺口、资产提款、未覆盖缺口；
  - 覆盖比、首次缺口年龄、资产耗尽年龄、未覆盖年数；
  - 期末资产、资产期末余额。
- `scenarios.<name>.yearly`：逐年龄现金流表，含来源明细。
- `warnings`：地区、币种、非保证来源、日期截断等。
- `limits`：模型限制。

## 6. 边界测试

必须测试：

- 退休年龄等于当前年龄；
- 退休年龄等于规划终点；
- 零通胀、零收益、零来源收入；
- 资产余额为 0；
- 宽限期/年龄非法输入；
- 重复运行结果完全一致；
- 压力情景下缺口不减少；
- `withdrawal_order` 重复或遗漏资产时报错。

## 7. 解读与报告

报告必须写：

1. 币种与名义金额口径；
2. 全部假设；
3. 基准与压力情景；
4. 首次缺口年龄、耗尽年龄、未覆盖缺口；
5. 哪些来源是保证/非保证/假设；
6. 哪些项目未建模（税、费用、医疗、照护、遗产）；
7. 人工复核点。

结论句式：

> 在输入与假设不变的前提下，基准情景显示 [年龄] 开始出现年度缺口，资产预计在 [年龄] 耗尽，生命周期未覆盖缺口为 [金额]。这不是社保核定、产品报价或收益承诺；若支出、通胀、收益或寿命假设变化，结果会改变。

## 8. 地区适配

- `CN_MAINLAND`：不自动套用社保计发公式；社保金额是输入。
- `HK`：不自动套用强积金/职业退休计划；金额是输入。
- `GENERAL`：仅通用模型。
- `UNKNOWN`：先询问地区；可做通用演示，但必须提示不适用当地规则。

不同地区、币种、税务和制度不得直接相加或比较。外币资产需单独换算并注明汇率日期。

## 9. 不做什么

- 不推荐具体产品、缴费计划或资产配置。
- 不承诺收益或“退休无忧”。
- 不把非保证来源计入保证收入。
- 不把模型结果当成保险公司/社保机构核定。
- 不用命理、星座或不可验证判断决定退休年龄或资产配置。
