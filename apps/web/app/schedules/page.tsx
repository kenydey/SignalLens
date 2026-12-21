"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { apiGet, apiSend, type ScheduleItem } from "../lib/api";
import { prettyDate, relativeTime } from "../lib/format";
import { useI18n } from "../lib/i18n";

const PRESETS = [
  { zh: "每天 09:00", en: "Daily 09:00", cron: "0 9 * * *" },
  { zh: "每周一 09:00", en: "Mondays 09:00", cron: "0 9 * * 1" },
  { zh: "每月 1 日 09:00", en: "1st of month 09:00", cron: "0 9 1 * *" },
];

export default function SchedulesPage() {
  const { lang } = useI18n();
  const [items, setItems] = useState<ScheduleItem[]>([]);
  const [name, setName] = useState("");
  const [cron, setCron] = useState(PRESETS[0].cron);
  const [keywords, setKeywords] = useState("");
  const [mode, setMode] = useState<"live" | "fixture">("fixture");
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function load() {
    try {
      setItems(await apiGet<ScheduleItem[]>("/schedules"));
    } catch (err) {
      setError(err instanceof Error ? err.message : (lang === "zh" ? "加载失败" : "Failed to load"));
    }
  }

  useEffect(() => {
    void load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  async function create() {
    if (busy) return;
    setBusy(true);
    setError(null);
    setMessage(null);
    try {
      await apiSend("POST", "/schedules", {
        name,
        cron,
        timezone: "Asia/Shanghai",
        mode,
        icp: {
          name,
          keywords: keywords.split(/[\n,，]/).map((part) => part.trim()).filter(Boolean),
          signal_types: ["expansion", "hiring"],
          time_window_days: 30,
          industry_filter: { scheme: "GBT_4754_2017_XG1", version: "GBT_4754_2017_XG1", include: ["C"], include_descendants: true },
        },
      });
      setMessage(lang === "zh" ? "已创建周期任务" : "Schedule created");
      setName("");
      setKeywords("");
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : (lang === "zh" ? "创建失败" : "Failed to create"));
    } finally {
      setBusy(false);
    }
  }

  async function toggle(item: ScheduleItem) {
    try {
      await apiSend("PATCH", "/schedules/" + item.id, { enabled: !item.enabled });
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : (lang === "zh" ? "操作失败" : "Failed"));
    }
  }

  async function runNow(item: ScheduleItem) {
    try {
      const run = await apiSend<{ id: number }>("POST", "/schedules/" + item.id + "/run-now");
      setMessage((lang === "zh" ? "已触发运行 #" : "Triggered run #") + run.id);
    } catch (err) {
      setError(err instanceof Error ? err.message : (lang === "zh" ? "触发失败" : "Failed to trigger"));
    }
  }

  async function remove(item: ScheduleItem) {
    if (!window.confirm(lang === "zh" ? "确认删除该周期任务？" : "Delete this schedule?")) return;
    try {
      await apiSend("DELETE", "/schedules/" + item.id);
      setMessage(lang === "zh" ? "已删除" : "Deleted");
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : (lang === "zh" ? "删除失败" : "Failed to delete"));
    }
  }

  return (
    <div>
      <div style={{ marginBottom: 16 }}>
        <h1 className="sl-h1">{lang === "zh" ? "周期任务" : "Schedules"}</h1>
        <p className="sl-muted" style={{ margin: "4px 0 0", fontSize: 13 }}>
          {lang === "zh" ? "按固定节奏自动重跑一轮信号搜索；每次运行仍走完整的证据与评分流程。" : "Re-run a signal search on a fixed cadence; every run still goes through the full evidence pipeline."}
        </p>
      </div>

      <section className="sl-card sl-form-card" style={{ marginBottom: 16 }}>
        <div className="sl-form-head"><span className="sl-step-no">+</span><span className="sl-micro">{lang === "zh" ? "新建周期任务" : "New schedule"}</span></div>
        <div className="sl-3col">
          <div className="sl-field">
            <label htmlFor="sched-name">{lang === "zh" ? "名称" : "Name"}</label>
            <input id="sched-name" className="sl-input" value={name} onChange={(event) => setName(event.target.value)} placeholder={lang === "zh" ? "例如：制造业扩产周报" : "e.g. Manufacturing expansion weekly"} />
          </div>
          <div className="sl-field">
            <label htmlFor="sched-cron">{lang === "zh" ? "频率（预设）" : "Cadence (preset)"}</label>
            <select id="sched-cron" className="sl-select" value={cron} onChange={(event) => setCron(event.target.value)}>
              {PRESETS.map((preset) => <option key={preset.cron} value={preset.cron}>{lang === "zh" ? preset.zh : preset.en}</option>)}
            </select>
          </div>
          <div className="sl-field">
            <label htmlFor="sched-mode">{lang === "zh" ? "运行模式" : "Mode"}</label>
            <select id="sched-mode" className="sl-select" value={mode} onChange={(event) => setMode(event.target.value as "live" | "fixture")}>
              <option value="fixture">{lang === "zh" ? "Mock 演示" : "Fixture demo"}</option>
              <option value="live">{lang === "zh" ? "真实搜索" : "Live"}</option>
            </select>
          </div>
        </div>
        <div className="sl-2col">
          <div className="sl-field">
            <label htmlFor="sched-cron-custom">{lang === "zh" ? "自定义 cron" : "Custom cron"}</label>
            <input id="sched-cron-custom" className="sl-input sl-mono" style={{ fontSize: 12.5 }} value={cron} onChange={(event) => setCron(event.target.value)} placeholder="0 9 * * *" />
          </div>
          <div className="sl-field">
            <label htmlFor="sched-keywords">{lang === "zh" ? "关键词（每行一个或逗号分隔）" : "Keywords (one per line or comma-separated)"}</label>
            <textarea id="sched-keywords" className="sl-textarea" rows={2} value={keywords} onChange={(event) => setKeywords(event.target.value)} />
          </div>
        </div>
        {error && <div className="sl-err">{error}</div>}
        {message && <div className="sl-compliance">{message}</div>}
        <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
          <button type="button" className="sl-btn sl-btn-primary" disabled={busy || !name.trim()} onClick={create}>
            {busy ? (lang === "zh" ? "创建中…" : "Creating…") : (lang === "zh" ? "创建计划" : "Create schedule")}
          </button>
          <span className="sl-hint">{lang === "zh" ? "固定信号类型：扩张/扩产、招聘；行业范围：GB/T C 类及其后代。" : "Fixed signal types: expansion, hiring; scope: GB/T C and descendants."}</span>
        </div>
      </section>

      <div className="sl-tablecard">
        <div className="sl-list-head">
          <span className="sl-list-title">{lang === "zh" ? "计划" : "Schedules"} <b>{items.length}</b></span>
        </div>
        {items.length === 0 && (
          <div className="sl-empty">
            <strong>{lang === "zh" ? "还没有周期任务" : "No schedules yet"}</strong>
            <span>{lang === "zh" ? "用上方表单创建第一个。" : "Create your first one above."}</span>
          </div>
        )}
        {items.map((item) => (
          <div key={item.id} className="sl-sched-row">
            <div style={{ minWidth: 0 }}>
              <div style={{ fontWeight: 650, fontSize: 13.5, display: "flex", alignItems: "center", gap: 8, flexWrap: "wrap" }}>
                {item.name}
                <span className={"sl-badge " + (item.mode === "fixture" ? "sl-badge-warn" : "sl-badge-brand")}>{item.mode === "fixture" ? (lang === "zh" ? "演示" : "fixture") : (lang === "zh" ? "真实" : "live")}</span>
                <span className={"sl-badge " + (item.enabled ? "sl-badge-ok" : "sl-badge-neutral")}>{item.enabled ? (lang === "zh" ? "启用" : "enabled") : (lang === "zh" ? "停用" : "paused")}</span>
              </div>
              <div className="sl-muted" style={{ fontSize: 12, marginTop: 3 }}>
                <span className="sl-mono">{item.cron ?? (item.interval_seconds ?? "-") + "s"}</span> · {item.timezone}
                {item.last_run_id && (
                  <> · {lang === "zh" ? "上次运行 " : "last run "}<Link href={"/runs/detail?id=" + item.last_run_id}>#{item.last_run_id}</Link></>
                )}
              </div>
            </div>
            <div style={{ fontSize: 12.5, color: "var(--sl-ink-2)" }}>
              <span className="sl-muted" style={{ fontSize: 11.5, display: "block" }}>{lang === "zh" ? "下次运行" : "Next run"}</span>
              {item.next_run_at ? <span title={prettyDate(item.next_run_at)}>{prettyDate(item.next_run_at)} · {relativeTime(item.next_run_at, lang)}</span> : "—"}
            </div>
            <div style={{ display: "flex", gap: 6, flexWrap: "wrap", justifyContent: "flex-end" }}>
              <button type="button" className="sl-btn sl-btn-sm" onClick={() => toggle(item)}>{item.enabled ? (lang === "zh" ? "停用" : "Pause") : (lang === "zh" ? "启用" : "Enable")}</button>
              <button type="button" className="sl-btn sl-btn-sm" onClick={() => runNow(item)}>{lang === "zh" ? "立即运行" : "Run now"}</button>
              <button type="button" className="sl-btn sl-btn-sm sl-btn-danger" onClick={() => remove(item)}>{lang === "zh" ? "删除" : "Delete"}</button>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
