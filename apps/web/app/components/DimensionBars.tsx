"use client";

import { dimensionLabel } from "../lib/format";
import { useI18n } from "../lib/i18n";

export type Dimension = { score: number; max: number; reasons: string[]; available: boolean };

const ORDER = ["industry_fit", "pain_signals", "digital_maturity", "revenue_signals", "company_size", "contact_quality"];

export function DimensionBars({ dimensions, compact = false }: { dimensions: Record<string, Dimension>; compact?: boolean }) {
  const { lang } = useI18n();
  const keys = [
    ...ORDER.filter((k) => dimensions[k]),
    ...Object.keys(dimensions).filter((k) => !ORDER.includes(k)),
  ];
  if (keys.length === 0) {
    return <p className="sl-muted">{lang === "zh" ? "暂无六维拆解数据。" : "No dimension breakdown yet."}</p>;
  }
  return (
    <div>
      {keys.map((key) => {
        const dim = dimensions[key];
        const ratio = dim.max > 0 ? Math.max(0, Math.min(1, dim.score / dim.max)) : 0;
        return (
          <div key={key} className="sl-dim">
            <div className="sl-dim-top">
              <span>{dimensionLabel(key, lang)}</span>
              {dim.available ? (
                <b>{Math.round(dim.score)} / {Math.round(dim.max)}</b>
              ) : (
                <span className="unavail">{lang === "zh" ? "数据缺失" : "No data"}</span>
              )}
            </div>
            <div className="sl-dim-bar">
              <div className={"sl-dim-fill" + (dim.available ? "" : " is-missing")} style={{ width: (dim.available ? ratio * 100 : 100) + "%" }} />
            </div>
            {!compact && dim.reasons.length > 0 && (
              <div className="sl-dim-reasons">{dim.reasons.join(" · ")}</div>
            )}
          </div>
        );
      })}
    </div>
  );
}
