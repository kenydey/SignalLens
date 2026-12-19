"use client";

const MAP: Record<string, { label: string; className: string }> = {
  queued: { label: "排队中", className: "badge-muted" },
  running: { label: "运行中", className: "badge-info" },
  completed: { label: "已完成", className: "badge-ok" },
  failed: { label: "失败", className: "badge-err" },
};

export function StatusBadge({ status }: { status: string }) {
  const item = MAP[status] ?? { label: status, className: "badge-muted" };
  return <span className={`badge ${item.className}`}>{item.label}</span>;
}
