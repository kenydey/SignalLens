# ADR-0003：规则优先，LLM 仅做受约束解释与 ±5 重排

状态：Accepted  
日期：2026-12-19

## 背景
LLM 直接决定资格或分数会引入幻觉与不可复现。

## 决策
- 资格门槛、基础分、置信度和 buying_stage 由版本化规则决定。
- LLM 只生成带 evidence_id 引用的解释，并可做 −5…+5 重排；不新增证据/URL，不决定 suppression。
- 无 key、超时或 JSON 校验失败时回退规则模板并标记 `generated_by=rules`。
- 引文校验采用空白/全半角标点归一化后的子串匹配并回填偏移。

## 后果
- 结果可重放、可审计；对 prompt injection 具备确定性防护。