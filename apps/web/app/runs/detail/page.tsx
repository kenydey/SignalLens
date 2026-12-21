"use client";

import Link from "next/link";
import { Suspense, useEffect, useRef, useState } from "react";
import { useSearchParams } from "next/navigation";
import { StatusBadge } from "../../components/StatusBadge";
import { CheckIcon, ChevronRightIcon } from "../../components/icons";
import { apiGet, type RunSummary } from "../../lib/api";
import { prettyDate, relativeTime } from "../../lib/format";
import { useI18n } from "../../lib/i18n";

const STEPS = [
  { zh: "检索", en: "Search" },
  { zh: "抓取", en: "Fetch" },
  { zh: "抽信号", en: "Signals" },
  { zh: "证据", en: "Evidence" },
  { zh: "评分", en: "Score" },
  { zh: "产出", en: "Opportunities" },
];

function stepProgress(run: RunSummary | null): { completed: number; active: number } {
  if (!run) return { completed: 0, active: 0 };
  if (run.status === "completed") return { completed: STEPS.length, active: -1 };
  if (run.status === "queued") return { completed: 0, active: 0 };
  if (run.stage === "scored") return { completed: 5, active: 5 };
  if (run.stage === "collect") return { completed: 1, active: 1 };
  return { completed: 0, active: 0 };
}

