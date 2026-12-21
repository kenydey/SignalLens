"use client";

import { useState } from "react";
import type { OpportunityDetail } from "../lib/api";
import { prettyDate, shortHash, shortUrl } from "../lib/format";
import { useI18n } from "../lib/i18n";
import { CopyIcon, ExternalIcon } from "./icons";

type Evidence = OpportunityDetail["evidences"][number];

function Highlighted({ text, quotes }: { text: string; quotes: string[] }) {
  const quote = quotes.map((item) => item.trim()).find((item) => item.length > 2 && text.includes(item));
  if (!quote) return <>{text}</>;
  const index = text.indexOf(quote);
  return (
    <>
      {text.slice(0, index)}
      <mark>{quote}</mark>
      {text.slice(index + quote.length)}
    </>
  );
}

export function EvidenceCard({
  evidence,
  index,
  quotes = [],
  expandedByDefault = false,
}: {
  evidence: Evidence;
  index: number;
  quotes?: string[];
  expandedByDefault?: boolean;
}) {
  const { lang } = useI18n();
  const [open, setOpen] = useState(expandedByDefault);
  const [copied, setCopied] = useState(false);
  const text = evidence.raw_excerpt || "";
  const isLong = text.length > 220;
  const shown = open || !isLong ? text : text.slice(0, 220) + "…";

  async function copyHash() {
    try {
      await navigator.clipboard.writeText(evidence.content_hash || "");
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1200);
    } catch {
      setCopied(false);
    }
  }

  return (
    <div className="sl-evidence">
      <div className="sl-ev-title">
        <span className="sl-ev-idx">E{index}</span>
        <a href={evidence.source_url} target="_blank" rel="noreferrer" style={{ color: "inherit", display: "inline-flex", alignItems: "center", gap: 4 }}>
          {shortUrl(evidence.source_url)}
          <ExternalIcon size={12} />
        </a>
      </div>
      <div className="sl-ev-excerpt">
        <Highlighted text={shown} quotes={quotes} />
      </div>
      {isLong && (
        <button type="button" className="sl-btn sl-btn-ghost sl-btn-sm" style={{ marginBottom: 4 }} onClick={() => setOpen(!open)}>
          {open ? (lang === "zh" ? "收起原文" : "Collapse") : (lang === "zh" ? "展开原文" : "Show full excerpt")}
        </button>
      )}
      <div className="sl-ev-meta">
        <span>{prettyDate(evidence.fetched_at)}</span>
        {evidence.verification && <span className="sl-badge sl-badge-outline" style={{ height: 18 }}>{evidence.verification}</span>}
        {evidence.provenance && <span>{evidence.provenance}</span>}
        <button type="button" className="sl-hash" title={evidence.content_hash} onClick={copyHash} style={{ border: 0 }}>
          {copied ? (lang === "zh" ? "已复制" : "Copied") : shortHash(evidence.content_hash)}
        </button>
        <CopyIcon size={11} />
      </div>
    </div>
  );
}
