# ADR-0006：本地会话 Token + 严格 Origin 防护

状态：Accepted  
日期：2026-12-19

## 背景
仅绑定 127.0.0.1 能阻止外网直接访问，但本机恶意网页仍可能发起 CSRF 或端口探测。

## 决策
- 首次启动生成随机 local session token，存于权限受限的数据目录。
- 写操作、导出、webhook 触发校验 `X-SignalLens-Token` 与严格 Origin；页面经 `/bootstrap` 注入 token。
- README 说明数据目录权限建议（Windows ACL / macOS 权限）。

## 后果
- 本地环回具备最低限度的防跨站探测能力；多用户版本仍需正式认证与授权。