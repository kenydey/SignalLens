# ADR-0005：首发来源分 Tier-0 必过 / Tier-1 可降级

状态：Accepted  
日期：2026-12-19

## 背景
中文官方站点存在反爬、验证码、接口权限与格式碎片化，全部纳入必过门禁会阻塞交付。

## 决策
- Tier-0 必过：CNINFO 公告、Google News RSS、公开 ATS 职位板（已知 board）、公司公开主页/技术栈检测。
- Tier-1 可降级：中国政府采购网/公共资源交易、SEC EDGAR（按目标主体）、经审核中文财经/行业媒体 allowlist。
- Tier-1 单站失败记录 `provider_warning` 与降级原因，不阻塞阶段 3 验收；必须保留 adapter 契约与脱敏录制 fixture。

## 后果
- 核心闭环进度稳定；单站条款变化影响局部覆盖而非整体验收。