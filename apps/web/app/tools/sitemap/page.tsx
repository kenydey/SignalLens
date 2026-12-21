"use client";

import Link from "next/link";
import { useState } from "react";
import { apiSend } from "../../lib/api";
import { useI18n } from "../../lib/i18n";

type SitemapResult = {
  total_pages?: number;
  categories?: Record<string, string[]>;
  truncated?: boolean;
  evidence?: unknown[];
  error?: string;
};

export default function SitemapToolPage() {
  const { lang } = useI18n();
  const [url, setUrl] = useState("");
  const [result, setResult] = useState<SitemapResult | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function analyze() {
    if (loading || !url.trim()) return;
    setLoading(true);
    setError(null);
    setResult(null);
    try {
      const data = await apiSend<SitemapResult>("GET", "/sitemap?url=" + encodeURIComponent(url.trim()));
      if (data.error) setError(String(data.error));
      else setResult(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : (lang === "zh" ? "分析失败" : "Analysis failed"));
    } finally {
      setLoading(false);
    }
  }

  const categories = Object.entries(result?.categories ?? {}).sort((a, b) => b[1].length - a[1].length);
  const maxCount = Math.max(1, ...categories.map(([, values]) => values.length));

  return (
    <div>
      <div style={{ marginBottom: 16 }}>
        <h1 className="sl-h1">{lang === "zh" ? "sitemap 分析" : "Sitemap analysis"}</h1>
        <p className="sl-muted" style={{ margin: "4px 0 0", fontSize: 13 }}>
          {lang === "zh" ? "抓取 sitemap.xml（支持 sitemap index 与子 sitemap），按 10 类 URL 归类，洞察站点内容结构。" : "Fetch sitemap.xml (index & child sitemaps), classify URLs into 10 categories and read site structure."}
          {" · "}<Link href="/tools/health">{lang === "zh" ? "官网健康检查 →" : "Website health →"}</Link>
        </p>
      </div>

      <section className="sl-card" style={{ padding: 16, marginBottom: 14, display: "flex", gap: 10, flexWrap: "wrap", alignItems: "center" }}>
        <input className="sl-input" style={{ flex: "1 1 360px", minWidth: 0 }} placeholder="https://example.com/sitemap.xml" value={url} onChange={(event) => setUrl(event.target.value)} onKeyDown={(event) => event.key === "Enter" && analyze()} aria-label="sitemap URL" />
        <button type="button" className="sl-btn sl-btn-primary" disabled={loading || !url.trim()} onClick={analyze}>
          {loading ? (lang === "zh" ? "分析中…" : "Analyzing…") : (lang === "zh" ? "分析" : "Analyze")}
        </button>
      </section>

      {error && <div className="sl-err" style={{ marginBottom: 12 }}>{error}</div>}
      {loading && (
        <div className="sl-card" style={{ display: "flex", flexDirection: "column", gap: 10 }}>
          <div className="sl-skeleton" style={{ height: 18, width: "24%" }} />
          <div className="sl-skeleton" style={{ height: 70 }} />
          <div className="sl-skeleton" style={{ height: 70 }} />
        </div>
      )}

      {result && (
        <div style={{ display: "flex", flexDirection: "column", gap: 14 }}>
          <section className="sl-card" style={{ display: "flex", gap: 22, alignItems: "center", flexWrap: "wrap" }}>
            <div className="sl-metric"><b>{result.total_pages ?? 0}</b><span>{lang === "zh" ? "收录页面总数" : "URLs found"}</span></div>
            <div className="sl-metric"><b>{categories.length}</b><span>{lang === "zh" ? "命中分类" : "Categories hit"}</span></div>
            {result.truncated && <span className="sl-badge sl-badge-warn">{lang === "zh" ? "结果已截断（超过上限）" : "Truncated (over cap)"}</span>}
          </section>

          <section className="sl-card">
            <div className="sl-micro" style={{ marginBottom: 10 }}>{lang === "zh" ? "分类分布" : "Category distribution"}</div>
            {categories.length === 0 && <p className="sl-muted" style={{ margin: 0 }}>{lang === "zh" ? "未解析到 URL。" : "No URLs parsed."}</p>}
            {categories.map(([name, values]) => (
              <details key={name} className="sl-dim" style={{ marginBottom: 10 }}>
                <summary style={{ display: "flex", alignItems: "center", gap: 10, cursor: "pointer", fontSize: 12.5 }}>
                  <span style={{ width: 110, flex: "none" }}>{name}</span>
                  <span className="sl-dim-bar" style={{ flex: 1 }}><span className="sl-dim-fill" style={{ display: "block", width: Math.round((values.length / maxCount) * 100) + "%" }} /></span>
                  <b className="sl-num" style={{ width: 36, textAlign: "right" }}>{values.length}</b>
                </summary>
                <ul style={{ margin: "8px 0 0 110px", paddingLeft: 0, listStyle: "none", display: "flex", flexDirection: "column", gap: 3 }}>
                  {values.slice(0, 6).map((href) => (
                    <li key={href}><a href={href} target="_blank" rel="noreferrer" style={{ fontSize: 11.5, wordBreak: "break-all" }}>{href}</a></li>
                  ))}
                  {values.length > 6 && <li className="sl-muted" style={{ fontSize: 11.5 }}>+{values.length - 6} {lang === "zh" ? "更多" : "more"}</li>}
                </ul>
              </details>
            ))}
          </section>

          <details className="sl-card">
            <summary style={{ cursor: "pointer", fontSize: 12.5, color: "var(--sl-ink-3)" }}>{lang === "zh" ? "原始证据 JSON" : "Raw evidence JSON"}</summary>
            <pre className="sl-mono" style={{ whiteSpace: "pre-wrap", fontSize: 11, marginTop: 10, color: "var(--sl-ink-2)" }}>{JSON.stringify(result.evidence ?? {}, null, 2).slice(0, 12000)}</pre>
          </details>
        </div>
      )}

      {!result && !loading && !error && (
        <div className="sl-card"><div className="sl-empty"><strong>{lang === "zh" ? "输入 sitemap URL 开始分析" : "Enter a sitemap URL to analyze"}</strong><span>{lang === "zh" ? "只抓取公开、非私网的 http(s) 地址。" : "Only public http(s) URLs are fetched."}</span></div></div>
      )}
    </div>
  );
}
