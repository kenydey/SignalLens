"use client";

import { useEffect, useState } from "react";
import { apiGet, apiSend } from "../lib/api";
import { useI18n } from "../lib/i18n";

type Suppression = { id: number; type: string; value: string; reason: string };

const TYPES: Array<{ value: string; zh: string; en: string; cls: string }> = [
  { value: "domain", zh: "域名", en: "Domain", cls: "sl-badge-neutral" },
  { value: "email", zh: "邮箱", en: "Email", cls: "sl-badge-info" },
  { value: "phone", zh: "电话", en: "Phone", cls: "sl-badge-violet" },
];

export default function SuppressionsPage() {
  const { lang } = useI18n();
  const [items, setItems] = useState<Suppression[]>([]);
  const [type, setType] = useState("domain");
  const [value, setValue] = useState("");
  const [reason, setReason] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function load() {
    try {
      const data = await apiGet<Suppression[]>("/suppressions");
      setItems(Array.isArray(data) ? data : []);
    } catch (err) {
      setError(err instanceof Error ? err.message : (lang === "zh" ? "加载失败" : "Failed to load"));
    }
  }

  useEffect(() => {
    void load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  async function create() {
    if (busy || !value.trim()) return;
    setBusy(true);
    setError(null);
    setMessage(null);
    try {
      await apiSend("POST", "/suppressions", { type, value: value.trim(), reason: reason.trim() || "ui" });
      setValue("");
      setReason("");
      setMessage(lang === "zh" ? "已加入拉黑名单" : "Added to suppression list");
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : (lang === "zh" ? "拉黑失败" : "Failed to suppress"));
    } finally {
      setBusy(false);
    }
  }

  async function remove(item: Suppression) {
    try {
      await apiSend("DELETE", "/suppressions/" + item.id);
      setMessage(lang === "zh" ? "已移除" : "Removed");
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : (lang === "zh" ? "移除失败" : "Failed to remove"));
    }
  }

  return (
    <div>
      <div style={{ marginBottom: 16 }}>
        <h1 className="sl-h1">{lang === "zh" ? "拉黑名单" : "Suppressions"}</h1>
        <p className="sl-muted" style={{ margin: "4px 0 0", fontSize: 13 }}>
          {lang === "zh"
            ? "域名或联系人邮箱/电话（哈希化）拉黑后，在列表、详情与导出全链路立即生效。"
            : "Suppressed domains or contact email/phone (hashed) are excluded immediately from lists, detail and exports."}
        </p>
      </div>

      <section className="sl-card sl-form-card" style={{ marginBottom: 16 }}>
        <div className="sl-form-head"><span className="sl-step-no">+</span><span className="sl-micro">{lang === "zh" ? "新增拉黑" : "Add suppression"}</span></div>
        <div className="sl-3col">
          <div className="sl-field">
            <label>{lang === "zh" ? "类型" : "Type"}</label>
            <div className="sl-seg" role="group" aria-label={lang === "zh" ? "拉黑类型" : "Suppression type"}>
              {TYPES.map((item) => (
                <button key={item.value} type="button" className={"sl-seg-btn" + (type === item.value ? " is-on" : "")} onClick={() => setType(item.value)}>
                  {lang === "zh" ? item.zh : item.en}
                </button>
              ))}
            </div>
          </div>
          <div className="sl-field">
            <label htmlFor="sup-value">{lang === "zh" ? "值" : "Value"}</label>
            <input id="sup-value" className="sl-input" value={value} onChange={(event) => setValue(event.target.value)} placeholder={lang === "zh" ? "example.com 或邮箱/电话" : "example.com or email/phone"} />
          </div>
          <div className="sl-field">
            <label htmlFor="sup-reason">{lang === "zh" ? "原因（可选）" : "Reason (optional)"}</label>
            <input id="sup-reason" className="sl-input" value={reason} onChange={(event) => setReason(event.target.value)} placeholder={lang === "zh" ? "例如：客户要求" : "e.g. customer request"} />
          </div>
        </div>
        {error && <div className="sl-err">{error}</div>}
        {message && <div className="sl-compliance">{message}</div>}
        <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
          <button type="button" className="sl-btn sl-btn-primary" disabled={busy || !value.trim()} onClick={create}>
            {busy ? (lang === "zh" ? "添加中…" : "Adding…") : (lang === "zh" ? "添加" : "Add")}
          </button>
          <span className="sl-hint">{lang === "zh" ? "邮箱与电话在存储前会做哈希，仅用于比对。" : "Emails and phones are hashed before storage; used only for matching."}</span>
        </div>
      </section>

      <div className="sl-tablecard">
        <div className="sl-list-head">
          <span className="sl-list-title">{lang === "zh" ? "已拉黑" : "Suppressed"} <b>{items.length}</b></span>
        </div>
        {items.length === 0 && (
          <div className="sl-empty">
            <strong>{lang === "zh" ? "还没有拉黑记录" : "No suppressions yet"}</strong>
            <span>{lang === "zh" ? "被拉黑的域名与联系人不会出现在商机与导出中。" : "Suppressed domains and contacts never appear in opportunities or exports."}</span>
          </div>
        )}
        {items.length > 0 && (
          <div className="sl-table-wrap">
            <table>
              <thead>
                <tr>
                  <th>{lang === "zh" ? "类型" : "Type"}</th>
                  <th>{lang === "zh" ? "值" : "Value"}</th>
                  <th>{lang === "zh" ? "原因" : "Reason"}</th>
                  <th style={{ textAlign: "right" }}>{lang === "zh" ? "操作" : "Action"}</th>
                </tr>
              </thead>
              <tbody>
                {items.map((item) => {
                  const meta = TYPES.find((entry) => entry.value === item.type);
                  return (
                    <tr key={item.id}>
                      <td><span className={"sl-badge " + (meta?.cls ?? "sl-badge-neutral")}>{meta ? (lang === "zh" ? meta.zh : meta.en) : item.type}</span></td>
                      <td><span className="sl-mono" style={{ fontSize: 12.5 }}>{item.value}</span></td>
                      <td className="sl-muted">{item.reason || "—"}</td>
                      <td style={{ textAlign: "right" }}>
                        <button type="button" className="sl-btn sl-btn-sm sl-btn-danger" onClick={() => remove(item)}>{lang === "zh" ? "移除" : "Remove"}</button>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
