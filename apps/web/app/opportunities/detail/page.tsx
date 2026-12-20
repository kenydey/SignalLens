"use client";

import Link from "next/link";
import { Suspense, useEffect, useState } from "react";
import { useSearchParams } from "next/navigation";
import { apiGet, apiSend, downloadFile, type OpportunityDetail } from "../../lib/api";
import { SIGNAL_TYPES_ZH, useI18n } from "../../lib/i18n";

function OpportunityDetailInner() {
  const { t } = useI18n();
  const params = useSearchParams();
  const id = params.get("id");
  const [detail, setDetail] = useState<OpportunityDetail | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [label, setLabel] = useState("relevant");
  const [comment, setComment] = useState("");
  const [message, setMessage] = useState<string | null>(null);

  async function load() {
    if (!id) return;
    try {
      setDetail(await apiGet<OpportunityDetail>(`/opportunities/detail?id=${id}`));
    } catch (err) {
      setError(err instanceof Error ? err.message : "加载失败");
    }
  }

  useEffect(() => {
    load();
  }, [id]);

  async function sendFeedback() {
    if (!id) return;
    try {
      await apiSend("POST", "/feedback", { opportunity_id: Number(id), label, comment });
      setMessage("反馈已记录");
    } catch (err) {
      setError(err instanceof Error ? err.message : "反馈失败");
    }
  }

  async function suppress(type: string, value: string) {
    try {
      await apiSend("POST", "/suppressions", { type, value, reason: "ui" });
      setMessage(`已拉黑 ${value}`);
      load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "拉黑失败");
    }
  }

  if (!id) return <p className="muted">缺少 id</p>;
  if (!detail) return <p className="muted">{t.loading}</p>;
  return (
    <div>
      <h1>{detail.company.name}</h1>
      <p className="muted">{detail.company.domain ?? "—"} · run #{detail.run_id} · {detail.generated_by}</p>
      {detail.company.domain && (
        <div className="row" style={{ marginBottom: 8 }}>
          <a href={`/tools/health?url=${encodeURIComponent(`https://${detail.company.domain}/`)}`} target="_blank" rel="noreferrer">官网健康检查</a>
          <a href={`/tools/sitemap?url=${encodeURIComponent(`https://${detail.company.domain}/sitemap.xml`)}`} target="_blank" rel="noreferrer">sitemap 分析</a>
        </div>
      )}
      {error && <div className="error-box">{error}</div>}
      {message && <div className="warn-box">{message}</div>}
      <div className="card">
        <div className="kv"><span>总分</span><span>{detail.scores.total}</span></div>
        <div className="kv"><span>Fit</span><span>{detail.scores.fit}</span></div>
        <div className="kv"><span>Trigger</span><span>{detail.scores.trigger}</span></div>
        <div className="kv"><span>置信度</span><span>{detail.scores.confidence}</span></div>
        <div className="kv"><span>阶段</span><span>{detail.buying_stage}</span></div>
        {detail.scores.partial_score && <div className="kv"><span>partial_score</span><span>是</span></div>}
      </div>
      {detail.dimension_scores && Object.keys(detail.dimension_scores).length > 0 && (
        <div className="card">
          <h3>六维评分拆解</h3>
          {Object.entries(detail.dimension_scores).map(([key, dim]) => (
            <div key={key} className="kv">
              <span>{key}{dim.available ? "" : "（缺失）"}</span>
              <span>{dim.score}/{dim.max} · {dim.reasons.join("；")}</span>
            </div>
          ))}
        </div>
      )}
      <div className="card">
        <h3>解释与下一步</h3>
        <p>{detail.rationale}</p>
        <p className="muted">{detail.recommended_next_action}</p>
      </div>
      <div className="card">
        <h3>信号</h3>
        {detail.signals.map((signal) => (
          <span key={signal.id} className="pill">{SIGNAL_TYPES_ZH[signal.signal_type] ?? signal.signal_type}</span>
        ))}
      </div>
      <div className="card">
        <h3>证据</h3>
        {detail.evidences.map((evidence) => (
          <div key={evidence.id} style={{ borderBottom: "1px dashed var(--line)", padding: "8px 0" }}>
            <a href={evidence.source_url} target="_blank" rel="noreferrer">{evidence.source_url}</a>
            <span className="muted"> · {evidence.fetched_at} · {evidence.verification} · {evidence.provenance}</span>
            <pre style={{ whiteSpace: "pre-wrap", fontSize: 12 }}>{evidence.raw_excerpt}</pre>
          </div>
        ))}
      </div>
      <div className="card">
        <h3>联系人</h3>
        {detail.contacts.length === 0 && <p className="muted">未找到经核验的公开业务联系方式</p>}
        {detail.contacts.map((contact, index) => (
          <div key={index} style={{ borderBottom: "1px dashed var(--line)", padding: "8px 0" }}>
            <strong>{contact.name}</strong> <span className="muted">{contact.title ?? ""} · {contact.verification}{contact.is_stale ? " · stale" : ""}</span>
            <ul>
              {contact.points.map((point, pointIndex) => (
                <li key={pointIndex}>
                  {point.kind}: {point.value}（{point.scope}）
                  <button className="danger" style={{ marginLeft: 8 }} onClick={() => suppress(point.kind, point.value)}>{t.suppress}</button>
                </li>
              ))}
            </ul>
          </div>
        ))}
      </div>
      <div className="card">
        <h3>{t.feedback}</h3>
        <div className="row">
          <select value={label} onChange={(e) => setLabel(e.target.value)}>
            <option value="relevant">相关</option>
            <option value="not_relevant">不相关</option>
            <option value="contacted">已联系</option>
          </select>
          <input value={comment} onChange={(e) => setComment(e.target.value)} placeholder="备注" />
          <button onClick={sendFeedback}>提交</button>
        </div>
      </div>
      <div className="row">
        <button onClick={() => suppress("domain", detail.company.domain ?? "")}>{t.suppress} 域名</button>
        <button onClick={() => downloadFile(`/runs/${detail.run_id}/compliance-pack`, `run-${detail.run_id}-compliance-pack.zip`)}>{t.compliancePack}</button>
        <Link href={`/opportunities?run_id=${detail.run_id}`}>← 返回列表</Link>
      </div>
    </div>
  );
}

export default function OpportunityDetailPage() {
  return (
    <Suspense fallback={<p>加载中…</p>}>
      <OpportunityDetailInner />
    </Suspense>
  );
}
