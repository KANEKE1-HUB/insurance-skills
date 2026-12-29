# 共享编排规则：三个 Skill 如何路由与交接

本规则替代「超级保险人」式的独立入口，不新增第四个 Skill。三个公开安装入口保持为：

1. `insurance-growth` — 内容获客与关系经营
2. `insurance-sales` — 客户问答与销售转化
3. `insurance-advisor` — 专业规划与客户服务

## 1. 先判断任务类型

| 用户真正要的 | 主 Skill | 典型信号 |
|---|---|---|
| 做定位、账号、选题、朋友圈/短视频/长文/小红书、获客复盘、触达 | `insurance-growth` | “写一条”“怎么定位”“内容计划”“这条素材能不能发” |
| 理解客户、回复聊天、解释方案、处理异议、筛选、复盘沟通、下一步跟进 | `insurance-sales` | “客户说”“怎么回”“要不要推进”“这段对话什么意思” |
| 养老计算、保单/续保服务、知识库、理赔资料、专业报告、经营决策分析 | `insurance-advisor` | “算一下”“缺口”“续期”“条款依据”“理赔材料”“方案对比” |

### 关键路由

- 计算、条款核对、养老金、现金流、续保、理赔、知识库 → **advisor**。
- 客户情绪、沟通、异议、阶段、销售动作 → **sales**。
- 内容表达、平台改写、受众定位、触达节奏 → **growth**。
- “超级保险人/总入口/我该用哪个” → 用本规则给出一个主 Skill 和最多两个辅助 Skill，不创建新 Skill。

## 2. 四步协作链

```
growth 生成客户线索交接卡
   ↓ handoff.schema.json
sales 识别咨询阶段与信息缺口
   ↓ handoff.schema.json（需要专业计算/条款时）
advisor 生成可核实分析 + 计算/资料清单
   ↓ handoff.schema.json（回到客户解释）
sales 用客户能理解的语言解释，保留证据标签
```

### 2.1 Growth → Sales

输出：

- 标准 `handoff` JSON；
- 线索卡（lead）或线索摘要；
- 客户原始诉求（逐字引用，已脱敏）；
- 同意状态和触达边界；
- 建议首次回复与追问目的。

### 2.2 Sales → Advisor

仅当需要以下内容时交接：

- 产品条款/保证与非保证核对；
- 养老金、现金流、缺口计算；
- 续保/保全/理赔资料流程；
- 需要专业报告或知识库来源。

交接必须包含：已核实事实、未知字段、地区、证据引用、客户同意状态、人工复核要求。

### 2.3 Advisor → Sales

advisor 输出计算或专业分析后，不得直接向客户下销售结论。交接给 sales：

- 客户版解释重点；
- 必须保留的限制与披露；
- 不得简化为承诺的内容；
- 需要客户确认的问题。

## 3. 无法直接调用时

Agent 环境可能不支持 Skill 间调用。此时：

1. 仍然生成完整的 `handoff.schema.json` 对象；
2. 设置 `execution_mode: "manual_handoff"`；
3. 生成 `handoff_summary` 供复制；
4. 明确写“未调用目标 Skill”；
5. 不伪造目标 Skill 的输出、状态或完成时间。

`execution_mode: "direct_call"` 只能在确实调用了目标 Skill 时使用。

## 4. 何时停止协作

出现以下情况时暂停链式推进：

- 同意状态为 `withdrawn`；
- 关键事实缺失且影响结论；
- 资料互相矛盾；
- 涉及核保/理赔/法律/税务/医疗最终结论；
- 地区未知却需要当地具体规则；
- 用户要求操纵、恐吓或误导客户。

输出 `needs_input`、`needs_review` 或 `refused`，并说明补齐或转人工的路径。

## 5. 禁止事项

- 不把四个工作流拆成新的安装入口。
- 不用“路由成功”代替实际业务产出。
- 不把 advisor 的计算结果改写成收益承诺。
- 不把 sales 的客户推断写成事实。
- 不把 growth 的素材重写成虚假案例。
- 不在交接 JSON 中携带姓名、电话、身份证、保单号、健康隐私或凭据。

## 6. 最小交接模板

```json
{
  "handoff_id": "HO-CASE-A-001",
  "case_id": "CASE-A",
  "source_skill": "insurance-growth",
  "target_skill": "insurance-sales",
  "task_intent": "respond_to_inbound_question",
  "jurisdiction": "UNKNOWN",
  "verified_facts": [
    {"claim": "客户询问家庭保单整理，未提供产品文件", "evidence_id": "EV-A-001"}
  ],
  "unknown_fields": ["所在地区", "家庭结构", "现有保障", "预算范围"],
  "evidence_refs": ["EV-A-001"],
  "consent_status": "inferred_limited",
  "recommended_next_action": "用开放式问题确认地区与咨询目标，不推荐具体产品",
  "human_review_required": false,
  "execution_mode": "manual_handoff",
  "handoff_summary": "未调用 insurance-sales。请把本卡交给销售工作流：先确认地区与目标，不预设购买意愿。",
  "created_at": "2026-11-10T10:00:00+08:00"
}
```
