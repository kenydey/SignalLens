"use client";

import Link from "next/link";
import { Suspense, useEffect, useState } from "react";
import { useSearchParams } from "next/navigation";
import { DimensionBars } from "../../components/DimensionBars";
import { EvidenceCard } from "../../components/EvidenceCard";
import { ScorePill } from "../../components/ScorePill";
import { StageBadge } from "../../components/StageBadge";
import { ChevronLeftIcon, ExternalIcon, MailIcon, PhoneIcon } from "../../components/icons";
import { apiGet, apiSend, downloadFile, type CompanyTimeline, type OpportunityDetail } from "../../lib/api";
import { prettyDate, signalLabel, shortUrl } from "../../lib/format";
import { useI18n } from "../../lib/i18n";

type TimelineEntry =
  | { key: string; date: string | null; kind: "signal"; signal: CompanyTimeline["signals"][number] }
  | { key: string; date: string | null; kind: "evidence"; evidence: CompanyTimeline["evidences"][number] };

function OpportunityDetailInner() {
  const { lang } = useI18n();
  const params = useSearchParams();
  const id = params.get("id");
  const [detail, setDetail] = useState<OpportunityDetail | null>(null);
  const [timeline, setTimeline] = useState<CompanyTimeline | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [label, setLabel] = useState("relevant");
  const [comment, setComment] = useState("");
  const [message, setMessage] = useState<string | null>(null);

  async function load() {
    if (!id) return;
    try {
      const data = await apiGet<OpportunityDetail>("/opportunities/detail?id=" + id);
      setDetail(data);
      if (data.feedback && data.feedback.length > 0) setLabel(data.feedback[0].label);
      apiGet<CompanyTimeline>("/companies/" + data.company.id + "/timeline")
        .then(setTimeline)
        .catch(() => setTimeline(null));
    } catch (err) {
      setError(err instanceof Error ? err.message : (lang === "zh" ? "加载失败" : "Failed to load"));
    }
  }

  useEffect(() => {
    void load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [id]);

  async function sendFeedback() {
    if (!id) return;
    try {
      await apiSend("POST", "/feedback", { opportunity_id: Number(id), label, comment });
      setMessage(lang === "zh" ? "反馈已记录" : "Feedback recorded");
      setComment("");
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : (lang === "zh" ? "反馈失败" : "Feedback failed"));
    }
  }

  async function suppress(type: string, value: string) {
    try {
      await apiSend("POST", "/suppressions", { type, value, reason: "ui" });
      setMessage((lang === "zh" ? "已拉黑 " : "Suppressed ") + value);
      void load();
    } catch (err) {
      setError(err instanceof Error ? err.message : (lang === "zh" ? "拉黑失败" : "Suppress failed"));
    }
  }

  if (!id) return <p className="sl-muted">{lang === "zh" ? "缺少 id" : "Missing id"}</p>;
  if (!detail) {
    if (error) return <div className="sl-err">{error}</div>;
    return (
      <div style={{ display: "flex", flexDirection: "column", gap: 12 }}>
        <div className="sl-skeleton" style={{ height: 30, width: "36%" }} />
        <div className="sl-skeleton" style={{ height: 180 }} />
        <div className="sl-skeleton" style={{ height: 120 }} />
      </div>
    );
  }
  const quotes: Record<number, string[]> = {};
  for (const signal of detail.signals) {
    for (const ref of signal.evidence_refs ?? []) {
      if (!ref.quote) continue;
      (quotes[ref.evidence_id] ??= []).push(ref.quote);
    }
  }
  const score = detail.scores;
  const timelineEntries: TimelineEntry[] = timeline
    ? [
        ...timeline.signals.map((signal): TimelineEntry => ({
          key: "s" + signal.id, date: signal.published_at, kind: "signal", signal,
        })),
        ...timeline.evidences.map((evidence): TimelineEntry => ({
          key: "e" + evidence.id, date: evidence.fetched_at, kind: "evidence", evidence,
        })),
      ].sort((a, b) => (b.date ?? "").localeCompare(a.date ?? ""))
    : [];

  return (
    <div>
      <div className="sl-detail-page-head">
        <Link href={"/opportunities?run_id=" + detail.run_id} className="sl-backlink">
          <ChevronLeftIcon size={15} /> {lang === "zh" ? "返回商机" : "Back to opportunities"}
        </Link>
        <span className="sl-muted">· {lang === "zh" ? "运行 #" : "Run #"}{detail.run_id} · {detail.generated_by}</span>
      </div>

      <div className="sl-headline" style={{ marginBottom: 16 }}>
        <ScorePill value={score.total} />
        <div style={{ minWidth: 0, flex: 1 }}>
          <h1 className="sl-h1" style={{ marginBottom: 2 }}>{detail.company.name}</h1>
          <div style={{ display: "flex", alignItems: "center", gap: 8, flexWrap: "wrap" }} className="sl-muted">
            <span>{detail.company.domain ?? "—"}</span>
            <StageBadge stage={detail.buying_stage} />
            {score.partial_score && <span className="sl-badge sl-badge-warn">{lang === "zh" ? "部分评分" : "Partial score"}</span>}
            <span>{lang === "zh" ? "评分版本" : "Score version"} {score.score_version}</span>
          </div>
        </div>
      </div>

      {error && <div className="sl-err" style={{ marginBottom: 10 }}>{error}</div>}
      {message && <div className="sl-compliance" style={{ marginBottom: 10 }}>{message}</div>}

      <div className="sl-detail-grid">
        <div style={{ display: "flex", flexDirection: "column", gap: 14, minWidth: 0 }}>
          <section className="sl-card">
            <div className="sl-micro" style={{ marginBottom: 10 }}>{lang === "zh" ? "为什么是这个分" : "Why this score"}</div>
            <div className="sl-stats" style={{ marginBottom: 14 }}>
              <div className="sl-stat"><b>{score.fit === null ? "—" : Math.round(score.fit)}</b><span>Fit · {lang === "zh" ? "匹配度" : "fit"}</span></div>
              <div className="sl-stat"><b>{score.trigger === null ? "—" : Math.round(score.trigger)}</b><span>Trigger · {lang === "zh" ? "触发强度" : "trigger"}</span></div>
              <div className="sl-stat"><b>{score.confidence === null ? "—" : Math.round(score.confidence)}</b><span>{lang === "zh" ? "置信度" : "Confidence"}</span></div>
              <div className="sl-stat"><b>{score.total === null ? "—" : Math.round(score.total)}</b><span>{lang === "zh" ? "总分 / 100" : "Total / 100"}</span></div>
            </div>
            <DimensionBars dimensions={detail.dimension_scores ?? {}} />
          </section>

          {(detail.rationale || detail.recommended_next_action) && (
            <section className="sl-card">
              <div className="sl-micro" style={{ marginBottom: 8 }}>{lang === "zh" ? "推荐切入角度" : "Recommended angle"}</div>
              {detail.rationale && <p className="sl-reco" style={{ margin: "0 0 8px" }}>{detail.rationale}</p>}
              {detail.recommended_next_action && (
                <p style={{ margin: 0, fontSize: 13, color: "var(--sl-brand)", fontWeight: 550 }}>{lang === "zh" ? "下一步：" : "Next: "}{detail.recommended_next_action}</p>
              )}
            </section>
          )}

          {detail.signals.length > 0 && (
            <section className="sl-card">
              <div className="sl-micro" style={{ marginBottom: 10 }}>{lang === "zh" ? "信号" : "Signals"} · {detail.signals.length}</div>
              {detail.signals.map((signal) => (
                <div key={signal.id} className="sl-timeline-item">
                  <div className="sl-timeline-date">{prettyDate(signal.published_at)}</div>
                  <div style={{ minWidth: 0 }}>
                    <span className="sl-chip" style={{ marginRight: 6 }}>{signalLabel(signal.signal_type, lang)}</span>
                    {signal.evidence_refs && signal.evidence_refs.length > 0 ? (
                      <blockquote style={{ margin: "6px 0 0", fontSize: 12.5, color: "var(--sl-ink-2)", lineHeight: 1.6 }}>
                        “{(signal.evidence_refs[0].quote ?? "").trim()}”
                      </blockquote>
                    ) : (
                      <span className="sl-muted">{(signal.attributes?.title as string) ?? ""}</span>
                    )}
                  </div>
                </div>
              ))}
            </section>
          )}

          {timelineEntries.length > 0 && (
            <section className="sl-card">
              <div className="sl-micro" style={{ marginBottom: 10 }}>{lang === "zh" ? "公司时间线（跨运行）" : "Company timeline (all runs)"} · {timelineEntries.length}</div>
              {timelineEntries.slice(0, 40).map((entry) => (
                <div key={entry.key} className="sl-timeline-item">
                  <div className="sl-timeline-date">{prettyDate(entry.date)}</div>
                  <div style={{ minWidth: 0, display: "flex", gap: 8, alignItems: "center", flexWrap: "wrap" }}>
                    {entry.kind === "signal" ? (
                      <>
                        <span className="sl-chip">{signalLabel(entry.signal.signal_type, lang)}</span>
                        <span className="sl-muted" style={{ fontSize: 12.5 }}>{String(entry.signal.attributes?.title ?? "")}</span>
                      </>
                    ) : (
                      <>
                        <span className="sl-badge sl-badge-outline">{lang === "zh" ? "证据入库" : "Evidence"}</span>
                        <a href={entry.evidence.source_url} target="_blank" rel="noreferrer" style={{ fontSize: 12.5, wordBreak: "break-all" }}>{shortUrl(entry.evidence.source_url)}</a>
                        {entry.evidence.verification && <span className="sl-muted" style={{ fontSize: 11.5 }}>{entry.evidence.verification}</span>}
                      </>
                    )}
                  </div>
                </div>
              ))}
            </section>
          )}

          <section className="sl-card">
            <div className="sl-micro" style={{ marginBottom: 10 }}>{lang === "zh" ? "证据" : "Evidence"} · {detail.evidences.length}</div>
            {detail.evidences.length === 0 && <p className="sl-muted">—</p>}
            {detail.evidences.map((evidence, index) => (
              <EvidenceCard key={evidence.id} evidence={evidence} index={index + 1} quotes={quotes[evidence.id] ?? []} expandedByDefault />
            ))}
          </section>

          <section className="sl-card">
            <div className="sl-micro" style={{ marginBottom: 10 }}>{lang === "zh" ? "公开联系人" : "Public contacts"} · {detail.contacts.length}</div>
            {detail.contacts.length === 0 && (
              <p className="sl-muted" style={{ margin: 0 }}>{lang === "zh" ? "未找到经核验的公开业务联系方式。缺失为常态，不猜测。" : "No verified public business contact found."}</p>
            )}
            {detail.contacts.map((contact, index) => (
              <div key={index} className="sl-contact-card">
                <div style={{ display: "flex", alignItems: "center", gap: 8, flexWrap: "wrap" }}>
                  <strong style={{ fontSize: 13.5 }}>{contact.name}</strong>
                  {contact.title && <span className="sl-muted">{contact.title}</span>}
                  {contact.verification && <span className="sl-badge sl-badge-outline">{contact.verification}</span>}
                  {contact.is_stale && <span className="sl-badge sl-badge-warn">{lang === "zh" ? "可能已过期" : "May be stale"}</span>}
                </div>
                {contact.points.map((point, pointIndex) => (
                  <div key={pointIndex} className="sl-point">
                    {point.kind === "email" ? <MailIcon size={14} /> : <PhoneIcon size={14} />}
                    <span className="val">{point.value}</span>
                    {point.scope && <span className="sl-code">{point.scope}</span>}
                    {point.source_url && (
                      <a className="src" href={point.source_url} target="_blank" rel="noreferrer" style={{ display: "inline-flex", alignItems: "center", gap: 3 }}>
                        {shortUrl(point.source_url)} <ExternalIcon size={11} />
                      </a>
                    )}
                    {point.fetched_at && <span className="src">· {prettyDate(point.fetched_at)}</span>}
                    <button type="button" className="sl-btn sl-btn-sm sl-btn-danger" style={{ height: 22, padding: "0 7px", fontSize: 11 }} onClick={() => suppress(point.kind, point.value)}>
                      {lang === "zh" ? "拉黑" : "Suppress"}
                    </button>
                  </div>
                ))}
              </div>
            ))}
          </section>
        </div>

        <aside className="sl-detail-rail">
          <section className="sl-card">
            <div className="sl-micro" style={{ marginBottom: 8 }}>{lang === "zh" ? "阶段与动作" : "Stage & actions"}</div>
            <div className="sl-kvline"><span>{lang === "zh" ? "采购阶段" : "Buying stage"}</span><StageBadge stage={detail.buying_stage} /></div>
            <div className="sl-kvline"><span>{lang === "zh" ? "总分" : "Total"}</span><b>{score.total === null ? "—" : Math.round(score.total)} / 100</b></div>
            <div className="sl-kvline"><span>{lang === "zh" ? "部分评分" : "Partial score"}</span><b>{score.partial_score ? (lang === "zh" ? "是" : "yes") : (lang === "zh" ? "否" : "no")}</b></div>
            <hr className="sl-divider" />
            <div style={{ display: "flex", flexDirection: "column", gap: 7 }}>
              <button type="button" className="sl-btn" onClick={() => downloadFile("/runs/" + detail.run_id + "/compliance-pack", "run-" + detail.run_id + "-compliance-pack.zip")}>
                {lang === "zh" ? "下载合规审计包" : "Download compliance pack"}
              </button>
              <button type="button" className="sl-btn sl-btn-danger" onClick={() => detail.company.domain && suppress("domain", detail.company.domain)}>
                {lang === "zh" ? "拉黑该域名" : "Suppress domain"}
              </button>
              {detail.company.domain && (
                <>
                  <a className="sl-btn" href={"/tools/health?url=" + encodeURIComponent("https://" + detail.company.domain + "/")} target="_blank" rel="noreferrer">
                    {lang === "zh" ? "官网健康检查" : "Website health"} ↗
                  </a>
                  <a className="sl-btn" href={"/tools/sitemap?url=" + encodeURIComponent("https://" + detail.company.domain + "/sitemap.xml")} target="_blank" rel="noreferrer">
                    {lang === "zh" ? "sitemap 分析" : "Sitemap analysis"} ↗
                  </a>
                </>
              )}
            </div>
          </section>

          <section className="sl-card">
            <div className="sl-micro" style={{ marginBottom: 8 }}>{lang === "zh" ? "反馈" : "Feedback"}</div>
            <div className="sl-field" style={{ marginBottom: 8 }}>
              <select className="sl-select" value={label} onChange={(event) => setLabel(event.target.value)}>
                <option value="relevant">{lang === "zh" ? "相关" : "Relevant"}</option>
                <option value="not_relevant">{lang === "zh" ? "不相关" : "Not relevant"}</option>
                <option value="contacted">{lang === "zh" ? "已联系" : "Contacted"}</option>
              </select>
            </div>
            <div className="sl-field" style={{ marginBottom: 8 }}>
              <input className="sl-input" value={comment} onChange={(event) => setComment(event.target.value)} placeholder={lang === "zh" ? "备注（可选）" : "Comment (optional)"} />
            </div>
            <button type="button" className="sl-btn sl-btn-primary" style={{ width: "100%" }} onClick={sendFeedback}>{lang === "zh" ? "提交反馈" : "Send feedback"}</button>
            {detail.feedback && detail.feedback.length > 0 && (
              <div style={{ marginTop: 10 }}>
                <div className="sl-micro" style={{ marginBottom: 4 }}>{lang === "zh" ? "历史反馈" : "Feedback history"}</div>
                {detail.feedback.slice(0, 5).map((item) => (
                  <div key={item.id} className="sl-kvline">
                    <span>{({ relevant: lang === "zh" ? "相关" : "Relevant", not_relevant: lang === "zh" ? "不相关" : "Not relevant", contacted: lang === "zh" ? "已联系" : "Contacted" } as Record<string, string>)[item.label] ?? item.label}</span>
                    <b style={{ fontWeight: 450 }}>{prettyDate(item.created_at)}{item.comment ? " · " + item.comment : ""}</b>
                  </div>
                ))}
              </div>
            )}
          </section>
        </aside>
      </div>
    </div>
  );
}

export default function OpportunityDetailPage() {
  return (
    <Suspense fallback={<p className="sl-muted">加载中…</p>}>
      <OpportunityDetailInner />
    </Suspense>
  );
}
