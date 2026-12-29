# 续保与缴费提醒清单

**案例**：CASE-RENEW-DEMO ｜ **标签**：DEMO-MED-001 ｜ **地区**：GENERAL ｜ **基准日**：2026-11-10

## 时间线

| 节点 | 日期 | 距基准日 | 状态 |
|---|---:|---:|---|
| 首次服务提醒（按配置提前天数） | 2026-11-15 | 5 天 | 未到 |
| 缴费日 | 2026-12-10 | 30 天 | 未到 |
| 续期日/保障周年日 | 2026-12-15 | 35 天 | 未到 |
| 宽限期截止（按缴费日推算） | 2027-01-09 | 60 天 | 未到 |

## 核对清单

- [ ] 合同中的续保/续期条款（是否保证续保、是否需核保）
- [ ] 本期保费金额与费率变化通知
- [ ] 扣款账户或缴费渠道是否仍有效
- [ ] 保障期间、等待期与责任是否连续
- [ ] 客户同意接收提醒的方式与频率
- [ ] 提醒内容不含保单号、证件号、健康信息
- [ ] 宽限期/中止/复效条款

## 风险与未确认

- renewal_terms_unverified
- premium_and_rate_change_unverified
- documents_not_verified

## 客户沟通草稿（发送前人工核对）

**首次提醒**

提醒：你的保单服务节点临近。为避免遗漏，请核对本期缴费日期、缴费渠道和保障期间。具体续保条件、保费是否变化及保障是否延续，以合同和保险公司书面通知为准；本提醒不构成续保承诺。

**缴费确认**

如你已完成缴费，请通过保险公司官方渠道确认到账；不要向任何人提供密码、验证码或完整银行卡信息。

## 重要说明

This checklist only arranges reminders and document checks. It does not confirm renewal, premium, underwriting, coverage continuation, or payment. Verify the current contract, insurer notice, and applicable rules before communicating or acting.
- Grace deadline is computed from the payment date because contract terms were not supplied to the script.
- No policy number, identity number, health record, or payment credential is needed or accepted.
- Contact must respect the recorded consent and any opt-out request.
