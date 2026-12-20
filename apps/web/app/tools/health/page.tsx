"use client";

import { Suspense, use, useState } from "react";

function HealthResult({ url }: { url: string }) {
  const [result, setResult] = useState<Record<string, unknown> | null>(null);
  const [error, setError] = useState("");
  use(loadHealth(url, setResult, setError));
  if (error) return <div className="card"><h3>官网健康检查</h3><p className="danger">{error}</p></div>;
  if (!result) return <div className="card"><h3>官网健康检查</h3><p className="muted">加载中…</p></div>;
  return (
    <div className="card">
      <h3>官网健康检查（AEO 29 项）</h3>
      <p className="kv"><span>URL</span><span>{url}</span></p>
      <p className="kv"><span>得分</span><span>{String(result.score)} / {String(result.max_score)} · 等级 {String(result.grade)}</span></p>
      <p className="kv"><span>通过</span><span>{Number(result.checks_passed)} / {Number(result.checks_passed) + Number(result.checks_failed)}</span></p>
      <ul>{(result.issues as { check: string; detail?: string }[]).map((item, index) => (
        <li key={index}>{item.check}：{item.detail ?? ""}</li>
      ))}</ul>
    </div>
  );
}

async function loadHealth(url: string, setResult: (v: Record<string, unknown>) => void, setError: (e: string) => void) {
  try {
    const token = (await (await fetch("/api/v1/bootstrap")).json()).token;
    const response = await fetch(`/api/v1/website-health?url=${encodeURIComponent(url)}`, {
      headers: { "X-SignalLens-Token": token },
    });
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    setResult(await response.json());
  } catch (exc) {
    setError(exc instanceof Error ? exc.message : String(exc));
  }
}

export default function Page() {
  const [url, setUrl] = useState("");
  const [target, setTarget] = useState("");
  return (
    <main className="container">
      <h1>官网健康检查</h1>
      <div className="row">
        <input placeholder="https://example.com/" value={url} onChange={(e) => setUrl(e.target.value)} />
        <button onClick={() => setTarget(url)}>检查</button>
      </div>
      {target && (
        <Suspense fallback={<p className="muted">加载中…</p>}><HealthResult url={target} /></Suspense>
      )}
    </main>
  );
}
