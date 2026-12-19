# ADR-0002：live 与 fixture 显式隔离

状态：Accepted  
日期：2026-12-19

## 背景
缺少真实来源或付费 key 时，静默使用 mock 会污染用户判断。

## 决策
- 运行模式强制二选一：`mode=live` 与 `mode=fixture`。
- fixture 只允许显式选择且不触网；live 无可用来源时明确失败，不退回 mock。
- 每条证据带 `provenance`，UI、CSV、Excel、webhook 全链路显示。

## 后果
- 演示数据始终可辨识；测试和评估可复现。