"use client";

import { Suspense, use, useState } from "react";

function SitemapResult({ url }: { url: string }) {
  const [result, setResult] = useState<Record<string, unknown> | null>(null);
  const [error, setError] = useState("");
  use(load(url, setResult, setError));
  if (error) return <div className="card"><h3>sitemap 分析</h3><p className="danger">{error}</p></div>;
  if (!result) return <div className="card"><h3>sitemap 分析</h3><p className="muted">加载中…</p></div>;
  const categories = result.categories as Record<string, string[]>;
  const total = result.total_pages as number;
  return (
    <div className="card">
      <h3>sitemap 分析</h3>
      <p className="kv"><span>URL</span><span>{url}</span></p>
      <p className="kv"><span>页面总数</span><span>{total}</span></p>
      <ul>
        {Object.entries(categories).map(([key, values]) => (
          <li key={key}>{key}：{values.length} 页{(values as string[]).slice(0, 3).map((v) => ` · ${v}`)}</li>
        ))}
      </ul>
      {result.truncated ? <p className="danger">结果被截断（超过上限）</p> : null}
    </div>
  );
}

async function load(url: string, setResult: (v: Record<string, unknown>) => void, setError: (e: string) => void) {
  try {
    const token = (await (await fetch("/api/v1/bootstrap")).json()).token;
    const response = await fetch(`/api/v1/sitemap?url=${encodeURIComponent(url)}`, {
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
      <h1>sitemap 分析</h1>
      <div className="row">
        <input placeholder="https://example.com/sitemap.xml" value={url} onChange={(e) => setUrl(e.target.value)} />
        <button onClick={() => setTarget(url)}>分析</button>
      </div>
      {target && (
        <Suspense fallback={<p className="muted">加载中…</p>}><SitemapResult url={target} /></Suspense>
      )}
    </main>
  );
}
