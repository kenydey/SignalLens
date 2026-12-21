"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { StatusBadge } from "../components/StatusBadge";
import { apiGet, type RunSummary } from "../lib/api";
import { prettyDate, relativeTime } from "../lib/format";
import { useI18n } from "../lib/i18n";

export default function RunsPage() {
  const { lang } = useI18n();
  const [runs, setRuns] = useState<RunSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    apiGet<{ runs: RunSummary[] }>("/runs/recent")
      .then((data) => setRuns(data.runs ?? []))
      .catch((err) => setError(err instanceof Error ? err.message : "加载失败"))
      .finally(() => setLoading(false));
  }, []);

  return (
    <div>
      <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: 12, marginBottom: 14 }}>
        <div>
          <h1 className="sl-h1">{lang === "zh" ? "运行记录" : "Runs"}</h1>
          <p className="sl-muted" style={{ margin: "4px 0 0" }}>{lang === "zh" ? "最近 20 次运行；点开查看阶段、计数与来源警告。" : "Latest 20 runs; open one for stages, counts and warnings."}</p>
        </div>
        <Link href="/" className="sl-btn sl-btn-primary">{lang === "zh" ? "新建运行" : "New run"}</Link>
      </div>
      {error && <div className="sl-err">{error}</div>}
      {loading && <div className="sl-card"><div className="sl-skeleton" style={{ height: 14, width: "40%" }} /><div className="sl-skeleton" style={{ height: 14, width: "60%", marginTop: 8 }} /></div>}
      {!loading && runs.length === 0 && (
        <div className="sl-card"><div className="sl-empty"><strong>{lang === "zh" ? "还没有运行" : "No runs yet"}</strong><span>{lang === "zh" ? "从工作台新建一轮搜索。" : "Create one from the workbench."}</span></div></div>
      )}
      {!loading && runs.length > 0 && (
        <div className="sl-tablecard">
          <div className="sl-list-head"><span className="sl-list-title">{lang === "zh" ? "运行" : "Runs"} <b>{runs.length}</b></span></div>
          {runs.map((run) => (
            <Link key={run.id} href={"/runs/detail?id=" + run.id} style={{ display: "grid", gridTemplateColumns: "84px minmax(0,1.6fr) minmax(0,1fr) minmax(0,1fr) auto", gap: 12, alignItems: "center", padding: "12px 16px", borderBottom: "1px solid #EEF2F7", color: "inherit", textDecoration: "none" }}>
              <span className="sl-mono sl-muted" style={{ fontSize: 12.5 }}>#{run.id}</span>
              <span style={{ minWidth: 0 }}>
                <span style={{ display: "block", fontWeight: 650, fontSize: 13.5, overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>{run.icp_name || "ICP"}</span>
                <span className="sl-muted" style={{ fontSize: 11.5 }}>{run.keywords?.slice(0, 4).join(" · ") || "—"}</span>
              </span>
              <span className="sl-counts" style={{ fontSize: 12 }}>
                <span><b>{run.counts?.opportunities ?? 0}</b> {lang === "zh" ? "商机" : "opps"}</span>
                <span><b>{run.counts?.evidences ?? 0}</b> {lang === "zh" ? "证据" : "ev"}</span>
              </span>
              <span className="sl-muted" style={{ fontSize: 12 }} title={prettyDate(run.created_at)}>{relativeTime(run.created_at, lang)}</span>
              <span style={{ display: "inline-flex", gap: 6, alignItems: "center" }}>
                <span className={"sl-badge " + (run.mode === "fixture" ? "sl-badge-warn" : "sl-badge-brand")}>{run.mode === "fixture" ? (lang === "zh" ? "演示" : "fixture") : (lang === "zh" ? "真实" : "live")}</span>
                <StatusBadge status={run.status} />
              </span>
            </Link>
          ))}
        </div>
      )}
    </div>
  );
}
