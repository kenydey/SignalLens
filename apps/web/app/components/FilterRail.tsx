"use client";

import Link from "next/link";
import type { OpportunityFacets, RunSummary } from "../lib/api";
import { signalLabel, stageLabel, STAGE_LABEL, type Stage } from "../lib/format";
import { SignalChip } from "./SignalChip";

export type WorkbenchFilters = { stages: string[]; signals: string[]; minScore: number };

const STAGE_ORDER: Stage[] = ["trigger", "research", "decision", "unknown"];

export function defaultFilters(): WorkbenchFilters {
  return { stages: [], signals: [], minScore: 0 };
}

export function FilterRail({
  run,
  facets,
  filters,
  onChange,
  lang,
}: {
  run: RunSummary | null;
  facets: OpportunityFacets | null;
  filters: WorkbenchFilters;
  onChange: (next: WorkbenchFilters) => void;
  lang: "zh" | "en";
}) {
  const stageCounts = facets?.by_stage ?? {};
  const signalCounts = facets?.by_signal ?? {};
  const stages = STAGE_ORDER.filter((stage) => stageCounts[stage] !== undefined || stageCounts[stage] > 0);
  if (stages.length === 0) stages.push(...STAGE_ORDER);
  const signalKeys = Object.keys(signalCounts).sort((a, b) => (signalCounts[b] ?? 0) - (signalCounts[a] ?? 0));
  const providedSignals = (run?.signal_types ?? []).filter((type) => !signalKeys.includes(type));

  function toggleStage(stage: string) {
    onChange({
      ...filters,
      stages: filters.stages.includes(stage) ? filters.stages.filter((item) => item !== stage) : [...filters.stages, stage],
    });
  }
  function toggleSignal(signal: string) {
    onChange({
      ...filters,
      signals: filters.signals.includes(signal) ? filters.signals.filter((item) => item !== signal) : [...filters.signals, signal],
    });
  }

  const industry = run?.industry_filter ?? {};
  const include = (industry.include ?? []).join(" · ");

  return (
    <div className="sl-rail">
      <div className="sl-card" style={{ padding: 16 }}>
        <div className="sl-brief-head">
          <span className="sl-micro">{lang === "zh" ? "ICP Brief" : "ICP Brief"}</span>
          {run && (
            <Link href={"/runs/detail?id=" + run.id} className="sl-muted" style={{ fontSize: 12 }}>
              {lang === "zh" ? "编辑 Brief" : "Edit Brief"}
            </Link>
          )}
        </div>
        {run ? (
          <>
            <div style={{ fontSize: 13.5, fontWeight: 650, marginTop: 6, lineHeight: 1.35 }}>{run.icp_name || (lang === "zh" ? "未命名 ICP" : "Untitled ICP")}</div>
            {run.offer && <p className="sl-muted" style={{ margin: "4px 0 10px", lineHeight: 1.5 }}>{run.offer}</p>}
            <div className="sl-kvline"><span>{lang === "zh" ? "行业" : "Industry"}</span><b>{include ? (industry.scheme ?? "") + " · " + include : "—"}</b></div>
            <div className="sl-kvline"><span>{lang === "zh" ? "时间窗" : "Window"}</span><b>{run.time_window_days ? run.time_window_days + (lang === "zh" ? " 天" : "d") : "—"}</b></div>
            <div className="sl-kvline"><span>{lang === "zh" ? "富化" : "Enrichment"}</span><b>{run.enrichment?.website_health || run.enrichment?.sitemap ? [run.enrichment?.website_health ? "website-health" : "", run.enrichment?.sitemap ? "sitemap" : ""].filter(Boolean).join(" · ") : (lang === "zh" ? "未开启" : "off")}</b></div>
            {(run.keywords ?? []).length > 0 && (
              <div className="sl-chipwrap" style={{ marginTop: 9 }}>
                {(run.keywords ?? []).slice(0, 8).map((keyword) => (
                  <span key={keyword} className="sl-chip">{keyword}</span>
                ))}
              </div>
            )}
          </>
        ) : (
          <p className="sl-muted" style={{ margin: "8px 0 0" }}>{lang === "zh" ? "选择一轮运行查看其 ICP 摘要。" : "Select a run to see its brief."}</p>
        )}
      </div>

      <div className="sl-card" style={{ padding: 16 }}>
        <div className="sl-micro" style={{ marginBottom: 6 }}>{lang === "zh" ? "筛选" : "Filters"}</div>

        <div className="sl-field" style={{ marginBottom: 12 }}>
          <label htmlFor="min-score">{lang === "zh" ? "总分 ≥ " : "Score ≥ "}<b className="sl-num">{filters.minScore}</b></label>
          <input id="min-score" className="sl-range" type="range" min={0} max={100} step={5} value={filters.minScore}
            onChange={(event) => onChange({ ...filters, minScore: Number(event.target.value) })} />
        </div>

        <div className="sl-filter-group" style={{ marginBottom: 12 }}>
          <div className="sl-micro" style={{ marginBottom: 2 }}>{lang === "zh" ? "采购阶段" : "Buying stage"}</div>
          {stages.map((stage) => {
            const meta = STAGE_LABEL[stage];
            const count = stageCounts[stage] ?? 0;
            return (
              <label key={stage} className="sl-opt">
                <input type="checkbox" checked={filters.stages.includes(stage)} onChange={() => toggleStage(stage)} />
                <span className="sl-opt-dot" style={{ background: meta.dot }} />
                {lang === "zh" ? meta.zh : meta.en}
                <span className="sl-opt-count">{facets ? count : ""}</span>
              </label>
            );
          })}
        </div>

        <div className="sl-filter-group" style={{ marginBottom: 12 }}>
          <div className="sl-micro" style={{ marginBottom: 4 }}>{lang === "zh" ? "信号类型" : "Signal types"}</div>
          {signalKeys.length === 0 && providedSignals.length === 0 && (
            <span className="sl-muted">{lang === "zh" ? "本轮暂无信号计数" : "No signal counts yet"}</span>
          )}
          <div className="sl-chipwrap">
            {signalKeys.map((signal) => (
              <SignalChip key={signal} type={signal} active={filters.signals.includes(signal)} onClick={() => toggleSignal(signal)} />
            ))}
            {providedSignals.map((signal) => (
              <span key={signal} className="sl-chip" title={lang === "zh" ? "本轮请求了该信号，但暂无计数" : "requested, no signals found"}>
                {signalLabel(signal, lang)}
              </span>
            ))}
          </div>
        </div>

        <div className="sl-supp-bar">
          <span>◉</span>
          <span>
            {lang === "zh" ? "拉黑规则生效中 · 已从结果排除" : "Suppression active · excluded from results"}
          </span>
        </div>
        <div style={{ marginTop: 6 }}>
          <Link href="/suppressions" className="sl-muted" style={{ fontSize: 11.5 }}>{lang === "zh" ? "管理拉黑名单 →" : "Manage suppressions →"}</Link>
        </div>
      </div>
    </div>
  );
}
