"use client";

import Link from "next/link";
import { useState } from "react";
import { apiSend } from "../../lib/api";
import { useI18n } from "../../lib/i18n";

type Issue = { check?: string; category?: string; passed?: boolean; severity?: string; message?: string; recommendation?: string; score_impact?: number };
type HealthResult = {
  url?: string; score?: number; max_score?: number; grade?: string;
  checks_passed?: number; checks_failed?: number; issues?: Issue[];
  evidence?: unknown[]; error?: string;
};

const SEV_CLASS: Record<string, string> = { error: "sl-badge-err", warning: "sl-badge-warn", notice: "sl-badge-neutral", pass: "sl-badge-ok" };

export default function HealthToolPage() {
  const { lang } = useI18n();
  const [url, setUrl] = useState("");
  const [result, setResult] = useState<HealthResult | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function check() {
    if (loading || !url.trim()) return;
    setLoading(true);
    setError(null);
    setResult(null);
    try {
      const data = await apiSend<HealthResult>("GET", "/website-health?url=" + encodeURIComponent(url.trim()));
      if (data.error) { setError(String(data.error)); }
      else setResult(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : (lang === "zh" ? "检查失败" : "Check failed"));
    } finally {
      setLoading(false);
    }
  }

  const issues = result?.issues ?? [];
  const failing = issues.filter((issue) => issue.passed !== true && (issue.severity ?? "notice") !== "pass");
  const passed = issues.filter((issue) => issue.passed === true || issue.severity === "pass");

  return (
    <div>
      <div style={{ marginBottom: 16 }}>
        <h1 className="sl-h1">{lang === "zh" ? "官网健康检查" : "Website health check"}</h1>
        <p className="sl-muted" style={{ margin: "4px 0 0", fontSize: 13 }}>
          {lang === "zh" ? "AEO 29 项：AI 爬虫可见性、技术基础、结构化数据与权威信号；每项都绑定来源证据。" : "29 AEO checks across crawler visibility, technical basics, structured data and authority — each bound to source evidence."}
          {" · "}<Link href="/tools/sitemap">{lang === "zh" ? "sitemap 分析 →" : "Sitemap analysis →"}</Link>
        </p>
      </div>

      <section className="sl-card" style={{ padding: 16, marginBottom: 14, display: "flex", gap: 10, flexWrap: "wrap", alignItems: "center" }}>
        <input className="sl-input" style={{ flex: "1 1 360px", minWidth: 0 }} placeholder="https://example.com/" value={url} onChange={(event) => setUrl(event.target.value)} onKeyDown={(event) => event.key === "Enter" && check()} aria-label={lang === "zh" ? "官网 URL" : "Website URL"} />
        <button type="button" className="sl-btn sl-btn-primary" disabled={loading || !url.trim()} onClick={check}>
          {loading ? (lang === "zh" ? "检查中…" : "Checking…") : (lang === "zh" ? "检查" : "Check")}
        </button>
      </section>

      {error && <div className="sl-err" style={{ marginBottom: 12 }}>{error}</div>}
      {loading && (
        <div className="sl-card" style={{ display: "flex", flexDirection: "column", gap: 10 }}>
          <div className="sl-skeleton" style={{ height: 18, width: "30%" }} />
          <div className="sl-skeleton" style={{ height: 90 }} />
          <div className="sl-skeleton" style={{ height: 60 }} />
        </div>
      )}

      {result && (
        <div style={{ display: "flex", flexDirection: "column", gap: 14 }}>
          <section className="sl-card" style={{ display: "flex", gap: 18, alignItems: "center", flexWrap: "wrap" }}>
            <div className="sl-score sl-score-strong" style={{ width: 64, height: 64, fontSize: 26, borderRadius: 20 }}>{result.score === undefined ? "—" : Math.round(Number(result.score))}</div>
            <div style={{ minWidth: 0, flex: 1 }}>
              <div style={{ display: "flex", alignItems: "center", gap: 8, flexWrap: "wrap" }}>
                <span className="sl-badge sl-badge-brand">{lang === "zh" ? "等级" : "Grade"} {result.grade ?? "—"}</span>
                <span className="sl-muted sl-num">{result.score ?? "—"} / {result.max_score ?? 100}</span>
              </div>
              <div className="sl-muted" style={{ marginTop: 4, wordBreak: "break-all", fontSize: 12 }}>{result.url ?? url}</div>
            </div>
            <div className="sl-stats" style={{ gridTemplateColumns: "repeat(2, minmax(110px,1fr))", flex: "1 1 240px" }}>
              <div className="sl-stat"><b>{result.checks_passed ?? passed.length}</b><span>{lang === "zh" ? "通过" : "Passed"}</span></div>
              <div className="sl-stat"><b>{result.checks_failed ?? failing.length}</b><span>{lang === "zh" ? "未通过" : "Failed"}</span></div>
            </div>
          </section>

          {failing.length > 0 && (
            <section className="sl-card">
              <div className="sl-micro" style={{ marginBottom: 10 }}>{lang === "zh" ? "待改进" : "To improve"} · {failing.length}</div>
              <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
                {failing.map((issue, index) => (
                  <div key={index} className="sl-evidence">
                    <div style={{ display: "flex", alignItems: "center", gap: 8, flexWrap: "wrap" }}>
                      <span className={"sl-badge " + (SEV_CLASS[issue.severity ?? "notice"] ?? "sl-badge-neutral")}>{issue.severity ?? "notice"}</span>
                      <strong style={{ fontSize: 13 }}>{issue.check}</strong>
                      {issue.category && <span className="sl-code">{issue.category}</span>}
                    </div>
                    {issue.message && <div className="sl-ev-excerpt" style={{ margin: "5px 0 2px" }}>{issue.message}</div>}
                    {issue.recommendation && <div className="sl-muted" style={{ fontSize: 12 }}>{lang === "zh" ? "建议：" : "Fix: "}{issue.recommendation}</div>}
                  </div>
                ))}
              </div>
            </section>
          )}

          {passed.length > 0 && (
            <section className="sl-card">
              <div className="sl-micro" style={{ marginBottom: 8 }}>{lang === "zh" ? "已通过" : "Passed"} · {passed.length}</div>
              <div className="sl-chipwrap">
                {passed.map((issue, index) => <span key={index} className="sl-chip">{issue.check}</span>)}
              </div>
            </section>
          )}

          <details className="sl-card">
            <summary style={{ cursor: "pointer", fontSize: 12.5, color: "var(--sl-ink-3)" }}>{lang === "zh" ? "原始证据与完整结果 JSON" : "Raw evidence & full JSON"}</summary>
            <pre className="sl-mono" style={{ whiteSpace: "pre-wrap", fontSize: 11, marginTop: 10, color: "var(--sl-ink-2)" }}>{JSON.stringify(result.evidence ?? result, null, 2).slice(0, 12000)}</pre>
          </details>
        </div>
      )}

      {!result && !loading && !error && (
        <div className="sl-card"><div className="sl-empty"><strong>{lang === "zh" ? "输入官网 URL 开始检查" : "Enter a website URL to check"}</strong><span>{lang === "zh" ? "检查遵守 robots 规则，只抓取公开页面。" : "Respects robots rules; only fetches public pages."}</span></div></div>
      )}
    </div>
  );
}
