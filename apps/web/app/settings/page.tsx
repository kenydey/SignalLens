"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { apiGet, apiSend, type SettingsTestResult, type SettingsView } from "../lib/api";
import { useI18n } from "../lib/i18n";
import {
  buildValuesPayload, dirtyValueFields, moveSource, toDraft, toggleSource, type SettingDraft,
} from "../lib/settings-form";

type TestState = { ok: boolean; detail: string };

const TOC = [
  { id: "set-llm", zh: "大模型", en: "LLM" },
  { id: "set-search", zh: "搜索引擎", en: "Search engines" },
  { id: "set-sources", zh: "信息源策略", en: "Source policy" },
  { id: "set-network", zh: "抓取与网络", en: "Fetch & network" },
  { id: "set-runtime", zh: "运行与导出", en: "Run & export" },
  { id: "set-webhook", zh: "Webhook", en: "Webhook" },
  { id: "set-system", zh: "系统信息", en: "System info" },
];

const LLM_ALL = ["deepseek", "ollama"];

export default function SettingsPage() {
  const { lang } = useI18n();
  const [view, setView] = useState<SettingsView | null>(null);
  const [draft, setDraft] = useState<SettingDraft>({});
  const [secrets, setSecrets] = useState<Record<string, string>>({});
  const [cleared, setCleared] = useState<Record<string, boolean>>({});
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [saveError, setSaveError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [testing, setTesting] = useState<string | null>(null);
  const [testResults, setTestResults] = useState<Record<string, TestState>>({});

  const applyView = useCallback((next: SettingsView) => {
    setView(next);
    setDraft(toDraft(next.values));
    setSecrets({});
    setCleared({});
  }, []);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      applyView(await apiGet<SettingsView>("/settings"));
    } catch (err) {
      setError(err instanceof Error ? err.message : "load failed");
    } finally {
      setLoading(false);
    }
  }, [applyView]);

  useEffect(() => {
    void load();
  }, [load]);

  const initialDraft = useMemo(() => (view ? toDraft(view.values) : {}), [view]);
  const dirty = useMemo(() => dirtyValueFields(initialDraft, draft), [initialDraft, draft]);
  const secretDirty = useMemo(
    () => Object.entries(secrets).filter(([, value]) => value.trim() !== "").map(([key]) => key),
    [secrets],
  );
  const clearedKeys = useMemo(() => Object.keys(cleared).filter((key) => cleared[key]), [cleared]);
  const dirtyCount = dirty.length + secretDirty.length + clearedKeys.length;

  async function save() {
    const built = buildValuesPayload(draft, dirty);
    if (built.error) {
      setSaveError((lang === "zh" ? "字段值非法：" : "Invalid value: ") + built.error);
      return;
    }
    const secretPayload: Record<string, string | null> = {};
    for (const key of secretDirty) secretPayload[key] = secrets[key].trim();
    for (const key of clearedKeys) secretPayload[key] = null;
    setSaving(true);
    setSaveError(null);
    setMessage(null);
    try {
      const updated = await apiSend<SettingsView>("PUT", "/settings", { values: built.values, secrets: secretPayload });
      applyView(updated);
      setMessage(lang === "zh" ? "已保存，下一轮运行生效" : "Saved; takes effect on the next run");
    } catch (err) {
      setSaveError(err instanceof Error ? err.message.slice(0, 600) : "save failed");
    } finally {
      setSaving(false);
    }
  }

  async function resetAll() {
    if (!window.confirm(lang === "zh" ? "确认恢复所有设置为默认（清除设置页保存的全部覆盖值，含密钥）？" : "Reset all settings to defaults (clears all saved overrides and secrets)?")) return;
    setSaving(true);
    setSaveError(null);
    setMessage(null);
    try {
      const updated = await apiSend<SettingsView>("POST", "/settings/reset", { section: "all" });
      applyView(updated);
      setMessage(lang === "zh" ? "已恢复默认" : "Reset to defaults");
    } catch (err) {
      setSaveError(err instanceof Error ? err.message.slice(0, 600) : "reset failed");
    } finally {
      setSaving(false);
    }
  }

  async function testConnection(kind: "llm" | "search", provider: string) {
    const key = kind + ":" + provider;
    setTesting(key);
    try {
      const res = await apiSend<SettingsTestResult>("POST", "/settings/test", { kind, provider });
      setTestResults((prev) => ({ ...prev, [key]: { ok: res.ok, detail: res.detail + " · " + res.latency_ms + "ms" } }));
    } catch (err) {
      setTestResults((prev) => ({ ...prev, [key]: { ok: false, detail: err instanceof Error ? err.message.slice(0, 220) : "failed" } }));
    } finally {
      setTesting(null);
    }
  }

  if (loading) {
    return (
      <div style={{ display: "flex", flexDirection: "column", gap: 12 }}>
        <div className="sl-skeleton" style={{ height: 30, width: "30%" }} />
        <div className="sl-skeleton" style={{ height: 160 }} />
        <div className="sl-skeleton" style={{ height: 160 }} />
      </div>
    );
  }
  if (!view) return <div className="sl-err">{error ?? "failed to load settings"}</div>;

  function setField(field: string, value: string | boolean) {
    setDraft((prev) => ({ ...prev, [field]: value }));
  }
  const str = (field: string): string => String(draft[field] ?? "");
  const sourceOrder = str("search_source_order").split(",").map((item) => item.trim()).filter(Boolean);
  const llmOrder = str("llm_provider_order").split(",").map((item) => item.trim()).filter(Boolean);
  const orderedSources = [
    ...sourceOrder,
    ...view.providers.map((p) => p.name).filter((name) => !sourceOrder.includes(name)),
  ];
  const orderedLlm = [...llmOrder, ...LLM_ALL.filter((name) => !llmOrder.includes(name))];
  const testDisabled = testing !== null || dirtyCount > 0;

  function secretBlock(field: string, label: string) {
    const meta = view?.secrets[field] ?? { configured: false, hint: "" };
    const isCleared = Boolean(cleared[field]);
    return (
      <div className="sl-field">
        <label>
          {label}{" "}
          <span className={"sl-badge " + (meta.configured && !isCleared ? "sl-badge-ok" : "sl-badge-outline")} style={{ height: 18 }}>
            {meta.configured ? (isCleared ? (lang === "zh" ? "将清除" : "will clear") : (lang === "zh" ? "已配置 " + meta.hint : "configured " + meta.hint)) : (lang === "zh" ? "未配置" : "not configured")}
          </span>
        </label>
        <div style={{ display: "flex", gap: 6, flexWrap: "wrap", alignItems: "center" }}>
          <input
            className="sl-input"
            type="password"
            autoComplete="new-password"
            style={{ flex: "1 1 220px", minWidth: 0 }}
            aria-label={label}
            placeholder={meta.configured ? (lang === "zh" ? "留空保持不变（" + meta.hint + "）" : "Leave blank to keep (" + meta.hint + ")") : (lang === "zh" ? "未配置" : "Not configured")}
            value={secrets[field] ?? ""}
            disabled={isCleared}
            onChange={(event) => {
              setSecrets((prev) => ({ ...prev, [field]: event.target.value }));
              if (cleared[field]) setCleared((prev) => ({ ...prev, [field]: false }));
            }}
          />
          {meta.configured && (
            <button
              type="button"
              className={"sl-btn sl-btn-sm" + (isCleared ? " sl-btn-primary" : "")}
              onClick={() => setCleared((prev) => ({ ...prev, [field]: !prev[field] }))}
            >
              {isCleared ? (lang === "zh" ? "撤销清除" : "Undo clear") : (lang === "zh" ? "清除" : "Clear")}
            </button>
          )}
        </div>
      </div>
    );
  }

  function testBlock(kind: "llm" | "search", provider: string, label: string) {
    const key = kind + ":" + provider;
    const result = testResults[key];
    return (
      <div style={{ display: "flex", alignItems: "center", gap: 8, flexWrap: "wrap" }}>
        <button type="button" className="sl-btn sl-btn-sm" disabled={testDisabled || testing === key} onClick={() => void testConnection(kind, provider)}>
          {testing === key ? (lang === "zh" ? "测试中…" : "Testing…") : (lang === "zh" ? "测试连接" : "Test connection")} · {label}
        </button>
        {result && (
          <span className={"sl-badge " + (result.ok ? "sl-badge-ok" : "sl-badge-err")} title={result.detail} style={{ whiteSpace: "normal", height: "auto", padding: "2px 8px" }}>
            {result.ok ? "OK" : "FAIL"} · {result.detail}
          </span>
        )}
      </div>
    );
  }

  return (
    <div>
      <div style={{ display: "flex", alignItems: "center", gap: 10, flexWrap: "wrap", marginBottom: 14 }}>
        <div style={{ flex: 1, minWidth: 220 }}>
          <h1 className="sl-h1">{lang === "zh" ? "设置" : "Settings"}</h1>
          <p className="sl-muted" style={{ margin: "4px 0 0", fontSize: 13 }}>
            {lang === "zh" ? "配置大模型、搜索引擎、信息源策略、抓取网络与运行参数。保存后写入本地数据库，下一轮运行生效。" : "Configure LLM, search engines, source policy, network and run parameters. Saved locally; applies to the next run."}
          </p>
        </div>
        {dirtyCount > 0 && <span className="sl-badge sl-badge-warn">{lang === "zh" ? "未保存更改 " + dirtyCount + " 项" : dirtyCount + " unsaved changes"}</span>}
      </div>

      {error && <div className="sl-err" style={{ marginBottom: 10 }}>{error}</div>}
      {saveError && <div className="sl-err" style={{ marginBottom: 10 }}>{saveError}</div>}
      {message && <div className="sl-compliance" style={{ marginBottom: 10 }}>{message}</div>}

      <div className="sl-compliance-grid">
        <aside className="sl-toc" aria-label={lang === "zh" ? "目录" : "Contents"}>
          <div className="sl-micro" style={{ marginBottom: 8 }}>{lang === "zh" ? "目录" : "Contents"}</div>
          {TOC.map((item, index) => (
            <a key={item.id} href={"#" + item.id} className="sl-toc-link">
              <span className="sl-toc-no">{String(index + 1).padStart(2, "0")}</span>
              {lang === "zh" ? item.zh : item.en}
            </a>
          ))}
          <div className="sl-hint" style={{ marginTop: 10 }}>
            {lang === "zh" ? "密钥只写不读：接口只返回是否已配置与末 4 位提示。测试连接使用已保存的配置。" : "Secrets are write-only: only configured state and last-4 hint are returned. Connection tests use saved config."}
          </div>
        </aside>

        <div style={{ display: "flex", flexDirection: "column", gap: 14, minWidth: 0 }}>
          <section className="sl-card" id="set-llm">
            <div className="sl-form-head" style={{ marginBottom: 8 }}><span className="sl-step-no">01</span><h2 className="sl-h2">{lang === "zh" ? "大模型（LLM）" : "LLM"}</h2></div>
            <p className="sl-hint" style={{ marginTop: 0 }}>
              {lang === "zh" ? "LLM 仅用于生成商机解释（rationale / next_action）：输出必须通过引文校验（逐字命中 Evidence 原文）才采用，否则自动回退规则模板。默认关闭（off）。" : "LLM only writes opportunity explanations; output must pass verbatim citation checks against Evidence, otherwise falls back to rules. Default: off."}
            </p>
            <div className="sl-2col" style={{ marginBottom: 10 }}>
              <div className="sl-field">
                <label>{lang === "zh" ? "LLM 总开关" : "LLM mode"}</label>
                <div className="sl-seg" role="group">
                  <button type="button" className={"sl-seg-btn" + (str("llm_enabled") === "off" ? " is-on" : "")} onClick={() => setField("llm_enabled", "off")}>{lang === "zh" ? "off · 仅规则" : "off · rules only"}</button>
                  <button type="button" className={"sl-seg-btn" + (str("llm_enabled") === "auto" ? " is-on" : "")} onClick={() => setField("llm_enabled", "auto")}>{lang === "zh" ? "auto · 有可用模型时启用" : "auto · when available"}</button>
                </div>
              </div>
              <div className="sl-field">
                <label htmlFor="llm-timeout">{lang === "zh" ? "请求超时（秒）" : "Request timeout (s)"}</label>
                <input id="llm-timeout" className="sl-input" type="number" min={5} max={300} value={str("llm_request_timeout_seconds")} onChange={(event) => setField("llm_request_timeout_seconds", event.target.value)} />
              </div>
            </div>
            <div className="sl-field" style={{ marginBottom: 8 }}>
              <label>{lang === "zh" ? "Provider 顺序（先尝试排在前面的；勾选启用）" : "Provider order (tried in order; check to enable)"}</label>
              {orderedLlm.map((name, index) => {
                const on = llmOrder.includes(name);
                return (
                  <div key={name} style={{ display: "flex", alignItems: "center", gap: 8, padding: "4px 0" }}>
                    <input type="checkbox" checked={on} onChange={(event) => { const next = toggleSource(llmOrder, name, event.target.checked); setField("llm_provider_order", next.join(",")); }} aria-label={"enable " + name} />
                    <span className="sl-code">{on ? index + 1 : "—"}</span>
                    <span style={{ fontWeight: 600, fontSize: 13 }}>{name === "deepseek" ? "DeepSeek（云端 API）" : "Ollama（本地模型）"}</span>
                    {on && (
                      <>
                        <button type="button" className="sl-btn sl-btn-sm" disabled={index === 0} onClick={() => setField("llm_provider_order", moveSource(llmOrder, name, -1).join(","))}>↑</button>
                        <button type="button" className="sl-btn sl-btn-sm" disabled={index === llmOrder.length - 1} onClick={() => setField("llm_provider_order", moveSource(llmOrder, name, 1).join(","))}>↓</button>
                      </>
                    )}
                  </div>
                );
              })}
            </div>
            <div className="sl-evidence" style={{ marginBottom: 10 }}>
              <div className="sl-micro" style={{ marginBottom: 8 }}>DeepSeek</div>
              <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
                {secretBlock("deepseek_api_key", lang === "zh" ? "DeepSeek API Key" : "DeepSeek API key")}
                <div className="sl-2col">
                  <div className="sl-field"><label htmlFor="ds-url">{lang === "zh" ? "Base URL" : "Base URL"}</label><input id="ds-url" className="sl-input" value={str("deepseek_base_url")} onChange={(event) => setField("deepseek_base_url", event.target.value)} /></div>
                  <div className="sl-field"><label htmlFor="ds-model">{lang === "zh" ? "模型名" : "Model"}</label><input id="ds-model" className="sl-input" value={str("deepseek_model")} onChange={(event) => setField("deepseek_model", event.target.value)} /></div>
                </div>
                {testBlock("llm", "deepseek", "DeepSeek")}
              </div>
            </div>
            <div className="sl-evidence">
              <div className="sl-micro" style={{ marginBottom: 8 }}>Ollama（{lang === "zh" ? "本地，无需 Key" : "local, no key"}）</div>
              <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
                <div className="sl-2col">
                  <div className="sl-field"><label htmlFor="ol-url">{lang === "zh" ? "Base URL" : "Base URL"}</label><input id="ol-url" className="sl-input" value={str("ollama_base_url")} onChange={(event) => setField("ollama_base_url", event.target.value)} /></div>
                  <div className="sl-field"><label htmlFor="ol-model">{lang === "zh" ? "模型名" : "Model"}</label><input id="ol-model" className="sl-input" value={str("ollama_model")} onChange={(event) => setField("ollama_model", event.target.value)} /></div>
                </div>
                {testBlock("llm", "ollama", "Ollama")}
              </div>
            </div>
          </section>

          <section className="sl-card" id="set-search">
            <div className="sl-form-head" style={{ marginBottom: 8 }}><span className="sl-step-no">02</span><h2 className="sl-h2">{lang === "zh" ? "搜索引擎与信息源顺序" : "Search engines & source order"}</h2></div>
            <p className="sl-hint" style={{ marginTop: 0 }}>
              {lang === "zh" ? "按顺序把查询分配给来源；被策略拒绝或未配置 Key 的来源不会进入查询计划、不消耗查询预算。已内置 11 个来源。" : "Queries are distributed to sources in order; sources denied by policy or missing a key never enter the plan or consume budget."}
            </p>
            <div>
              {orderedSources.map((name) => {
                const provider = view.providers.find((item) => item.name === name);
                if (!provider) return null;
                const on = sourceOrder.includes(name);
                const idx = sourceOrder.indexOf(name);
                return (
                  <div key={name} className="sl-provider-row">
                    <div style={{ display: "flex", alignItems: "center", gap: 8, flexWrap: "wrap" }}>
                      <input type="checkbox" checked={on} onChange={(event) => setField("search_source_order", toggleSource(sourceOrder, name, event.target.checked).join(","))} aria-label={"enable " + name} />
                      <strong style={{ fontSize: 13 }}>{name}</strong>
                      <span className={"sl-badge " + (provider.tier === "tier0" ? "sl-badge-brand" : provider.tier === "tier1" ? "sl-badge-warn" : "sl-badge-info")}>{provider.tier}</span>
                      <span className={"sl-badge " + (provider.terms_status === "approved" ? "sl-badge-ok" : "sl-badge-warn")}>{provider.terms_status}</span>
                      {provider.requires_key && (
                        <span className={"sl-badge " + (provider.key_configured ? "sl-badge-ok" : "sl-badge-neutral")}>{provider.key_configured ? (lang === "zh" ? "Key 已配置" : "key set") : (lang === "zh" ? "需要 Key" : "needs key")}</span>
                      )}
                      <span className={"sl-badge " + (provider.allowed ? "sl-badge-ok" : "sl-badge-neutral")}>{provider.allowed ? (lang === "zh" ? "当前可用" : "allowed") : (lang === "zh" ? "当前不可用" : "blocked")}</span>
                      {on && (
                        <>
                          <button type="button" className="sl-btn sl-btn-sm" disabled={idx <= 0} onClick={() => setField("search_source_order", moveSource(sourceOrder, name, -1).join(","))}>↑</button>
                          <button type="button" className="sl-btn sl-btn-sm" disabled={idx < 0 || idx >= sourceOrder.length - 1} onClick={() => setField("search_source_order", moveSource(sourceOrder, name, 1).join(","))}>↓</button>
                        </>
                      )}
                      {provider.terms_url && <a href={provider.terms_url} target="_blank" rel="noreferrer" style={{ fontSize: 11.5 }}>{lang === "zh" ? "条款 ↗" : "terms ↗"}</a>}
                    </div>
                    {!provider.allowed && provider.deny_reason && provider.deny_reason !== "unknown" && (
                      <div className="sl-hint">{lang === "zh" ? "不可用原因：" : "Unavailable: "}{provider.deny_reason}</div>
                    )}
                    {provider.requires_key && provider.key_field && (
                      <div style={{ paddingLeft: 24 }}>{secretBlock(provider.key_field, (lang === "zh" ? "API Key · " : "API key · ") + name)}</div>
                    )}
                    {on && provider.allowed && (
                      <div style={{ paddingLeft: 24 }}>{testBlock("search", name, name)}</div>
                    )}
                  </div>
                );
              })}
            </div>
            <div className="sl-2col" style={{ marginTop: 10 }}>
              <div className="sl-field">
                <label htmlFor="search-queries">{lang === "zh" ? "每轮最多查询次数" : "Max queries per run"}</label>
                <input id="search-queries" className="sl-input" type="number" min={1} max={50} value={str("search_max_queries_per_run")} onChange={(event) => setField("search_max_queries_per_run", event.target.value)} />
              </div>
              <div className="sl-field">
                <label htmlFor="search-results">{lang === "zh" ? "每次查询最多结果数" : "Max results per query"}</label>
                <input id="search-results" className="sl-input" type="number" min={1} max={50} value={str("search_max_results_per_query")} onChange={(event) => setField("search_max_results_per_query", event.target.value)} />
              </div>
            </div>
          </section>

          <section className="sl-card" id="set-sources">
            <div className="sl-form-head" style={{ marginBottom: 8 }}><span className="sl-step-no">03</span><h2 className="sl-h2">{lang === "zh" ? "信息源策略" : "Source policy"}</h2></div>
            <p className="sl-hint" style={{ marginTop: 0 }}>
              {lang === "zh" ? "来源的 tier 与条款审核状态（approved / unreviewed）是内置合规基线，不可在此修改；本页只决定在允许范围内是否使用、" : "Source tier and terms review status are a built-in compliance baseline and read-only here. This page only controls usage within policy and "}
              {lang === "zh" ? "以及是否允许条款未审核的 Tier-1 来源。" : "whether unreviewed Tier-1 sources are allowed."}
            </p>
            <label className={"sl-toggle" + (Boolean(draft.allow_unreviewed_tier1) ? " is-on" : "")} style={{ height: "auto", padding: "8px 12px", marginBottom: 8 }}>
              <input type="checkbox" checked={Boolean(draft.allow_unreviewed_tier1)} onChange={(event) => setField("allow_unreviewed_tier1", event.target.checked)} />
              {lang === "zh" ? "允许条款未审核的 Tier-1 来源（ccgp、china_media、duckduckgo_html）" : "Allow unreviewed Tier-1 sources (ccgp, china_media, duckduckgo_html)"}
            </label>
            {Boolean(draft.allow_unreviewed_tier1) && (
              <div className="sl-warn" style={{ marginBottom: 8 }}>
                {lang === "zh" ? "开启后这些来源会进入查询计划并抓取页面；请自行确认目标站点的服务条款与 robots 规则。" : "Once enabled these sources enter the query plan and pages are fetched; confirm each site’s terms and robots yourself."}
              </div>
            )}
            <div className="sl-chipwrap">
              {view.providers.filter((p) => p.allowed).map((p) => <span key={p.name} className="sl-chip">{p.name}</span>)}
              {view.providers.filter((p) => p.allowed).length === 0 && <span className="sl-muted">{lang === "zh" ? "当前没有可用来源" : "No allowed sources"}</span>}
            </div>
            <div className="sl-hint" style={{ marginTop: 8 }}>{lang === "zh" ? "以上为已保存配置下的可用来源；修改后保存并刷新页面/下一轮运行生效。" : "Allowed sources under saved config; save and refresh / next run to apply changes."}</div>
          </section>

          <section className="sl-card" id="set-network">
            <div className="sl-form-head" style={{ marginBottom: 8 }}><span className="sl-step-no">04</span><h2 className="sl-h2">{lang === "zh" ? "抓取与网络" : "Fetch & network"}</h2></div>
            <div className="sl-2col" style={{ marginBottom: 10 }}>
              <div className="sl-field">
                <label>{lang === "zh" ? "robots.txt 抓取失败时" : "When robots.txt is unavailable"}</label>
                <div className="sl-seg" role="group">
                  <button type="button" className={"sl-seg-btn" + (str("robots_unknown_policy") === "deny" ? " is-on" : "")} onClick={() => setField("robots_unknown_policy", "deny")}>{lang === "zh" ? "deny · 保守禁止" : "deny · conservative"}</button>
                  <button type="button" className={"sl-seg-btn" + (str("robots_unknown_policy") === "allow" ? " is-on" : "")} onClick={() => setField("robots_unknown_policy", "allow")}>{lang === "zh" ? "allow · 允许抓取" : "allow"}</button>
                </div>
              </div>
              <div className="sl-field">
                <label htmlFor="net-interval">{lang === "zh" ? "请求最小间隔（秒）" : "Min interval between requests (s)"}</label>
                <input id="net-interval" className="sl-input" type="number" step="0.1" min={0} max={10} value={str("http_min_interval_seconds")} onChange={(event) => setField("http_min_interval_seconds", event.target.value)} />
              </div>
              <div className="sl-field">
                <label htmlFor="net-cache">{lang === "zh" ? "HTTP 缓存 TTL（秒）" : "HTTP cache TTL (s)"}</label>
                <input id="net-cache" className="sl-input" type="number" min={0} max={86400} value={str("http_cache_ttl_seconds")} onChange={(event) => setField("http_cache_ttl_seconds", event.target.value)} />
              </div>
              <div className="sl-field">
                <label htmlFor="net-sec">SEC EDGAR User-Agent（{lang === "zh" ? "需声明联系方式" : "must declare contact"}）</label>
                <input id="net-sec" className="sl-input" value={str("sec_user_agent")} onChange={(event) => setField("sec_user_agent", event.target.value)} />
              </div>
            </div>
          </section>

          <section className="sl-card" id="set-runtime">
            <div className="sl-form-head" style={{ marginBottom: 8 }}><span className="sl-step-no">05</span><h2 className="sl-h2">{lang === "zh" ? "运行与导出" : "Run & export"}</h2></div>
            <div className="sl-2col">
              <div className="sl-field">
                <label htmlFor="rt-timeout">{lang === "zh" ? "单轮运行硬超时（秒）" : "Hard timeout per run (s)"}</label>
                <input id="rt-timeout" className="sl-input" type="number" min={60} max={86400} value={str("run_hard_timeout_seconds")} onChange={(event) => setField("run_hard_timeout_seconds", event.target.value)} />
              </div>
              <div className="sl-field">
                <label htmlFor="rt-export">{lang === "zh" ? "导出最大行数" : "Max export rows"}</label>
                <input id="rt-export" className="sl-input" type="number" min={100} max={1000000} value={str("export_max_rows")} onChange={(event) => setField("export_max_rows", event.target.value)} />
              </div>
            </div>
          </section>

          <section className="sl-card" id="set-webhook">
            <div className="sl-form-head" style={{ marginBottom: 8 }}><span className="sl-step-no">06</span><h2 className="sl-h2">Webhook</h2></div>
            <p className="sl-hint" style={{ marginTop: 0 }}>
              {lang === "zh" ? "配置后每个新商机同步 POST 一次（HMAC-SHA256 签名）；留空 URL 则不投递。" : "When configured, each new opportunity triggers one synchronous POST (HMAC-SHA256 signed); empty URL disables."}
            </p>
            <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
              <div className="sl-field">
                <label htmlFor="wh-url">{lang === "zh" ? "Webhook URL（留空关闭）" : "Webhook URL (empty disables)"}</label>
                <input id="wh-url" className="sl-input" value={str("webhook_url")} placeholder="https://example.com/hook" onChange={(event) => setField("webhook_url", event.target.value)} />
              </div>
              {secretBlock("webhook_secret", "Webhook Secret")}
              <div className="sl-2col">
                <div className="sl-field"><label htmlFor="wh-timeout">{lang === "zh" ? "超时（秒）" : "Timeout (s)"}</label><input id="wh-timeout" className="sl-input" type="number" min={1} max={60} value={str("webhook_timeout_seconds")} onChange={(event) => setField("webhook_timeout_seconds", event.target.value)} /></div>
                <div className="sl-field"><label htmlFor="wh-attempts">{lang === "zh" ? "最大尝试次数" : "Max attempts"}</label><input id="wh-attempts" className="sl-input" type="number" min={1} max={10} value={str("webhook_max_attempts")} onChange={(event) => setField("webhook_max_attempts", event.target.value)} /></div>
              </div>
            </div>
          </section>

          <section className="sl-card" id="set-system">
            <div className="sl-form-head" style={{ marginBottom: 8 }}><span className="sl-step-no">07</span><h2 className="sl-h2">{lang === "zh" ? "系统信息（只读）" : "System info (read-only)"}</h2></div>
            <p className="sl-hint" style={{ marginTop: 0 }}>
              {lang === "zh" ? "以下为启动级/基础设施配置，请在 .env 中修改并重启。" : "Startup/infrastructure settings: change in .env and restart."}
            </p>
            {Object.entries(view.readonly).map(([key, value]) => (
              <div key={key} className="sl-kvline"><span className="sl-mono" style={{ fontSize: 11.5 }}>{key}</span><b className="sl-mono" style={{ fontSize: 11.5, wordBreak: "break-all", textAlign: "right" }}>{String(value)}</b></div>
            ))}
            {view.overridden.length > 0 && (
              <div style={{ marginTop: 10 }}>
                <div className="sl-micro" style={{ marginBottom: 6 }}>{lang === "zh" ? "已覆盖的字段" : "Overridden fields"}</div>
                <div className="sl-chipwrap">{view.overridden.map((key) => <span key={key} className="sl-chip">{key}</span>)}</div>
              </div>
            )}
          </section>
        </div>
      </div>

      <div className="sl-savebar">
        <span className="sl-muted" style={{ fontSize: 12 }}>
          {dirtyCount > 0 ? (lang === "zh" ? "未保存更改 " + dirtyCount + " 项" : dirtyCount + " unsaved changes") : (lang === "zh" ? "没有未保存的更改" : "No unsaved changes")}
        </span>
        <span style={{ flex: 1 }} />
        {dirtyCount > 0 && (
          <button type="button" className="sl-btn sl-btn-sm" onClick={() => applyView(view)}>{lang === "zh" ? "放弃更改" : "Discard"}</button>
        )}
        <button type="button" className="sl-btn sl-btn-sm sl-btn-danger" disabled={saving} onClick={() => void resetAll()}>{lang === "zh" ? "恢复默认" : "Reset all"}</button>
        <button type="button" className="sl-btn sl-btn-primary" disabled={saving || dirtyCount === 0} onClick={() => void save()}>
          {saving ? (lang === "zh" ? "保存中…" : "Saving…") : (lang === "zh" ? "保存设置" : "Save settings")}
        </button>
      </div>
    </div>
  );
}
