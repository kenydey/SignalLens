"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import type { OpportunityDetail } from "../lib/api";
import { apiSend } from "../lib/api";
import { prettyDate, shortUrl, signalLabel, relativeTime } from "../lib/format";
import { useI18n } from "../lib/i18n";
import { DimensionBars } from "./DimensionBars";
import { EvidenceCard } from "./EvidenceCard";
import { CloseIcon, ExternalIcon, MailIcon, PhoneIcon, SparkIcon } from "./icons";
import { ScorePill } from "./ScorePill";
import { StageBadge } from "./StageBadge";

type Detail = OpportunityDetail;

function evidenceQuotes(detail: Detail): Record<number, string[]> {
  const map: Record<number, string[]> = {};
  for (const signal of detail.signals) {
    for (const ref of signal.evidence_refs ?? []) {
      if (!ref.quote) continue;
      if (!map[ref.evidence_id]) map[ref.evidence_id] = [];
      map[ref.evidence_id].push(ref.quote);
    }
  }
  return map;
}

export function EvidenceDrawer({
  detail,
  loading,
  error,
  onClose,
  onChanged,
}: {
  detail: Detail | null;
  loading: boolean;
  error: string | null;
  onClose: () => void;
  onChanged: () => void;
}) {
  const { lang } = useI18n();
  const [feedbackSent, setFeedbackSent] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    const latest = detail?.feedback?.[0];
    setFeedbackSent(latest ? latest.label : null);
  }, [detail?.id, detail?.feedback]);


  async function sendFeedback(label: string) {
    if (!detail || busy) return;
    setBusy(true);
    try {
      await apiSend("POST", "/feedback", { opportunity_id: detail.id, label, comment: "" });
      setFeedbackSent(label);
      onChanged();
    } catch {
      setFeedbackSent("error");
    } finally {
      setBusy(false);
    }
  }

  async function suppressDomain() {
    if (!detail?.company.domain || busy) return;
    setBusy(true);
    try {
      await apiSend("POST", "/suppressions", { type: "domain", value: detail.company.domain, reason: "ui" });
      onChanged();
    } finally {
      setBusy(false);
    }
  }

  return (
    <aside className="sl-panel" aria-label={lang === "zh" ? "证据与理由" : "Evidence & rationale"}>
      <div className="sl-panel-head">
        {detail ? (
          <div style={{ minWidth: 0, flex: 1 }}>
            <div style={{ display: "flex", alignItems: "center", gap: 8, flexWrap: "wrap" }}>
              <h2 className="sl-h2" style={{ fontSize: 17 }}>{detail.company.name}</h2>
            </div>
            <div className="sl-muted" style={{ fontSize: 12 }}>{detail.company.domain ?? "—"}</div>
            <div style={{ display: "flex", alignItems: "center", gap: 8, marginTop: 8, flexWrap: "wrap" }}>
              <ScorePill value={detail.scores.total} size="sm" />
              <div>
                <div style={{ fontSize: 12.5, fontWeight: 600 }}>
                  {detail.scores.total === null ? "—" : Math.round(detail.scores.total)} / 100
                </div>
                <div style={{ fontSize: 11, color: "var(--sl-ink-3)" }}>
                  Fit {detail.scores.fit === null ? "—" : Math.round(detail.scores.fit)} · Trigger {detail.scores.trigger === null ? "—" : Math.round(detail.scores.trigger)}
                </div>
              </div>
              <StageBadge stage={detail.buying_stage} />
              {detail.scores.partial_score && <span className="sl-badge sl-badge-warn">{lang === "zh" ? "部分评分" : "Partial"}</span>}
            </div>
          </div>
        ) : (
          <div style={{ flex: 1 }}>
            <h2 className="sl-h2">{lang === "zh" ? "证据与理由" : "Evidence & rationale"}</h2>
            <div className="sl-muted">{lang === "zh" ? "从左侧选择一家公司查看" : "Pick a company to inspect"}</div>
          </div>
        )}
        <button type="button" className="sl-icon-btn" aria-label={lang === "zh" ? "关闭" : "Close"} onClick={onClose}>
          <CloseIcon size={18} />
        </button>
      </div>

      <div className="sl-panel-body">
        {loading && (
          <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
            <div className="sl-skeleton" style={{ height: 14, width: "80%" }} />
            <div className="sl-skeleton" style={{ height: 58 }} />
            <div className="sl-skeleton" style={{ height: 110 }} />
            <div className="sl-skeleton" style={{ height: 110 }} />
          </div>
        )}
        {!loading && error && <div className="sl-err">{error}</div>}
        {!loading && !detail && !error && (
          <div className="sl-empty">
            <SparkIcon size={22} />
            <strong>{lang === "zh" ? "选择一家公司" : "Select a company"}</strong>
            <span>{lang === "zh" ? "右侧将展示评分拆解、公开联系人与可回溯的证据。" : "Score breakdown, public contacts and traceable evidence will appear here."}</span>
          </div>
        )}
        {!loading && detail && !error && (
          <>
            {detail.rationale && (
              <section>
                <div className="sl-micro" style={{ marginBottom: 6 }}>{lang === "zh" ? "推荐切入角度" : "Recommended angle"}</div>
                <p className="sl-reco" style={{ margin: 0 }}>{detail.rationale}</p>
              </section>
            )}

            <section>
              <div className="sl-micro" style={{ marginBottom: 8 }}>{lang === "zh" ? "六维评分" : "Dimension scores"}</div>
              <DimensionBars dimensions={detail.dimension_scores ?? {}} />
            </section>

            <section>
              <div className="sl-micro" style={{ marginBottom: 8 }}>{lang === "zh" ? "公开联系人" : "Public contacts"}</div>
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
                    </div>
                  ))}
                </div>
              ))}
            </section>

            {detail.signals.length > 0 && (
              <section>
                <div className="sl-micro" style={{ marginBottom: 8 }}>{lang === "zh" ? "信号" : "Signals"}</div>
                <div className="sl-chipwrap">
                  {detail.signals.map((signal) => (
                    <span key={signal.id} className="sl-chip" title={prettyDate(signal.published_at)}>
                      {signalLabel(signal.signal_type, lang)}
                      {signal.published_at ? " · " + prettyDate(signal.published_at).slice(5) : ""}
                    </span>
                  ))}
                </div>
              </section>
            )}

            <section>
              <div className="sl-micro" style={{ marginBottom: 8 }}>{lang === "zh" ? "证据" : "Evidence"} · {detail.evidences.length}</div>
              {(() => {
                const quotes = evidenceQuotes(detail);
                return detail.evidences.map((evidence, index) => (
                  <EvidenceCard key={evidence.id} evidence={evidence} index={index + 1} quotes={quotes[evidence.id] ?? []} />
                ));
              })()}
              {detail.evidences.length === 0 && <p className="sl-muted">—</p>}
            </section>

            <section className="sl-compliance">
              <div><b>{lang === "zh" ? "合规摘要" : "Compliance summary"}</b> · {detail.evidences.length} {lang === "zh" ? "条证据" : "evidence items"} · {lang === "zh" ? "拉黑检查通过" : "suppression checked"}</div>
              {detail.recommended_next_action && <div style={{ marginTop: 4 }}>{lang === "zh" ? "下一步：" : "Next: "}{detail.recommended_next_action}</div>}
            </section>

            <section style={{ display: "flex", flexDirection: "column", gap: 8 }}>
              <div className="sl-micro">{lang === "zh" ? "反馈" : "Feedback"}</div>
              <div style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
                {([["relevant", lang === "zh" ? "相关" : "Relevant"], ["not_relevant", lang === "zh" ? "不相关" : "Not relevant"], ["contacted", lang === "zh" ? "已联系" : "Contacted"]] as Array<[string, string]>).map(([value, text]) => (
                  <button key={value} type="button" className={"sl-btn sl-btn-sm" + (feedbackSent === value ? " sl-btn-primary" : "")} aria-pressed={feedbackSent === value} onClick={() => sendFeedback(value)}>{text}</button>
                ))}
              </div>
              {feedbackSent && feedbackSent !== "error" && (
                <span className="sl-muted">{lang === "zh" ? "当前反馈" : "Current feedback"}：{feedbackSent}</span>
              )}
              <div style={{ display: "flex", gap: 6, flexWrap: "wrap", marginTop: 2 }}>
                <Link className="sl-btn sl-btn-sm" href={"/opportunities/detail?id=" + detail.id}>{lang === "zh" ? "打开完整详情" : "Open full detail"} →</Link>
                {detail.company.domain && (
                  <button type="button" className="sl-btn sl-btn-sm sl-btn-danger" disabled={busy} onClick={suppressDomain}>
                    {lang === "zh" ? "拉黑该域名" : "Suppress domain"}
                  </button>
                )}
              </div>
            </section>
          </>
        )}
      </div>
    </aside>
  );
}
