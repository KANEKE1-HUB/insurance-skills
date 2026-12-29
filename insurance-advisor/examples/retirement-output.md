# 退休现金流与缺口报告（确定性模型）

**模型**：retirement-cashflow/1.0.0 ｜ **地区**：CN_MAINLAND ｜ **币种**：CNY ｜ **基准日**：2026-11-10

## 结论摘要

- 基准情景规划年龄：45–85 岁（含终点）。
- 退休后年数：26 年。
- 生命周期支出（名义）：6,258,682.89 CNY。
- 来源收入（名义）：2,161,075.35 CNY。
- 资产提款（名义）：722,212.13 CNY。
- 未覆盖缺口（名义）：3,375,395.41 CNY。
- 资金覆盖比：46.07%。
- 首次缺口年龄：60；资产耗尽年龄：67。

## 关键假设

- Annual, nominal amounts; the planning horizon includes planning_end_age.
- Retirement spending starts at retirement_age. Spending at age a = annual_spending_today * (1 + inflation)^(a - current_age) * spending_multiplier.
- Each source amount at age a = annual_amount_today * (1 + source_growth_rate)^(a - current_age), counted only while start_age <= a <= end_age.
- Cashflows and withdrawals occur at the start of each year; remaining assets then grow at net_return = annual_return * (1 - tax_rate).
- Assets are withdrawn in the stated order. If they are insufficient, the unmet amount is a shortfall and is never financed by an implicit loan.
- A cash surplus is added to the first asset in withdrawal_order before growth.
- No product fees, surrender penalties, income tax, healthcare shocks, bequest targets, or jurisdiction-specific pension formulas are modelled.

## 警告与限制

- No statutory pension formula is applied. Input source amounts are assumptions, not a social-insurance determination.
- Source 'social_pension_assumption' is illustrative_input; its amounts are not guaranteed.
- Source 'part_time_income' is non_guaranteed; its amounts are not guaranteed.

## 情景比较

| 情景 | 支出倍数 | 通胀 | 终点年龄 | 生命周期缺口 | 未覆盖缺口 | 覆盖比 | 耗尽年龄 |
|---|---:|---:|---:|---:|---:|---:|---:|
| base | 1.00 | 2.50% | 85 | 4,097,607.54 CNY | 3,375,395.41 CNY | 46.07% | 67 |
| conservative | 1.10 | 3.50% | 85 | 6,975,153.72 CNY | 6,384,614.27 CNY | 30.12% | 64 |
| stress | 1.20 | 4.50% | 90 | 15,884,163.58 CNY | 15,384,163.58 CNY | 14.75% | 62 |

## 基准情景逐年现金流

