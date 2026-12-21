"use client";

import type { ReactNode } from "react";

export function SkeletonRows({ count = 4 }: { count?: number }) {
  return (
    <div>
      {Array.from({ length: count }).map((_, index) => (
        <div key={index} style={{ display: "flex", gap: 14, alignItems: "center", padding: "16px 16px", borderBottom: "1px solid #EEF2F7" }}>
          <div className="sl-skeleton" style={{ width: 44, height: 44, borderRadius: 13 }} />
          <div style={{ flex: 1, display: "flex", flexDirection: "column", gap: 6 }}>
            <div className="sl-skeleton" style={{ width: "42%", height: 12 }} />
            <div className="sl-skeleton" style={{ width: "28%", height: 10 }} />
          </div>
          <div className="sl-skeleton" style={{ width: 80, height: 22, borderRadius: 8 }} />
          <div className="sl-skeleton" style={{ width: 130, height: 24, borderRadius: 8 }} />
        </div>
      ))}
    </div>
  );
}

export function EmptyState({ title, hint, action }: { title: string; hint?: string; action?: ReactNode }) {
  return (
    <div className="sl-empty">
      <strong>{title}</strong>
      {hint && <span>{hint}</span>}
      {action}
    </div>
  );
}
