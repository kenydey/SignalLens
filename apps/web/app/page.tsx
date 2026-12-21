"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { StatusBadge } from "./components/StatusBadge";
import { apiGet, apiSend, type RunSummary } from "./lib/api";
import { SIGNAL_LABEL, relativeTime } from "./lib/format";
import { useI18n } from "./lib/i18n";

type IndustryRow = { scheme: string; version: string; code: string; name_zh: string; level: string };

const SIGNAL_DESCRIPTIONS: Record<string, { zh: string; en: string }> = {
  expansion: { zh: "新工厂、扩产、产能", en: "New plants, expansion" },
  hiring: { zh: "招聘、岗位、团队扩张", en: "Hiring signals" },
  funding: { zh: "融资、募资、上市", en: "Funding rounds" },
  procurement: { zh: "招标、采购公告", en: "Tenders" },
  contract_award: { zh: "中标、合同", en: "Contract awards" },
  product_launch: { zh: "新品发布", en: "Product launches" },
  technology: { zh: "技术栈变化", en: "Tech stack" },
};

export default function Home() {
  const { t, lang } = useI18n();
  const router = useRouter();
  const [name, setName] = useState("制造业扩产线索");
  const [offer, setOffer] = useState("降低生产能耗的工艺解决方案");
  const [keywords, setKeywords] = useState("新工厂\n扩产");
  const [signalTypes, setSignalTypes] = useState<string[]>(["expansion", "hiring"]);
  const [windowDays, setWindowDays] = useState(30);
  const [mode, setMode] = useState<"live" | "fixture">("fixture");
  const [enrichment, setEnrichment] = useState({ website_health: false, sitemap: false });
  const [industryScheme] = useState("GBT_4754_2017_XG1");
  const [industryInclude, setIndustryInclude] = useState("C");
  const [seedDomains, setSeedDomains] = useState<string[]>([]);
  const [industries, setIndustries] = useState<IndustryRow[]>([]);
  const [recent, setRecent] = useState<RunSummary[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    apiGet<IndustryRow[] | { items?: IndustryRow[] }>("/industry-codes?scheme=GBT_4754_2017_XG1&level=section")
      .then((data) => setIndustries(Array.isArray(data) ? data : data.items ?? []))
      .catch(() => setIndustries([]));
    apiGet<{ runs: RunSummary[] }>("/runs/recent")
      .then((data) => setRecent(data.runs ?? []))
      .catch(() => setRecent([]));
  }, []);

  const keywordList = keywords.split(/[\n,，]/).map((item) => item.trim()).filter(Boolean);
  const selectedIndustry = industries.find((row) => row.code === industryInclude);

  function toggleSignal(type: string) {
    setSignalTypes((prev) => (prev.includes(type) ? prev.filter((item) => item !== type) : [...prev, type]));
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
      setError(domains.length ? null : (lang === "zh" ? "CSV 未解析到有效公司名/域名" : "No valid domains in CSV"));
    };
    reader.readAsText(file);
  }

  async function submit() {
    setBusy(true);
    setError(null);
    const payload = {
      name,
      offer,
      keywords: keywordList,
      signal_types: signalTypes,
      time_window_days: Number(windowDays),
      mode,
      seed_domains: seedDomains,
      enrichment,
      industry_filter: { scheme: industryScheme, version: industryScheme, include: [industryInclude], include_descendants: true },
    };
    try {
      const created = await apiSend<{ id: number }>("POST", "/runs", payload);
      router.push("/runs/detail?id=" + created.id);
    } catch (err) {
      setError(err instanceof Error ? err.message : (lang === "zh" ? "创建失败" : "Failed to create"));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div>
      <div style={{ marginBottom: 18 }}>
        <h1 className="sl-h1">{lang === "zh" ? "新建一轮信号搜索" : "Start a new signal search"}</h1>
        <p className="sl-muted" style={{ margin: "4px 0 0", fontSize: 13 }}>
          {lang === "zh" ? "用标准行业码划定边界，用信号词发现正在发生变化的公司 —— 每条结论都会绑定原文证据。" : "Scope with standard industry codes, discover companies in motion — every claim links back to evidence."}
        </p>
      </div>

      <div className="sl-home-grid">
        <div>
          <section className="sl-card sl-form-card">
            <div className="sl-form-head"><span className="sl-step-no">01</span><span className="sl-micro">{lang === "zh" ? "业务" : "Business"}</span></div>
            <div className="sl-field">
              <label htmlFor="run-name">{lang === "zh" ? "名称" : "Name"}</label>
              <input id="run-name" className="sl-input" value={name} onChange={(event) => setName(event.target.value)} />
            </div>
            <div className="sl-field">
              <label htmlFor="run-offer">{t.offer}</label>
              <input id="run-offer" className="sl-input" value={offer} onChange={(event) => setOffer(event.target.value)} />
            </div>
          </section>

          <section className="sl-card sl-form-card">
            <div className="sl-form-head"><span className="sl-step-no">02</span><span className="sl-micro">{lang === "zh" ? "找谁" : "Who to find"}</span></div>
            <div className="sl-field">
              <label htmlFor="run-keywords">{t.keywords}</label>
              <textarea id="run-keywords" className="sl-textarea" rows={3} value={keywords} onChange={(event) => setKeywords(event.target.value)} />
              <span className="sl-hint">{lang === "zh" ? "已解析 " + keywordList.length + " 个关键词" : keywordList.length + " keywords parsed"}</span>
            </div>
            <div className="sl-2col">
              <div className="sl-field">
                <label htmlFor="run-industry">{t.industry}</label>
                <select id="run-industry" className="sl-select" value={industryInclude} onChange={(event) => setIndustryInclude(event.target.value)}>
                  {industries.map((row) => (
                    <option key={row.scheme + ":" + row.code} value={row.code}>{row.code} · {row.name_zh}</option>
                  ))}
                </select>
              </div>
              <div className="sl-field">
                <label>{lang === "zh" ? "行业标准码" : "Standard code"}</label>
                <div style={{ display: "flex", alignItems: "center", height: 34, gap: 6, flexWrap: "wrap" }}>
                  <span className="sl-code">{industryScheme}</span>
                  <span className="sl-hint">{selectedIndustry ? selectedIndustry.code + " · " + selectedIndustry.name_zh : industryInclude}</span>
                </div>
              </div>
            </div>
            <div className="sl-2col">
              <div className="sl-field">
                <label htmlFor="run-seed">{t.seedCsv}</label>
                <input id="run-seed" className="sl-input" style={{ paddingTop: 5 }} type="file" accept=".csv,text/csv" onChange={(event) => event.target.files?.[0] && handleCsv(event.target.files[0])} />
              </div>
              <div className="sl-field">
                <label>{lang === "zh" ? "种子公司" : "Seed companies"}</label>
                <span className="sl-hint" style={{ paddingTop: 8 }}>{seedDomains.length > 0 ? (lang === "zh" ? "已导入 " + seedDomains.length + " 个公司/域名" : seedDomains.length + " seed domains") : (lang === "zh" ? "未上传（可选）" : "None (optional)")}</span>
              </div>
            </div>
          </section>

          <section className="sl-card sl-form-card">
            <div className="sl-form-head"><span className="sl-step-no">03</span><span className="sl-micro">{lang === "zh" ? "看什么信号" : "Signals to watch"}</span></div>
            <div className="sl-toggles" role="group" aria-label={t.signalTypes}>
              {Object.keys(SIGNAL_LABEL).filter((type) => SIGNAL_DESCRIPTIONS[type]).map((type) => {
                const on = signalTypes.includes(type);
                const desc = SIGNAL_DESCRIPTIONS[type];
                return (
                  <label key={type} className={"sl-toggle" + (on ? " is-on" : "")} title={desc[lang]}>
                    <input type="checkbox" checked={on} onChange={() => toggleSignal(type)} />
                    {lang === "zh" ? SIGNAL_LABEL[type].zh : SIGNAL_LABEL[type].en}
                  </label>
                );
              })}
            </div>
            <div className="sl-2col">
              <div className="sl-field">
                <label htmlFor="run-window">{t.timeWindow}</label>
                <input id="run-window" className="sl-input" type="number" min={1} max={90} value={windowDays} onChange={(event) => setWindowDays(Number(event.target.value))} />
              </div>
              <div className="sl-field">
                <label>{lang === "zh" ? "时间窗预设" : "Presets"}</label>
                <div className="sl-seg" role="group">
                  {[30, 60, 90].map((days) => (
                    <button key={days} type="button" className={"sl-seg-btn" + (windowDays === days ? " is-on" : "")} onClick={() => setWindowDays(days)}>{days}{lang === "zh" ? " 天" : "d"}</button>
                  ))}
                </div>
              </div>
            </div>
          </section>

          <section className="sl-card sl-form-card">
            <div className="sl-form-head"><span className="sl-step-no">04</span><span className="sl-micro">{lang === "zh" ? "怎么跑" : "How to run"}</span></div>
            <div style={{ display: "flex", gap: 18, flexWrap: "wrap", alignItems: "flex-start" }}>
              <div className="sl-field">
                <label>{t.mode}</label>
                <div className="sl-seg" role="group" aria-label={t.mode}>
                  <button type="button" className={"sl-seg-btn" + (mode === "fixture" ? " is-on" : "")} onClick={() => setMode("fixture")}>{t.fixture}</button>
                  <button type="button" className={"sl-seg-btn" + (mode === "live" ? " is-on" : "")} onClick={() => setMode("live")}>{t.live}</button>
                </div>
              </div>
              <div className="sl-field">
                <label>{lang === "zh" ? "官网富化（可选）" : "Enrichment (optional)"}</label>
                <div className="sl-toggles">
                  <label className={"sl-toggle" + (enrichment.website_health ? " is-on" : "")}>
                    <input type="checkbox" checked={enrichment.website_health} onChange={() => setEnrichment({ ...enrichment, website_health: !enrichment.website_health })} />
                    {lang === "zh" ? "官网健康检查（AEO 29 项）" : "Website health (29 AEO checks)"}
                  </label>
                  <label className={"sl-toggle" + (enrichment.sitemap ? " is-on" : "")}>
                    <input type="checkbox" checked={enrichment.sitemap} onChange={() => setEnrichment({ ...enrichment, sitemap: !enrichment.sitemap })} />
                    {lang === "zh" ? "sitemap 结构分析" : "Sitemap analysis"}
                  </label>
                </div>
              </div>
            </div>
            {mode === "fixture" && (
              <div className="sl-warn" role="note">{lang === "zh" ? "当前是演示模式：数据来自内置 fixture，仅用于体验流程，不代表真实商机。" : "Fixture mode uses built-in demo data — not real opportunities."}</div>
            )}
            {error && <div className="sl-err">{error}</div>}
            <div style={{ display: "flex", alignItems: "center", gap: 10, marginTop: 2 }}>
              <button type="button" className="sl-btn sl-btn-primary" disabled={busy || keywordList.length === 0} onClick={submit}>
                {busy ? (lang === "zh" ? "正在创建…" : "Creating…") : (lang === "zh" ? "开始运行" : "Run")}
              </button>
              <span className="sl-hint">{lang === "zh" ? "提交后在本机后台运行，可随时查看进度。" : "Runs locally; watch progress on the run page."}</span>
            </div>
          </section>
        </div>

        <aside style={{ display: "flex", flexDirection: "column", gap: 14 }}>
          <section className="sl-card">
            <div className="sl-micro" style={{ marginBottom: 10 }}>{lang === "zh" ? "本次运行将做什么" : "What will run"}</div>
            <div className="sl-kvline"><span>{lang === "zh" ? "关键词" : "Keywords"}</span><b>{keywordList.length}</b></div>
            <div className="sl-kvline"><span>{lang === "zh" ? "行业范围" : "Industry scope"}</span><b>{industryInclude}{selectedIndustry ? " · " + selectedIndustry.name_zh : ""}</b></div>
            <div className="sl-kvline"><span>{lang === "zh" ? "信号类型" : "Signal types"}</span><b>{signalTypes.length}</b></div>
            <div className="sl-kvline"><span>{lang === "zh" ? "模式" : "Mode"}</span><b>{mode === "fixture" ? t.fixture : t.live}</b></div>
            <div className="sl-kvline"><span>{lang === "zh" ? "时间窗" : "Window"}</span><b>{windowDays} {lang === "zh" ? "天" : "d"}</b></div>
            <div className="sl-qfoot" style={{ marginTop: 10 }}>
              {lang === "zh" ? "产物只会是「有 Evidence 的商机」：证据不足的公司进入未解决线索，不会凑数。" : "Only evidence-backed opportunities are produced."}
            </div>
          </section>

          <section className="sl-card">
            <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", marginBottom: 6 }}>
              <span className="sl-micro">{t.recentRuns}</span>
              <Link href="/runs" className="sl-muted" style={{ fontSize: 11.5 }}>{lang === "zh" ? "全部 →" : "All →"}</Link>
            </div>
            {recent.length === 0 && <p className="sl-muted" style={{ margin: "8px 0 0" }}>{t.noResults}</p>}
            {recent.slice(0, 8).map((run) => (
              <Link key={run.id} href={"/runs/detail?id=" + run.id} className="sl-recent-row">
                <span className={"sl-badge " + (run.mode === "fixture" ? "sl-badge-warn" : "sl-badge-brand")}>{run.mode === "fixture" ? "fixture" : "live"}</span>
                <span style={{ minWidth: 0, flex: 1 }}>
                  <span className="t" style={{ display: "block", overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>#{run.id} · {run.icp_name || "ICP"}</span>
                  <span className="s">{run.counts?.opportunities ?? 0} {lang === "zh" ? "商机" : "opps"} · {relativeTime(run.created_at ?? run.finished_at, lang)}</span>
                </span>
                <StatusBadge status={run.status} />
              </Link>
            ))}
          </section>
        </aside>
      </div>
    </div>
  );
}