| 年龄 | 支出 | 来源收入 | 缺口 | 资产提款 | 未覆盖 | 盈余 | 年末资产 |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 45 | 0.00 CNY | 0.00 CNY | 0.00 CNY | 0.00 CNY | 0.00 CNY | 0.00 CNY | 510,000.00 CNY |
| 46 | 0.00 CNY | 0.00 CNY | 0.00 CNY | 0.00 CNY | 0.00 CNY | 0.00 CNY | 520,200.00 CNY |
| 47 | 0.00 CNY | 0.00 CNY | 0.00 CNY | 0.00 CNY | 0.00 CNY | 0.00 CNY | 530,604.00 CNY |
| 48 | 0.00 CNY | 0.00 CNY | 0.00 CNY | 0.00 CNY | 0.00 CNY | 0.00 CNY | 541,216.08 CNY |
| 49 | 0.00 CNY | 0.00 CNY | 0.00 CNY | 0.00 CNY | 0.00 CNY | 0.00 CNY | 552,040.40 CNY |
| 50 | 0.00 CNY | 0.00 CNY | 0.00 CNY | 0.00 CNY | 0.00 CNY | 0.00 CNY | 563,081.21 CNY |
| 51 | 0.00 CNY | 0.00 CNY | 0.00 CNY | 0.00 CNY | 0.00 CNY | 0.00 CNY | 574,342.83 CNY |
| 52 | 0.00 CNY | 0.00 CNY | 0.00 CNY | 0.00 CNY | 0.00 CNY | 0.00 CNY | 585,829.69 CNY |
| 53 | 0.00 CNY | 0.00 CNY | 0.00 CNY | 0.00 CNY | 0.00 CNY | 0.00 CNY | 597,546.28 CNY |
| 54 | 0.00 CNY | 0.00 CNY | 0.00 CNY | 0.00 CNY | 0.00 CNY | 0.00 CNY | 609,497.21 CNY |
| 55 | 0.00 CNY | 0.00 CNY | 0.00 CNY | 0.00 CNY | 0.00 CNY | 0.00 CNY | 621,687.15 CNY |
| 56 | 0.00 CNY | 0.00 CNY | 0.00 CNY | 0.00 CNY | 0.00 CNY | 0.00 CNY | 634,120.90 CNY |
| 57 | 0.00 CNY | 0.00 CNY | 0.00 CNY | 0.00 CNY | 0.00 CNY | 0.00 CNY | 646,803.32 CNY |
| 58 | 0.00 CNY | 0.00 CNY | 0.00 CNY | 0.00 CNY | 0.00 CNY | 0.00 CNY | 659,739.38 CNY |
| 59 | 0.00 CNY | 0.00 CNY | 0.00 CNY | 0.00 CNY | 0.00 CNY | 0.00 CNY | 672,934.17 CNY |
| 60 | 173,795.78 CNY | 94,829.07 CNY | 78,966.71 CNY | 78,966.71 CNY | 0.00 CNY | 0.00 CNY | 605,846.81 CNY |
| 61 | 178,140.67 CNY | 95,177.36 CNY | 82,963.32 CNY | 82,963.32 CNY | 0.00 CNY | 0.00 CNY | 533,341.16 CNY |
| 62 | 182,594.19 CNY | 95,529.13 CNY | 87,065.06 CNY | 87,065.06 CNY | 0.00 CNY | 0.00 CNY | 455,201.63 CNY |
| 63 | 187,159.05 CNY | 95,884.42 CNY | 91,274.62 CNY | 91,274.62 CNY | 0.00 CNY | 0.00 CNY | 371,205.54 CNY |
| 64 | 191,838.02 CNY | 96,243.27 CNY | 95,594.75 CNY | 95,594.75 CNY | 0.00 CNY | 0.00 CNY | 281,123.01 CNY |
| 65 | 196,633.97 CNY | 96,605.70 CNY | 100,028.27 CNY | 100,028.27 CNY | 0.00 CNY | 0.00 CNY | 184,716.63 CNY |
| 66 | 201,549.82 CNY | 96,971.76 CNY | 104,578.06 CNY | 104,578.06 CNY | 0.00 CNY | 0.00 CNY | 81,741.34 CNY |
| 67 | 206,588.57 CNY | 97,341.48 CNY | 109,247.09 CNY | 81,741.34 CNY | 27,505.76 CNY | 0.00 CNY | 0.00 CNY |
| 68 | 211,753.28 CNY | 97,714.89 CNY | 114,038.39 CNY | 0.00 CNY | 114,038.39 CNY | 0.00 CNY | 0.00 CNY |
| 69 | 217,047.11 CNY | 98,092.04 CNY | 118,955.07 CNY | 0.00 CNY | 118,955.07 CNY | 0.00 CNY | 0.00 CNY |
| 70 | 222,473.29 CNY | 98,472.96 CNY | 124,000.33 CNY | 0.00 CNY | 124,000.33 CNY | 0.00 CNY | 0.00 CNY |
| 71 | 228,035.12 CNY | 98,857.69 CNY | 129,177.43 CNY | 0.00 CNY | 129,177.43 CNY | 0.00 CNY | 0.00 CNY |
| 72 | 233,736.00 CNY | 99,246.27 CNY | 134,489.74 CNY | 0.00 CNY | 134,489.74 CNY | 0.00 CNY | 0.00 CNY |
| 73 | 239,579.40 CNY | 99,638.73 CNY | 139,940.67 CNY | 0.00 CNY | 139,940.67 CNY | 0.00 CNY | 0.00 CNY |
| 74 | 245,568.89 CNY | 100,035.12 CNY | 145,533.77 CNY | 0.00 CNY | 145,533.77 CNY | 0.00 CNY | 0.00 CNY |
| 75 | 251,708.11 CNY | 100,435.47 CNY | 151,272.64 CNY | 0.00 CNY | 151,272.64 CNY | 0.00 CNY | 0.00 CNY |
| 76 | 258,000.81 CNY | 60,000.00 CNY | 198,000.81 CNY | 0.00 CNY | 198,000.81 CNY | 0.00 CNY | 0.00 CNY |
| 77 | 264,450.83 CNY | 60,000.00 CNY | 204,450.83 CNY | 0.00 CNY | 204,450.83 CNY | 0.00 CNY | 0.00 CNY |
| 78 | 271,062.10 CNY | 60,000.00 CNY | 211,062.10 CNY | 0.00 CNY | 211,062.10 CNY | 0.00 CNY | 0.00 CNY |
| 79 | 277,838.66 CNY | 60,000.00 CNY | 217,838.66 CNY | 0.00 CNY | 217,838.66 CNY | 0.00 CNY | 0.00 CNY |
| 80 | 284,784.62 CNY | 60,000.00 CNY | 224,784.62 CNY | 0.00 CNY | 224,784.62 CNY | 0.00 CNY | 0.00 CNY |
| 81 | 291,904.24 CNY | 60,000.00 CNY | 231,904.24 CNY | 0.00 CNY | 231,904.24 CNY | 0.00 CNY | 0.00 CNY |
| 82 | 299,201.84 CNY | 60,000.00 CNY | 239,201.84 CNY | 0.00 CNY | 239,201.84 CNY | 0.00 CNY | 0.00 CNY |
| 83 | 306,681.89 CNY | 60,000.00 CNY | 246,681.89 CNY | 0.00 CNY | 246,681.89 CNY | 0.00 CNY | 0.00 CNY |
| 84 | 314,348.94 CNY | 60,000.00 CNY | 254,348.94 CNY | 0.00 CNY | 254,348.94 CNY | 0.00 CNY | 0.00 CNY |
| 85 | 322,207.66 CNY | 60,000.00 CNY | 262,207.66 CNY | 0.00 CNY | 262,207.66 CNY | 0.00 CNY | 0.00 CNY |

## 公式

- `spending_nominal` = `annual_spending_today * (1 + inflation)^(age - current_age) * spending_multiplier`
- `source_income_nominal` = `annual_amount_today * (1 + growth_rate)^(age - current_age)`
- `annual_gap` = `max(0, spending_nominal - source_income_nominal)`
- `asset_growth` = `balance_after_flows * (1 + annual_return * (1 - tax_rate))`
- `funded_ratio` = `(lifetime_spending - lifetime_shortfall) / lifetime_spending`

## 重要限制

- This is a scenario model, not an insurer quote, statutory pension determination, investment forecast, or tax calculation.
- All source amounts and returns are inputs. Verify them against official or contractual documents before use.
- The model does not recommend products or make suitability decisions.

> 本报告是情景计算，不是保险公司报价、社保核定、收益承诺或税务/法律意见。所有来源金额、收益率与支出均为输入假设；请以合同、官方文件和持牌专业人士意见为准。
