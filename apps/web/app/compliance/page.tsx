"use client";

import { useEffect, useState } from "react";
import { apiGet } from "../lib/api";
import { useI18n } from "../lib/i18n";

type Section = { id: string; zh: string; en: string; bodyZh: string; bodyEn: string };

const SECTIONS: Section[] = [
  {
    id: "evidence",
    zh: "证据底线",
    en: "Evidence bottom line",
    bodyZh: "无 Evidence 不生成商机；每条证据都有来源 URL、fetched_at、content_hash 与原文摘录。live 与 fixture 显式隔离，缺 key 绝不静默用 mock。",
    bodyEn: "No Evidence, no opportunity. Every evidence item carries a source URL, fetched_at, content_hash and the verbatim excerpt. live and fixture modes are explicitly separated; a missing key never silently falls back to mock data.",
  },
  {
    id: "contacts",
    zh: "联系人与隐私",
    en: "Contacts & privacy",
    bodyZh: "仅为合格公司补全公开的业务联系人、邮箱与电话；每个值绑定 Evidence；禁止猜测邮箱/号码、采集私人生活信息或自动外联。缺省显示“未找到”。",
    bodyEn: "Only public business contacts, emails and phones are attached to qualified companies; every value is bound to Evidence. We never guess emails/numbers, never collect private-life information and never auto-contact anyone. Missing means “not found”.",
  },
  {
    id: "suppression",
    zh: "suppression（拉黑名单）",
    en: "Suppression",
    bodyZh: "域名与联系人邮箱/电话（哈希化）拉黑后，在列表、详情、CSV、Excel 与 webhook 全链路立即生效。",
    bodyEn: "Once a domain or a contact email/phone (hashed) is suppressed, it takes effect immediately across lists, details, CSV, Excel and webhooks.",
  },
  {
    id: "audit",
    zh: "审计包",
    en: "Compliance pack",
    bodyZh: "合规包 ZIP 含 manifest.json（total_matched/exported_rows/truncated）与 summary.md，不包含密钥或内部 prompt。",
    bodyEn: "The compliance pack ZIP contains manifest.json (total_matched / exported_rows / truncated) and summary.md. It contains no keys and no internal prompts.",
  },
  {
    id: "data",
    zh: "数据与访问",
    en: "Data & access",
    bodyZh: "数据保存在本地 SQLite（data/），仅绑定 127.0.0.1；写操作、导出与 webhook 触发需要本地会话 Token 与严格 Origin 校验。",
    bodyEn: "Data lives in a local SQLite file (data/) bound to 127.0.0.1 only. Writes, exports and webhook triggers require the local session token and strict Origin checks.",
  },
];

export default function CompliancePage() {
  const { lang } = useI18n();
  const [capabilities, setCapabilities] = useState<Record<string, boolean> | null>(null);
  useEffect(() => {
    apiGet<Record<string, boolean>>("/capabilities").then(setCapabilities).catch(() => setCapabilities(null));
  }, []);
  return (
    <div>
      <div style={{ marginBottom: 16 }}>
        <h1 className="sl-h1">{lang === "zh" ? "合规说明" : "Compliance"}</h1>
        <p className="sl-muted" style={{ margin: "4px 0 0", fontSize: 13 }}>
          {lang === "zh" ? "见微的产品边界与数据承诺。" : "SignalLens product boundaries and data commitments."}
        </p>
      </div>
      {capabilities && (
        <section className="sl-card" style={{ marginBottom: 14 }}>
          <div className="sl-micro" style={{ marginBottom: 8 }}>{lang === "zh" ? "能力声明（GET /capabilities）" : "Capability declarations (GET /capabilities)"}</div>
          <div className="sl-chipwrap">
            {Object.entries(capabilities).map(([name, enabled]) => (
              <span key={name} className={"sl-badge " + (enabled ? "sl-badge-ok" : "sl-badge-neutral")}>
                {name} · {enabled ? (lang === "zh" ? "启用" : "on") : (lang === "zh" ? "禁用" : "off")}
              </span>
            ))}
          </div>
          <p className="sl-hint" style={{ margin: "8px 0 0" }}>
            {lang === "zh" ? "找人、找邮箱、找电话与邮箱验证类能力始终关闭；只提供官网公开业务联系方式补充。" : "People/email/phone discovery and email verification are always off; only public website business contacts are supported."}
          </p>
        </section>
      )}
      <div className="sl-compliance-grid">
        <aside className="sl-toc" aria-label={lang === "zh" ? "目录" : "Contents"}>
          <div className="sl-micro" style={{ marginBottom: 8 }}>{lang === "zh" ? "目录" : "Contents"}</div>
          {SECTIONS.map((section, index) => (
            <a key={section.id} href={"#" + section.id} className="sl-toc-link">
              <span className="sl-toc-no">{String(index + 1).padStart(2, "0")}</span>
              {lang === "zh" ? section.zh : section.en}
            </a>
          ))}
        </aside>
        <div style={{ display: "flex", flexDirection: "column", gap: 14, minWidth: 0 }}>
          {SECTIONS.map((section, index) => (
            <section key={section.id} id={section.id} className="sl-card">
              <div className="sl-form-head" style={{ marginBottom: 8 }}>
                <span className="sl-step-no">{String(index + 1).padStart(2, "0")}</span>
                <h2 className="sl-h2">{lang === "zh" ? section.zh : section.en}</h2>
              </div>
              <p style={{ margin: 0, fontSize: 13.5, color: "var(--sl-ink-2)", lineHeight: 1.75 }}>
                {lang === "zh" ? section.bodyZh : section.bodyEn}
              </p>
            </section>
          ))}
        </div>
      </div>
    </div>
  );
}
