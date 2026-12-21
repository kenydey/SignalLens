"use client";

import type { OpportunityFacets } from "../lib/api";
import { dimensionLabel, STAGE_LABEL, type Stage } from "../lib/format";

const STAGE_COLORS: Record<Stage, string> = { trigger: "#D99A00", research: "#2563EB", decision: "#6D5BD0", unknown: "#C7D0DA" };

export function QualityPanel({ facets, lang }: { facets: OpportunityFacets | null; lang: "zh" | "en" }) {
  if (!facets || facets.total === 0) {
    return (
      <div className="sl-card">
        <div className="sl-micro">QUALITY · {lang === "zh" ? "证据质量" : "Evidence quality"}</div>
        <p className="sl-muted" style={{ margin: "8px 0 0" }}>
          {lang === "zh" ? "本轮暂无商机可统计。质量面板只展示真实可算的指标。" : "No opportunities to summarize yet."}
        </p>
      </div>
    );
  }
  const stages: Stage[] = ["trigger", "research", "decision", "unknown"];
  const total = facets.total;
  let cursor = 0;
  const segments: string[] = [];
  for (const stage of stages) {
    const count = facets.by_stage[stage] ?? 0;
    if (count <= 0) continue;
    const from = (cursor / total) * 100;
    cursor += count;
    const to = (cursor / total) * 100;
    segments.push(STAGE_COLORS[stage] + " " + from.toFixed(1) + "% " + to.toFixed(1) + "%");
  }
  const strong = (facets.by_stage.trigger ?? 0) + (facets.by_stage.decision ?? 0);
  const strongPct = Math.round((strong / total) * 100);
  const dims = Object.entries(facets.dimension_available);

  return (
    <div className="sl-card">
      <div className="sl-micro">QUALITY · {lang === "zh" ? "证据质量" : "Evidence quality"}</div>
      <div style={{ display: "flex", alignItems: "center", gap: 16, marginTop: 12 }}>
        <div className="sl-ring" style={{ background: "conic-gradient(" + segments.join(", ") + ")" }}>
          <div className="sl-ring-hole">{strongPct}%</div>
        </div>
        <div style={{ flex: 1, minWidth: 0 }}>
          <div style={{ fontSize: 12.5, fontWeight: 600 }}>{lang === "zh" ? "强信号（触发 / 决策）占比" : "Strong-signal (trigger/decision) share"}</div>
          {stages.map((stage) => (
            <div key={stage} className="sl-legend-row">
              <span className="sl-legend-dot" style={{ background: STAGE_COLORS[stage] }} />
              {lang === "zh" ? STAGE_LABEL[stage].zh : STAGE_LABEL[stage].en}
              <b>{facets.by_stage[stage] ?? 0}</b>
            </div>
          ))}
        </div>
      </div>
      <hr className="sl-divider" />
      <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 10 }}>
        <div className="sl-metric"><b>{facets.evidence_count}</b><span>{lang === "zh" ? "证据数（去重）" : "Distinct evidences"}</span></div>
        <div className="sl-metric"><b>{facets.confidence_median === null ? "—" : Math.round(facets.confidence_median)}</b><span>{lang === "zh" ? "置信度中位数" : "Median confidence"}</span></div>
        <div className="sl-metric"><b>{facets.partial_score_count}</b><span>{lang === "zh" ? "部分评分商机" : "Partial-score opps"}</span></div>
        <div className="sl-metric"><b>{total}</b><span>{lang === "zh" ? "商机总数" : "Total opportunities"}</span></div>
      </div>
      {dims.length > 0 && (
        <>
          <hr className="sl-divider" />
          <div className="sl-micro" style={{ marginBottom: 6 }}>{lang === "zh" ? "六维可用率" : "Dimension availability"}</div>
          {dims.map(([name, value]) => (
            <div key={name} className="sl-dim">
              <div className="sl-dim-top">
                <span>{dimensionLabel(name, lang)}</span>
                <b>{Math.round(value.ratio * 100)}%</b>
              </div>
              <div className="sl-dim-bar"><div className="sl-dim-fill" style={{ width: Math.round(value.ratio * 100) + "%" }} /></div>
            </div>
          ))}
        </>
      )}
      <div className="sl-qfoot">
        {lang === "zh" ? "更多字段不代表更高质量 —— 每条结论都能点回原文，才是可信。" : "More fields do not mean higher quality — every claim links back to its source."}
      </div>
    </div>
  );
}
