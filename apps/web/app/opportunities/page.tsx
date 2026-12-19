"use client";

import Link from "next/link";
import { Suspense, useEffect, useMemo, useState } from "react";
import { useSearchParams } from "next/navigation";
import { ScoreBar } from "../components/ScoreBar";
import { apiGet, downloadFile, type OpportunityItem } from "../lib/api";
import { useI18n } from "../lib/i18n";

type SortKey = "total_score" | "fit_score" | "trigger_score" | "confidence" | "buying_stage";

function OpportunitiesInner() {
  const { t } = useI18n();
  const params = useSearchParams();
  const [items, setItems] = useState<OpportunityItem[]>([]);
  const [cursor, setCursor] = useState<string | null>(null);
  const [q, setQ] = useState(params.get("q") ?? "");
  const [runId, setRunId] = useState(params.get("run_id") ?? "");
  const [sortKey, setSortKey] = useState<SortKey>("total_score");
  const [sortDesc, setSortDesc] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  async function load(cursorValue?: string | null) {
    setLoading(true);
    const query = new URLSearchParams();
    if (runId) query.set("run_id", runId);
    if (q) query.set("q", q);
    if (cursorValue) query.set("cursor", cursorValue);
    query.set("limit", "50");
    try {
      const data = await apiGet<{ items: OpportunityItem[]; next_cursor: string | null }>(`/opportunities?${query}`);
      setItems(data.items ?? []);
      setCursor(data.next_cursor ?? null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "加载失败");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    load(null);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [runId]);

  const sorted = useMemo(() => {
    const copy = [...items];
    copy.sort((a, b) => {
      const av = a[sortKey];
      const bv = b[sortKey];
      if (av === null) return 1;
      if (bv === null) return -1;
      if (typeof av === "string" && typeof bv === "string") return av.localeCompare(bv);
      return (av as number) - (bv as number);
    });
    return sortDesc ? copy.reverse() : copy;
  }, [items, sortKey, sortDesc]);

  function toggleSort(key: SortKey) {
    if (sortKey === key) setSortDesc(!sortDesc);
    else {
      setSortKey(key);
      setSortDesc(true);
    }
  }

  async function exportCsv() {
    try {
      await downloadFile(`/opportunities.csv?run_id=${runId}`, "opportunities.csv");
    } catch (err) {
      setError(err instanceof Error ? err.message : "导出失败");
    }
  }

  return (
    <div>
      <h1>{t.opportunities}</h1>
      <div className="row">
        <input placeholder="run_id" value={runId} onChange={(e) => setRunId(e.target.value)} />
        <input placeholder="搜索公司" value={q} onChange={(e) => setQ(e.target.value)} />
        <button onClick={() => load(null)}>筛选</button>
        <button onClick={exportCsv}>{t.exportCsv}</button>
        <button onClick={() => downloadFile(`/opportunities.xlsx?run_id=${runId}`, "opportunities.xlsx")}>{t.exportXlsx}</button>
      </div>
      {error && <div className="error-box">{error}</div>}
      {loading && <p className="muted">{t.loading}</p>}
      {!loading && sorted.length === 0 && <div className="card">{t.empty}</div>}
      {sorted.length > 0 && (
        <div className="card" style={{ padding: 0 }}>
          <table>
            <thead>
              <tr>
                <th onClick={() => toggleSort("total_score")}>总分</th>
                <th onClick={() => toggleSort("fit_score")}>Fit</th>
                <th onClick={() => toggleSort("trigger_score")}>Trigger</th>
                <th onClick={() => toggleSort("confidence")}>置信度</th>
                <th>{t.company}</th>
                <th>{t.domain}</th>
                <th onClick={() => toggleSort("buying_stage")}>{t.stage2}</th>
                <th>{t.contact}</th>
              </tr>
            </thead>
            <tbody>
              {sorted.map((item) => (
                <tr key={item.id} className="clickable" onClick={() => window.location.assign(`/opportunities/detail?id=${item.id}`)}>
                  <td><ScoreBar value={item.total_score} /></td>
                  <td>{item.fit_score === null ? "—" : Math.round(item.fit_score)}</td>
                  <td>{item.trigger_score === null ? "—" : Math.round(item.trigger_score)}</td>
                  <td>{item.confidence === null ? "—" : Math.round(item.confidence)}</td>
                  <td>{item.company_name}</td>
                  <td>{item.domain ?? "—"}</td>
                  <td>{item.buying_stage}</td>
                  <td>
                    {item.main_contact ? (
                      <span>
                        {item.main_contact.name ?? "—"} / {item.main_contact.email ?? "—"} / {item.main_contact.phone ?? "—"}
                      </span>
                    ) : "未找到"}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {cursor && <button onClick={() => load(cursor)}>下一页</button>}
    </div>
  );
}

export default function OpportunitiesPage() {
  return (
    <Suspense fallback={<p>加载中…</p>}>
      <OpportunitiesInner />
    </Suspense>
  );
}