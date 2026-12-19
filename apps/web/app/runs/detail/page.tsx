"use client";

import Link from "next/link";
import { Suspense, useEffect, useRef, useState } from "react";
import { useSearchParams } from "next/navigation";
import { StatusBadge } from "../../components/StatusBadge";
import { apiGet, type RunSummary } from "../../lib/api";
import { useI18n } from "../../lib/i18n";

function RunDetailInner() {
  const { t } = useI18n();
  const params = useSearchParams();
  const id = params.get("id");
  const [run, setRun] = useState<RunSummary | null>(null);
  const [warnings, setWarnings] = useState<string[]>([]);
  const [error, setError] = useState<string | null>(null);
  const fallbackRef = useRef<ReturnType<typeof setInterval> | null>(null);

  useEffect(() => {
    if (!id) return;
    const runId = Number(id);
    let closed = false;
    const es = new EventSource(`/api/v1/runs/${runId}/events`);
    es.onmessage = (event) => {
      const payload = JSON.parse(event.data);
      if (payload.type === "provider_warning") {
        setWarnings((prev) => [...prev, payload.payload?.reason ?? ""]);
      }
      if (payload.type === "stage_changed") {
        setRun((prev) => (prev ? { ...prev, stage: payload.payload?.stage ?? prev.stage } : prev));
      }
      if (payload.type === "completed" || payload.type === "failed") {
        refresh();
      }
    };
    es.onerror = () => {
      // SSE 断开或不可用时回退轮询
      es.close();
      if (!fallbackRef.current) {
        fallbackRef.current = setInterval(refresh, 1500);
      }
    };
    refresh();
    return () => {
      closed = true;
      es.close();
      if (fallbackRef.current) clearInterval(fallbackRef.current);
    };
  }, [id]);

  async function refresh() {
    if (!id) return;
    try {
      const data = await apiGet<RunSummary>(`/runs/${id}`);
      setRun(data);
      if (data.status === "completed" || data.status === "failed") {
        if (fallbackRef.current) clearInterval(fallbackRef.current);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "加载失败");
    }
  }

  if (!id) return <p className="muted">缺少 run id</p>;
  return (
    <div>
      <h1>运行 #{id} {run ? <StatusBadge status={run.status} /> : null}</h1>
      {run?.mode === "fixture" && <span className="badge badge-fixture">fixture（Mock 演示）</span>}
      {error && <div className="error-box">{error}</div>}
      {run && (
        <div className="card">
          <div className="kv"><span>{t.stage}</span><span>{run.stage}</span></div>
          <div className="kv"><span>{t.status}</span><span>{run.status}</span></div>
          <div className="kv"><span>商机数</span><span>{run.counts?.opportunities ?? 0}</span></div>
          {run.error_code && <div className="kv"><span>error_code</span><span>{run.error_code}</span></div>}
        </div>
      )}
      {warnings.length > 0 && (
        <div className="card">
          <h3>{t.warnings}</h3>
          {warnings.map((warning, i) => (
            <div key={i} className="warn-box" style={{ marginBottom: 6 }}>{warning}</div>
          ))}
        </div>
      )}
      {run?.status === "completed" && (
        <Link href={`/opportunities?run_id=${id}`}>查看本运行产生的商机 →</Link>
      )}
    </div>
  );
}

export default function RunDetailPage() {
  return (
    <Suspense fallback={<p>加载中…</p>}>
      <RunDetailInner />
    </Suspense>
  );
}
