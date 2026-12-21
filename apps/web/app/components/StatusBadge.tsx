"use client";

import { useI18n } from "../lib/i18n";

const MAP: Record<string, { zh: string; en: string; className: string }> = {
  queued: { zh: "排队中", en: "Queued", className: "badge-muted" },
  running: { zh: "运行中", en: "Running", className: "badge-info" },
  completed: { zh: "已完成", en: "Completed", className: "badge-ok" },
  failed: { zh: "失败", en: "Failed", className: "badge-err" },
  cancelled: { zh: "已取消", en: "Cancelled", className: "badge-fixture" },
};

export function StatusBadge({ status }: { status: string }) {
  const { lang } = useI18n();
  const item = MAP[status] ?? { zh: status, en: status, className: "badge-muted" };
  return <span className={"badge " + item.className}>{lang === "zh" ? item.zh : item.en}</span>;
}
