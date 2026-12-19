"use client";

import { useEffect, useState } from "react";

type Health = { status: string };

export default function Home() {
  const [health, setHealth] = useState<Health | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    fetch("/api/v1/healthz")
      .then((r) => r.json())
      .then(setHealth)
      .catch(() => setError("无法连接本地后端，请确认 API 已在 127.0.0.1:8000 启动。"));
  }, []);

  return (
    <main className="page">
      <h1>见微 / SignalLens</h1>
      <p>Signal-first 的 B2B 商机发现引擎（开发脚手架）。</p>
      <p>
        后端状态：
        {error ?? (health ? health.status : "检查中…")}
      </p>
    </main>
  );
}
