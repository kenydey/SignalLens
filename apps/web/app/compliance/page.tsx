"use client";

export default function CompliancePage() {
  return (
    <div>
      <h1>合规说明</h1>
      <div className="card">
        <h3>证据底线</h3>
        <p>无 Evidence 不生成商机；每条证据都有来源 URL、fetched_at、content_hash 与原文摘录。live 与 fixture 显式隔离，缺 key 绝不静默用 mock。</p>
        <h3>联系人与隐私</h3>
        <p>仅为合格公司补全公开的业务联系人、邮箱与电话；每个值绑定 Evidence；禁止猜测邮箱/号码、采集私人生活信息或自动外联。缺省显示“未找到”。</p>
        <h3>suppression</h3>
        <p>域名与联系人邮箱/电话（哈希化）拉黑后，在列表、详情、CSV、Excel 与 webhook 全链路立即生效。</p>
        <h3>审计包</h3>
        <p>合规包 ZIP 含 manifest.json（total_matched/exported_rows/truncated）与 summary.md，不包含密钥或内部 prompt。</p>
        <h3>数据与访问</h3>
        <p>数据保存在本地 SQLite（data/），仅绑定 127.0.0.1；写操作、导出与 webhook 触发需要本地会话 Token 与严格 Origin 校验。</p>
      </div>
    </div>
  );
}
