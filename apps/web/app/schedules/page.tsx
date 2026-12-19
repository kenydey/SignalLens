"use client";

import { useEffect, useState } from "react";
import { apiGet, apiSend, type ScheduleItem } from "../lib/api";
import { useI18n } from "../lib/i18n";

const PRESETS = [
  { label: "每天 09:00", cron: "0 9 * * *" },
  { label: "每周一 09:00", cron: "0 9 * * 1" },
  { label: "每月 1 日 09:00", cron: "0 9 1 * *" },
];

export default function SchedulesPage() {
  const { t } = useI18n();
  const [items, setItems] = useState<ScheduleItem[]>([]);
  const [name, setName] = useState("");
  const [cron, setCron] = useState(PRESETS[0].cron);
  const [keywords, setKeywords] = useState("");
  const [mode, setMode] = useState<"live" | "fixture">("fixture");
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);

  async function load() {
    try {
      setItems(await apiGet<ScheduleItem[]>("/schedules"));
    } catch (err) {
      setError(err instanceof Error ? err.message : "加载失败");
    }
  }

  useEffect(() => {
    load();
  }, []);

  async function create() {
    try {
      await apiSend("POST", "/schedules", {
        name,
        cron,
        timezone: "Asia/Shanghai",
        mode,
        icp: {
          name,
          keywords: keywords.split(/[\n,，]/).map((x) => x.trim()).filter(Boolean),
          signal_types: ["expansion", "hiring"],
          time_window_days: 30,
          industry_filter: { scheme: "GBT_4754_2017_XG1", version: "GBT_4754_2017_XG1", include: ["C"], include_descendants: true },
        },
      });
      setMessage("已创建");
      setName("");
      setKeywords("");
      load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "创建失败");
    }
  }

  async function toggle(item: ScheduleItem) {
    await apiSend("PATCH", `/schedules/${item.id}`, { enabled: !item.enabled });
    load();
  }

  async function runNow(item: ScheduleItem) {
    try {
      const run = await apiSend<{ id: number }>("POST", `/schedules/${item.id}/run-now`);
      setMessage(`已触发 run #${run.id}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "触发失败");
    }
  }

  return (
    <div>
      <h1>{t.schedules}</h1>
      <div className="card">
        <div className="row">
          <input placeholder="名称" value={name} onChange={(e) => setName(e.target.value)} />
          <select value={cron} onChange={(e) => setCron(e.target.value)}>
            {PRESETS.map((preset) => <option key={preset.cron} value={preset.cron}>{preset.label}</option>)}
          </select>
          <input placeholder="自定义 cron" value={cron} onChange={(e) => setCron(e.target.value)} />
          <select value={mode} onChange={(e) => setMode(e.target.value as "live" | "fixture")}>
            <option value="fixture">{t.fixture}</option>
            <option value="live">{t.live}</option>
          </select>
        </div>
        <div className="field" style={{ marginTop: 8 }}>
          <label>{t.keywords}</label>
          <textarea rows={2} value={keywords} onChange={(e) => setKeywords(e.target.value)} />
        </div>
        {error && <div className="error-box">{error}</div>}
        {message && <div className="warn-box">{message}</div>}
        <button className="primary" style={{ marginTop: 8 }} onClick={create}>创建计划</button>
      </div>
      <div className="card" style={{ padding: 0 }}>
        <table>
          <thead><tr><th>名称</th><th>cron</th><th>时区</th><th>下次运行</th><th>状态</th><th>操作</th></tr></thead>
          <tbody>
            {items.map((item) => (
              <tr key={item.id}>
                <td>{item.name}</td>
                <td>{item.cron ?? `${item.interval_seconds ?? "-"}s`}</td>
                <td>{item.timezone}</td>
                <td>{item.next_run_at ?? "—"}</td>
                <td>{item.enabled ? "启用" : "停用"}</td>
                <td>
                  <button onClick={() => toggle(item)}>{item.enabled ? "停用" : "启用"}</button>
                  <button onClick={() => runNow(item)}>立即运行</button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