function RunDetailInner() {
  const { t, lang } = useI18n();
  const params = useSearchParams();
  const id = params.get("id");
  const [run, setRun] = useState<RunSummary | null>(null);
  const [warnings, setWarnings] = useState<string[]>([]);
  const [error, setError] = useState<string | null>(null);
  const fallbackRef = useRef<ReturnType<typeof setInterval> | null>(null);

  useEffect(() => {
    if (!id) return;
    const runId = Number(id);
    const es = new EventSource("/api/v1/runs/" + runId + "/events");
    es.onmessage = (event) => {
      try {
        const payload = JSON.parse(event.data);
        if (payload.type === "provider_warning") {
          setWarnings((prev) => [...prev, payload.payload?.reason ?? ""]);
        }
        if (payload.type === "stage_changed") {
          setRun((prev) => (prev ? { ...prev, stage: payload.payload?.stage ?? prev.stage } : prev));
        }
        if (payload.type === "completed" || payload.type === "failed") {
          void refresh();
        }
      } catch {
        /* 忽略无法解析的心跳/事件 */
      }
    };
    es.onerror = () => {
      es.close();
      if (!fallbackRef.current) fallbackRef.current = setInterval(() => void refresh(), 1500);
    };
    void refresh();
    return () => {
      es.close();
      if (fallbackRef.current) clearInterval(fallbackRef.current);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [id]);

  async function refresh() {
    if (!id) return;
    try {
      const data = await apiGet<RunSummary>("/runs/" + id);
      setRun(data);
      if (data.status === "completed" || data.status === "failed") {
        if (fallbackRef.current) clearInterval(fallbackRef.current);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : (lang === "zh" ? "加载失败" : "Failed to load"));
    }
  }

  if (!id) return <p className="sl-muted">{lang === "zh" ? "缺少 run id" : "Missing run id"}</p>;
  const progress = stepProgress(run);
  const modeBadge = run?.mode === "fixture"
    ? <span className="sl-badge sl-badge-warn">{lang === "zh" ? "演示数据" : "Fixture"}</span>
    : <span className="sl-badge sl-badge-brand">{lang === "zh" ? "真实搜索" : "Live"}</span>;

  return (
    <div>
      <div className="sl-runbar">
        <div style={{ minWidth: 0 }}>
          <h1 className="sl-runbar-title">
            {run?.icp_name || (lang === "zh" ? "运行" : "Run")} #{id}
            {run && <StatusBadge status={run.status} />}
            {run && modeBadge}
          </h1>
          <div className="sl-runbar-meta">
            {run?.created_at && <span title={run.created_at}>{lang === "zh" ? "创建于 " : "Created "}{relativeTime(run.created_at, lang)}</span>}
            {run?.finished_at && <><span>·</span><span>{lang === "zh" ? "完成于 " : "Finished "}{prettyDate(run.finished_at)}</span></>}
          </div>
        </div>
        <div className="sl-runbar-actions">
          {run?.status === "completed" && (
            <Link href={"/opportunities?run_id=" + id} className="sl-btn sl-btn-primary sl-btn-sm">
              {lang === "zh" ? "查看 " : "View "}{run.counts?.opportunities ?? 0}{lang === "zh" ? " 个商机" : " opportunities"} <ChevronRightIcon size={14} />
            </Link>
          )}
        </div>
      </div>

      {error && <div className="sl-err" style={{ marginBottom: 10 }}>{error}</div>}

      <section className="sl-card" style={{ marginBottom: 14 }}>
        <div className="sl-micro" style={{ marginBottom: 10 }}>{lang === "zh" ? "运行阶段" : "Run stages"}</div>
        <div className="sl-steps" aria-label={lang === "zh" ? "运行步骤" : "Run steps"}>
          {STEPS.map((step, index) => {
            const done = index < progress.completed;
            const active = index === progress.active;
            return (
              <div key={step.en} style={{ display: "contents" }}>
                <div className={"sl-step" + (done ? " is-done" : "") + (active ? " is-active" : "")}>
                  <span className={"sl-step-dot" + (done ? " is-done" : "") + (active ? " is-active" : "")}>
                    {done ? <CheckIcon size={14} /> : index + 1}
                  </span>
                  <span className="sl-step-label">{lang === "zh" ? step.zh : step.en}</span>
                </div>
                {index < STEPS.length - 1 && <span className={"sl-step-line" + (index < progress.completed - 1 ? " is-done" : "")} />}
              </div>
            );
          })}
        </div>
        {run?.status === "failed" && (
          <div className="sl-err" style={{ marginTop: 10 }}>
            {lang === "zh" ? "运行失败" : "Run failed"}{run.error_code ? " · " + run.error_code : ""}
          </div>
        )}
        {run?.status === "running" && <div className="sl-hint" style={{ marginTop: 10 }}>{lang === "zh" ? "正在后台推进，本页会自动更新。" : "Running in the background; this page updates live."}</div>}
      </section>

      {run && (
        <section className="sl-card" style={{ marginBottom: 14 }}>
          <div className="sl-micro" style={{ marginBottom: 10 }}>{lang === "zh" ? "计数" : "Counts"}</div>
          <div className="sl-stats">
            <div className="sl-stat"><b>{run.counts?.opportunities ?? 0}</b><span>{lang === "zh" ? "商机" : "Opportunities"}</span></div>
            <div className="sl-stat"><b>{run.counts?.evidences ?? 0}</b><span>{lang === "zh" ? "证据" : "Evidence"}</span></div>
            <div className="sl-stat"><b>{run.counts?.unresolved_leads ?? 0}</b><span>{lang === "zh" ? "未解决线索" : "Unresolved leads"}</span></div>
            <div className="sl-stat"><b>{run.stage === "scored" ? (lang === "zh" ? "已评分" : "scored") : run.stage === "collect" ? (lang === "zh" ? "采集中" : "collecting") : run.stage || "—"}</b><span>{lang === "zh" ? "当前阶段" : "Current stage"}</span></div>
          </div>
        </section>
      )}

      {(warnings.length > 0 || (run?.warnings?.length ?? 0) > 0) && (
        <section className="sl-card" style={{ marginBottom: 14 }}>
          <div className="sl-micro" style={{ marginBottom: 8 }}>{t.warnings}</div>
          <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
            {(warnings.length > 0 ? warnings : run?.warnings ?? []).map((warning, index) => (
              <div key={index} className="sl-warn">{warning}</div>
            ))}
          </div>
        </section>
      )}

      {run?.provider_status && Object.keys(run.provider_status).length > 0 && (
        <section className="sl-card">
          <div className="sl-micro" style={{ marginBottom: 8 }}>{lang === "zh" ? "来源状态" : "Provider status"}</div>
          <table>
            <thead><tr><th>{lang === "zh" ? "来源" : "Provider"}</th><th>{lang === "zh" ? "状态" : "Status"}</th></tr></thead>
            <tbody>
              {Object.entries(run.provider_status).map(([provider, status]) => (
                <tr key={provider}><td>{provider}</td><td>{typeof status === "string" ? status : JSON.stringify(status)}</td></tr>
              ))}
            </tbody>
          </table>
        </section>
      )}
    </div>
  );
}

export default function RunDetailPage() {
  return (
    <Suspense fallback={<p className="sl-muted">加载中…</p>}>
      <RunDetailInner />
    </Suspense>
  );
}
