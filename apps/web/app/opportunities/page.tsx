"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useCallback, useEffect, useState } from "react";
import { EvidenceDrawer } from "../components/EvidenceDrawer";
import { FilterRail, defaultFilters, type WorkbenchFilters } from "../components/FilterRail";
import { QualityPanel } from "../components/QualityPanel";
import { ScorePill } from "../components/ScorePill";
import { SignalChip } from "../components/SignalChip";
import { StageBadge } from "../components/StageBadge";
import { EmptyState, SkeletonRows } from "../components/ui";
import { MailIcon, PhoneIcon, PlusIcon, DownloadIcon } from "../components/icons";
import { apiGet, downloadFile, type OpportunityDetail, type OpportunityFacets, type OpportunityItem, type OpportunityListResponse, type RunSummary } from "../lib/api";
import { relativeTime } from "../lib/format";
import { useI18n } from "../lib/i18n";

const PAGE_SIZE = 20;
type SortKey = "total_score" | "fit_score" | "trigger_score" | "confidence" | "company";

function OpportunitiesInner() {
  const { lang } = useI18n();
  const router = useRouter();
  const params = useSearchParams();
  const runIdParam = params.get("run_id") ?? "";
  const q = (params.get("q") ?? "").trim();
  const selectedId = params.get("id") ? Number(params.get("id")) : null;

  const [runs, setRuns] = useState<RunSummary[]>([]);
  const [activeRun, setActiveRun] = useState<RunSummary | null>(null);
  const [items, setItems] = useState<OpportunityItem[]>([]);
  const [total, setTotal] = useState(0);
  const [nextOffset, setNextOffset] = useState<number | null>(null);
  const [offset, setOffset] = useState(0);
  const [facets, setFacets] = useState<OpportunityFacets | null>(null);
  const [filters, setFilters] = useState<WorkbenchFilters>(defaultFilters());
  const [sortKey, setSortKey] = useState<SortKey>("total_score");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [detail, setDetail] = useState<OpportunityDetail | null>(null);
  const [detailLoading, setDetailLoading] = useState(false);
  const [detailError, setDetailError] = useState<string | null>(null);

  useEffect(() => {
    apiGet<{ runs: RunSummary[] }>("/runs/recent")
      .then((data) => setRuns(data.runs ?? []))
      .catch(() => setRuns([]));
  }, []);

  const activeId = runIdParam || (runs[0] ? String(runs[0].id) : "");

  // 运行信息 + facets：切换运行时刷新一次
  useEffect(() => {
    if (!activeId) return;
    let cancelled = false;
    apiGet<OpportunityFacets>("/opportunities/facets?run_id=" + encodeURIComponent(activeId))
      .then((data) => { if (!cancelled) setFacets(data); })
      .catch(() => { if (!cancelled) setFacets(null); });
    const known = runs.find((run) => String(run.id) === activeId);
    if (known) setActiveRun(known);
    else {
      apiGet<RunSummary>("/runs/" + activeId)
        .then((data) => { if (!cancelled) setActiveRun(data); })
        .catch(() => { if (!cancelled) setActiveRun(null); });
    }
    return () => { cancelled = true; };
  }, [activeId, runs]);

  // 筛选/排序/搜索变化 → 回到第一页
  useEffect(() => {
    setOffset(0);
  }, [filters, sortKey, q, activeId]);

  // 列表：全部筛选/排序/分页下沉到后端
  useEffect(() => {
    if (!activeId) {
      setItems([]);
      setTotal(0);
      setNextOffset(null);
      setLoading(false);
      return;
    }
    let cancelled = false;
    setLoading(true);
    setError(null);
    const query = new URLSearchParams();
    query.set("run_id", activeId);
    query.set("limit", String(PAGE_SIZE));
    query.set("offset", String(offset));
    query.set("sort", sortKey);
    query.set("order", "desc");
    if (q) query.set("q", q);
    if (filters.stages.length > 0) query.set("stage", filters.stages.join(","));
    if (filters.signals.length > 0) query.set("signals", filters.signals.join(","));
    if (filters.minScore > 0) query.set("min_score", String(filters.minScore));
    apiGet<OpportunityListResponse>("/opportunities?" + query.toString())
      .then((data) => {
        if (cancelled) return;
        setItems(data.items ?? []);
        setTotal(data.total ?? 0);
        setNextOffset(data.next_offset ?? null);
      })
      .catch((err) => {
        if (!cancelled) setError(err instanceof Error ? err.message : (lang === "zh" ? "加载失败" : "Failed to load"));
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => { cancelled = true; };
  }, [activeId, filters, sortKey, q, offset, lang]);

  const reload = useCallback(() => {
    if (!activeId) return;
    apiGet<OpportunityFacets>("/opportunities/facets?run_id=" + encodeURIComponent(activeId))
      .then(setFacets)
      .catch(() => undefined);
    const query = new URLSearchParams();
    query.set("run_id", activeId);
    query.set("limit", String(PAGE_SIZE));
    query.set("offset", String(offset));
    query.set("sort", sortKey);
    query.set("order", "desc");
    if (q) query.set("q", q);
    if (filters.stages.length > 0) query.set("stage", filters.stages.join(","));
    if (filters.signals.length > 0) query.set("signals", filters.signals.join(","));
    if (filters.minScore > 0) query.set("min_score", String(filters.minScore));
    apiGet<OpportunityListResponse>("/opportunities?" + query.toString())
      .then((data) => {
        setItems(data.items ?? []);
        setTotal(data.total ?? 0);
        setNextOffset(data.next_offset ?? null);
      })
      .catch(() => undefined);
  }, [activeId, filters, offset, q, sortKey]);

  // 运行中轮询：每 3 秒刷新运行状态、列表与 facets，直到进入终态
  useEffect(() => {
    if (!activeId || !activeRun) return;
    if (activeRun.status !== "queued" && activeRun.status !== "running") return;
    const timer = window.setInterval(async () => {
      try {
        const fresh = await apiGet<RunSummary>("/runs/" + activeId);
        setActiveRun(fresh);
        reload();
      } catch {
        /* 忽略一次轮询失败，下次再试 */
      }
    }, 3000);
    return () => window.clearInterval(timer);
  }, [activeId, activeRun, reload]);

  useEffect(() => {
    if (!selectedId) {
      setDetail(null);
      setDetailError(null);
      return;
    }
    let cancelled = false;
    setDetailLoading(true);
    setDetailError(null);
    apiGet<OpportunityDetail>("/opportunities/detail?id=" + selectedId)
      .then((data) => {
        if (!cancelled) setDetail(data);
      })
      .catch((err) => {
        if (!cancelled) {
          setDetail(null);
          setDetailError(err instanceof Error ? err.message : (lang === "zh" ? "加载详情失败" : "Failed to load detail"));
        }
      })
      .finally(() => {
        if (!cancelled) setDetailLoading(false);
      });
    return () => { cancelled = true; };
  }, [selectedId, lang]);

  function replaceParams(mutate: (next: URLSearchParams) => void) {
    const next = new URLSearchParams(params.toString());
    mutate(next);
    router.replace("/opportunities?" + next.toString(), { scroll: false as const });
  }

  function selectRow(id: number) {
    replaceParams((next) => next.set("id", String(id)));
  }

  function closeDrawer() {
    replaceParams((next) => next.delete("id"));
  }

  function switchRun(id: string) {
    setFilters(defaultFilters());
    setSortKey("total_score");
    router.replace(id ? "/opportunities?run_id=" + id : "/opportunities", { scroll: false as const });
  }

  function clearFilters() {
    setFilters(defaultFilters());
    if (q) replaceParams((next) => next.delete("q"));
  }

  async function exportFile(kind: "csv" | "xlsx") {
    if (!activeId) return;
    try {
      await downloadFile("/opportunities." + kind + "?run_id=" + activeId, "opportunities-" + activeId + "." + kind);
    } catch (err) {
      setError(err instanceof Error ? err.message : "导出失败");
    }
  }

  const hasActiveFilter = filters.stages.length > 0 || filters.signals.length > 0 || filters.minScore > 0 || Boolean(q);
  const showWorkbench = Boolean(activeId) || loading || runs.length === 0;

  return (
    <div>
      <div className="sl-runbar">
        <div style={{ minWidth: 0 }}>
          <h1 className="sl-runbar-title">
            {activeRun?.icp_name || (lang === "zh" ? "商机工作台" : "Opportunity workbench")}
            {activeRun && (
              <span className={"sl-badge " + (activeRun.mode === "fixture" ? "sl-badge-warn" : "sl-badge-brand")}>
                {activeRun.mode === "fixture" ? (lang === "zh" ? "演示数据" : "Fixture") : (lang === "zh" ? "真实搜索" : "Live")}
              </span>
            )}
            {activeRun && (
              <span className="sl-badge sl-badge-neutral">
                {activeRun.status === "completed" ? (lang === "zh" ? "已完成" : "Completed") : activeRun.status}
              </span>
            )}
          </h1>
          <div className="sl-runbar-meta">
            {activeRun && (
              <>
                <span>{lang === "zh" ? "运行 #" : "Run #"}{activeRun.id}</span>
                <span>·</span>
                <span title={activeRun.finished_at ?? activeRun.created_at ?? ""}>{relativeTime(activeRun.finished_at ?? activeRun.created_at, lang)}</span>
                <span>·</span>
              </>
            )}
            {activeRun && (activeRun.status === "queued" || activeRun.status === "running") && (
              <span style={{ color: "var(--sl-brand)", fontWeight: 600 }}>
                {activeRun.status === "queued" ? (lang === "zh" ? "排队中 · 自动刷新" : "queued · auto-refresh") : (lang === "zh" ? "运行中 · 自动刷新" : "running · auto-refresh")}
              </span>
            )}
            <span className="sl-counts">
              <span><b>{activeRun?.counts?.opportunities ?? facets?.total ?? 0}</b> {lang === "zh" ? "商机" : "opps"}</span>
              <span><b>{facets?.evidence_count ?? activeRun?.counts?.evidences ?? 0}</b> {lang === "zh" ? "证据" : "evidence"}</span>
              <span><b>{activeRun?.counts?.unresolved_leads ?? 0}</b> {lang === "zh" ? "未解决线索" : "unresolved"}</span>
            </span>
          </div>
        </div>
        <div className="sl-runbar-actions">
          <select
            className="sl-select"
            style={{ width: 150, height: 32 }}
            aria-label={lang === "zh" ? "切换运行" : "Switch run"}
            value={activeId}
            onChange={(event) => switchRun(event.target.value)}
          >
            {runs.length === 0 && !activeRun && <option value="">{lang === "zh" ? "暂无运行" : "No runs"}</option>}
            {activeRun && !runs.some((run) => String(run.id) === String(activeRun.id)) && (
              <option value={String(activeRun.id)}>#{activeRun.id} · {activeRun.icp_name || activeRun.mode}</option>
            )}
            {runs.map((run) => (
              <option key={run.id} value={String(run.id)}>#{run.id} · {run.icp_name || run.mode}</option>
            ))}
          </select>
          <button type="button" className="sl-btn sl-btn-sm" disabled={!activeId} onClick={() => exportFile("csv")}>
            <DownloadIcon size={14} /> CSV
          </button>
          <button type="button" className="sl-btn sl-btn-sm" disabled={!activeId} onClick={() => exportFile("xlsx")}>
            <DownloadIcon size={14} /> Excel
          </button>
          {activeId && (
            <button
              type="button"
              className="sl-btn sl-btn-sm"
              onClick={() => downloadFile("/runs/" + activeId + "/compliance-pack", "run-" + activeId + "-compliance-pack.zip").catch(() => undefined)}
            >
              {lang === "zh" ? "合规审计包" : "Compliance pack"}
            </button>
          )}
          <Link href="/" className="sl-btn sl-btn-sm sl-btn-primary"><PlusIcon size={14} /> {lang === "zh" ? "新建运行" : "New run"}</Link>
        </div>
      </div>

      {error && <div className="sl-err" style={{ marginBottom: 12 }}>{error}</div>}

      {!loading && runs.length === 0 && !runIdParam && (
        <div className="sl-card">
          <EmptyState
            title={lang === "zh" ? "还没有运行" : "No runs yet"}
            hint={lang === "zh" ? "从工作台新建一轮搜索，商机、证据与评分会出现在这里。" : "Create a run from the workbench."}
            action={<Link href="/" className="sl-btn sl-btn-primary" style={{ marginTop: 6 }}>{lang === "zh" ? "去新建运行" : "Create a run"}</Link>}
          />
        </div>
      )}

      {showWorkbench ? (
        <div className={"sl-wb" + (selectedId ? " has-selection" : "")}>
          <FilterRail run={activeRun} facets={facets} filters={filters} onChange={setFilters} lang={lang} />

          <div className="sl-listcol">
            <div className="sl-tablecard">
              <div className="sl-list-head">
                <span className="sl-list-title">
                  {lang === "zh" ? "商机" : "Opportunities"} <b>{total}</b>
                  {facets && facets.total !== total && <span className="sl-muted" style={{ fontWeight: 400 }}> / {facets.total}</span>}
                </span>
                {hasActiveFilter && (
                  <button type="button" className="sl-chip is-on" onClick={clearFilters} title={lang === "zh" ? "清除全部筛选" : "Clear filters"}>
                    {lang === "zh" ? "清除筛选" : "Clear filters"} ×
                  </button>
                )}
                <span className="sl-head-spacer" />
                <label className="sl-muted" htmlFor="opp-sort" style={{ fontSize: 11.5 }}>{lang === "zh" ? "排序" : "Sort"}</label>
                <select id="opp-sort" className="sl-select" style={{ width: 128, height: 30, fontSize: 12.5 }} value={sortKey} onChange={(event) => setSortKey(event.target.value as SortKey)}>
                  <option value="total_score">{lang === "zh" ? "总分" : "Total score"}</option>
                  <option value="fit_score">Fit</option>
                  <option value="trigger_score">Trigger</option>
                  <option value="confidence">{lang === "zh" ? "置信度" : "Confidence"}</option>
                  <option value="company">{lang === "zh" ? "公司名" : "Company"}</option>
                </select>
              </div>

              {loading && <SkeletonRows count={5} />}

              {!loading && items.length === 0 && (
                <EmptyState
                  title={total === 0 && !hasActiveFilter ? (lang === "zh" ? "本轮没有足够证据的商机" : "No opportunities with enough evidence") : (lang === "zh" ? "没有符合筛选的商机" : "No opportunities match the filters")}
                  hint={hasActiveFilter ? (lang === "zh" ? "试试降低分数阈值、改变阶段/信号，或清除筛选。" : "Try relaxing the filters.") : (lang === "zh" ? "无 Evidence 不产出商机。可以放宽关键词或时间窗后再跑一轮。" : "No evidence, no opportunity.")}
                  action={hasActiveFilter ? <button type="button" className="sl-btn sl-btn-sm" onClick={clearFilters}>{lang === "zh" ? "清除筛选" : "Clear filters"}</button> : undefined}
                />
              )}

              {!loading && items.map((item) => {
                const selected = selectedId === item.id;
                const contact = item.main_contact;
                const publicValue = contact?.email ?? contact?.phone ?? null;
                return (
                  <button
                    key={item.id}
                    type="button"
                    className={"sl-row" + (selected ? " is-selected" : "")}
                    aria-pressed={selected}
                    onClick={() => selectRow(item.id)}
                  >
                    <span className="sl-co">
                      <span className="sl-co-name">{item.company_name}</span>
                      <span className="sl-co-sub">
                        <span>{item.domain ?? "—"}</span>
                        {item.industry?.code && (
                          <span className="sl-code" title={item.industry.name}>{item.industry.code} · {item.industry.name}</span>
                        )}
                        {typeof item.evidence_count === "number" && (
                          <span>{item.evidence_count} {lang === "zh" ? "证据" : "ev"}</span>
                        )}
                      </span>
                    </span>
                    <span className="sl-rows-score">
                      <ScorePill value={item.total_score} />
                      <small>
                        F {item.fit_score === null ? "—" : Math.round(item.fit_score)} · T {item.trigger_score === null ? "—" : Math.round(item.trigger_score)}
                      </small>
                    </span>
                    <span className="sl-row-stage">
                      <StageBadge stage={item.buying_stage} />
                      <span className="sl-chipwrap">
                        {(item.signal_types ?? []).slice(0, 3).map((type) => (
                          <SignalChip key={type} type={type} />
                        ))}
                        {(item.signal_types?.length ?? 0) > 3 && <span className="sl-chip">+{(item.signal_types?.length ?? 0) - 3}</span>}
                      </span>
                    </span>
                    <span className="sl-row-contact">
                      {contact && (contact.name || publicValue || contact.title) ? (
                        <>
                          <span className="name">{contact.name ?? "—"}{contact.title ? <span className="sl-muted" style={{ fontWeight: 400 }}>· {contact.title}</span> : null}</span>
                          {publicValue ? (
                            <span className="val">
                              {contact.email ? <MailIcon size={12} /> : <PhoneIcon size={12} />}
                              {publicValue}
                              {item.evidence_count ? " · " + item.evidence_count + (lang === "zh" ? " 来源" : " src") : ""}
                            </span>
                          ) : (
                            <span className="none">{lang === "zh" ? "未公开联系方式" : "No public contact value"}</span>
                          )}
                        </>
                      ) : (
                        <span className="none">{lang === "zh" ? "未找到公开联系人" : "No public contact found"}</span>
                      )}
                    </span>
                  </button>
                );
              })}

              {!loading && total > 0 && (
                <div className="sl-list-foot">
                  <span>
                    {lang === "zh" ? "显示 " : "Showing "}{offset + 1}–{Math.min(offset + items.length, total)} / {total}
                  </span>
                  <span style={{ display: "inline-flex", gap: 6, alignItems: "center" }}>
                    <button type="button" className="sl-btn sl-btn-sm" disabled={offset === 0} onClick={() => setOffset(Math.max(0, offset - PAGE_SIZE))}>
                      ← {lang === "zh" ? "上一页" : "Prev"}
                    </button>
                    <button type="button" className="sl-btn sl-btn-sm" disabled={nextOffset === null} onClick={() => nextOffset !== null && setOffset(nextOffset)}>
                      {lang === "zh" ? "下一页" : "Next"} →
                    </button>
                  </span>
                </div>
              )}
            </div>

            {!loading && <QualityPanel facets={facets} lang={lang} />}
          </div>

          {selectedId && <div className="sl-drawer-scrim" onClick={closeDrawer} />}
          <EvidenceDrawer detail={detail} loading={detailLoading} error={detailError} onClose={closeDrawer} onChanged={reload} />
        </div>
      ) : null}
    </div>
  );
}

export default function OpportunitiesPage() {
  return (
    <Suspense fallback={<p className="sl-muted">加载中…</p>}>
      <OpportunitiesInner />
    </Suspense>
  );
}
