"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { StatusBadge } from "./components/StatusBadge";
import { apiGet, apiSend, type RunSummary } from "./lib/api";
import { SIGNAL_TYPES_ZH, useI18n } from "./lib/i18n";

type IndustryRow = { scheme: string; version: string; code: string; name_zh: string; level: string };

export default function Home() {
  const { t } = useI18n();
  const router = useRouter();
  const [name, setName] = useState("制造业扩产线索");
  const [offer, setOffer] = useState("降低生产能耗的工艺解决方案");
  const [keywords, setKeywords] = useState("新工厂\n扩产");
  const [signalTypes, setSignalTypes] = useState<string[]>(["expansion", "hiring"]);
  const [windowDays, setWindowDays] = useState(30);
  const [mode, setMode] = useState<"live" | "fixture">("fixture");
  const [enrichment, setEnrichment] = useState({ website_health: false, sitemap: false });
  const [industryScheme, setIndustryScheme] = useState("GBT_4754_2017_XG1");
  const [industryInclude, setIndustryInclude] = useState("C");
  const [seedDomains, setSeedDomains] = useState<string[]>([]);
  const [industries, setIndustries] = useState<IndustryRow[]>([]);
  const [recent, setRecent] = useState<RunSummary[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    apiGet<{ items?: IndustryRow[] }>(`/industry-codes?scheme=GBT_4754_2017_XG1&level=section`)
      .then((data) => setIndustries((data.items ?? []) as IndustryRow[]))
      .catch(() => setIndustries([]));
    loadRecent();
  }, []);

  async function loadRecent() {
    try {
      const data = await apiGet<{ runs: RunSummary[] }>("/runs/recent");
      setRecent(data.runs ?? []);
    } catch {
      setRecent([]);
    }
  }

  function toggleSignal(type: string) {
    setSignalTypes((prev) => (prev.includes(type) ? prev.filter((x) => x !== type) : [...prev, type]));
  }

  function handleCsv(file: File) {
    const reader = new FileReader();
    reader.onload = () => {
      const text = String(reader.result ?? "");
      const rows = text.split(/\r?\n/).map((line) => line.trim()).filter(Boolean).slice(1, 1001);
      const domains: string[] = [];
      for (const row of rows) {
        const first = row.split(",")[0].trim();
        if (/^[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$/.test(first)) domains.push(first.toLowerCase());
        else if (first) domains.push(first.toLowerCase());
      }
      setSeedDomains(Array.from(new Set(domains)));
      setError(domains.length ? null : "CSV 未解析到有效公司名/域名");
    };
    reader.readAsText(file);
  }

  async function submit() {
    setBusy(true);
    setError(null);
    const payload = {
      name,
      offer,
      keywords: keywords.split(/[\n,，]/).map((x) => x.trim()).filter(Boolean),
      signal_types: signalTypes,
      time_window_days: Number(windowDays),
      mode,
      seed_domains: seedDomains,
      enrichment,
      industry_filter: {
        scheme: industryScheme,
        version: industryScheme,
        include: [industryInclude],
        include_descendants: true,
      },
    };
    try {
      const created = await apiSend<{ id: number }>("POST", "/runs", payload);
      router.push(`/runs/detail?id=${created.id}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "创建失败");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div>
      <h1>{t.newRun}</h1>
      <div className="card">
        <div className="grid">
          <div className="field">
            <label>名称</label>
            <input value={name} onChange={(e) => setName(e.target.value)} />
          </div>
          <div className="field">
            <label>{t.offer}</label>
            <input value={offer} onChange={(e) => setOffer(e.target.value)} />
          </div>
        </div>
        <div className="field" style={{ marginTop: 8 }}>
          <label>{t.keywords}</label>
          <textarea rows={3} value={keywords} onChange={(e) => setKeywords(e.target.value)} />
        </div>
        <div className="row" style={{ marginTop: 8 }}>
          <div className="field">
            <label>{t.timeWindow}</label>
            <input type="number" min={1} max={90} value={windowDays} onChange={(e) => setWindowDays(Number(e.target.value))} />
          </div>
          <div className="field">
            <label>{t.industry}</label>
            <select value={industryInclude} onChange={(e) => setIndustryInclude(e.target.value)}>
              {industries.map((row) => (
                <option key={`${row.scheme}:${row.code}`} value={row.code}>{row.code} · {row.name_zh}</option>
              ))}
            </select>
          </div>
          <div className="field">
            <label>{t.mode}</label>
            <select value={mode} onChange={(e) => setMode(e.target.value as "live" | "fixture")}>
              <option value="fixture">{t.fixture}</option>
              <option value="live">{t.live}</option>
            </select>
          </div>
          <div className="field">
            <label>{t.seedCsv}</label>
            <input type="file" accept=".csv,text/csv" onChange={(e) => e.target.files?.[0] && handleCsv(e.target.files[0])} />
          </div>
        </div>
        <div className="row" style={{ marginTop: 8 }}>
          {Object.keys(SIGNAL_TYPES_ZH).map((type) => (
            <label key={type} className="pill">
              <input
                type="checkbox"
                checked={signalTypes.includes(type)}
                onChange={() => toggleSignal(type)}
              />{" "}
              {SIGNAL_TYPES_ZH[type]}
            </label>
          ))}
        </div>
        <div className="row" style={{ marginTop: 8 }}>
          <label className="pill">
            <input
              type="checkbox"
              checked={enrichment.website_health}
              onChange={() => setEnrichment({ ...enrichment, website_health: !enrichment.website_health })}
            />{" "}
            官网健康检查（AEO 29 项）
          </label>
          <label className="pill">
            <input
              type="checkbox"
              checked={enrichment.sitemap}
              onChange={() => setEnrichment({ ...enrichment, sitemap: !enrichment.sitemap })}
            />{" "}
            sitemap 富化
          </label>
        </div>
        {seedDomains.length > 0 && (
          <p className="muted">已导入 {seedDomains.length} 个种子公司/域名</p>
        )}
        {error && <div className="error-box">{error}</div>}
        <button className="primary" style={{ marginTop: 12 }} disabled={busy} onClick={submit}>
          {busy ? t.loading : t.submit}
        </button>
      </div>
      <h2>{t.recentRuns}</h2>
      <div className="card">
        {recent.length === 0 && <p className="muted">{t.noResults}</p>}
        {recent.map((run) => (
          <Link key={run.id} href={`/runs/detail?id=${run.id}`} className="kv" style={{ textDecoration: "none", color: "inherit" }}>
            <span>#{run.id} · {run.mode === "fixture" ? "fixture" : "live"}</span>
            <StatusBadge status={run.status} />
          </Link>
        ))}
      </div>
    </div>
  );
}
