// 展示层格式化工具（纯函数，无 React 依赖）

export type ScoreTier = "strong" | "good" | "mid" | "low";

export function scoreTier(value: number | null | undefined): ScoreTier {
  if (value === null || value === undefined) return "low";
  if (value >= 85) return "strong";
  if (value >= 70) return "good";
  if (value >= 55) return "mid";
  return "low";
}

export function scoreClass(value: number | null | undefined, size: "md" | "sm" = "md"): string {
  return "sl-score " + (size === "sm" ? "sl-score-sm " : "") + "sl-score-" + scoreTier(value);
}

export function scoreText(value: number | null | undefined): string {
  if (value === null || value === undefined) return "—";
  return String(Math.round(Number(value)));
}

export type Stage = "trigger" | "research" | "decision" | "unknown";

export function normalizeStage(stage: string | null | undefined): Stage {
  if (stage === "trigger" || stage === "research" || stage === "decision") return stage;
  return "unknown";
}

export const STAGE_LABEL: Record<Stage, { zh: string; en: string; cls: string; dot: string }> = {
  trigger: { zh: "触发", en: "Trigger", cls: "sl-badge-warn", dot: "#D99A00" },
  research: { zh: "调研", en: "Research", cls: "sl-badge-info", dot: "#2563EB" },
  decision: { zh: "决策", en: "Decision", cls: "sl-badge-violet", dot: "#6D5BD0" },
  unknown: { zh: "未知", en: "Unknown", cls: "sl-badge-neutral", dot: "#93A0B3" },
};

export const SIGNAL_LABEL: Record<string, { zh: string; en: string }> = {
  expansion: { zh: "扩张/扩产", en: "Expansion" },
  hiring: { zh: "招聘", en: "Hiring" },
  funding: { zh: "融资", en: "Funding" },
  product_launch: { zh: "产品发布", en: "Product launch" },
  leadership: { zh: "高管变动", en: "Leadership" },
  customer: { zh: "客户签约", en: "Customer win" },
  partnership: { zh: "合作", en: "Partnership" },
  procurement: { zh: "招标", en: "Procurement" },
  contract_award: { zh: "中标", en: "Contract award" },
  technology: { zh: "技术栈", en: "Tech stack" },
  regulatory: { zh: "监管", en: "Regulatory" },
};

export function signalLabel(type: string, lang: "zh" | "en"): string {
  const item = SIGNAL_LABEL[type];
  if (item) return lang === "zh" ? item.zh : item.en;
  return type;
}

export const DIMENSION_LABEL: Record<string, { zh: string; en: string }> = {
  company_size: { zh: "公司规模", en: "Company size" },
  industry_fit: { zh: "行业匹配", en: "Industry fit" },
  digital_maturity: { zh: "数字化成熟度", en: "Digital maturity" },
  pain_signals: { zh: "痛点信号", en: "Pain signals" },
  revenue_signals: { zh: "营收/预算信号", en: "Revenue signals" },
  contact_quality: { zh: "联系质量", en: "Contact quality" },
};

export function dimensionLabel(key: string, lang: "zh" | "en"): string {
  const item = DIMENSION_LABEL[key];
  return item ? (lang === "zh" ? item.zh : item.en) : key;
}

export function shortHash(hash: string | null | undefined, len = 8): string {
  if (!hash) return "—";
  return hash.length > len ? hash.slice(0, len) : hash;
}

export function shortUrl(url: string): string {
  try {
    const parsed = new URL(url);
    const path = parsed.pathname && parsed.pathname !== "/" ? parsed.pathname : "";
    return parsed.hostname + path;
  } catch {
    return url;
  }
}

export function prettyDate(value: string | null | undefined): string {
  if (!value) return "—";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  const y = date.getFullYear();
  const m = String(date.getMonth() + 1).padStart(2, "0");
  const d = String(date.getDate()).padStart(2, "0");
  return y + "-" + m + "-" + d;
}

export function relativeTime(value: string | null | undefined, lang: "zh" | "en" = "zh"): string {
  if (!value) return "—";
  const then = new Date(value).getTime();
  if (Number.isNaN(then)) return value;
  const diff = Math.max(0, Date.now() - then);
  const mins = Math.floor(diff / 60000);
  if (mins < 1) return lang === "zh" ? "刚刚" : "just now";
  if (mins < 60) return lang === "zh" ? mins + " 分钟前" : mins + "m ago";
  const hours = Math.floor(mins / 60);
  if (hours < 24) return lang === "zh" ? hours + " 小时前" : hours + "h ago";
  const days = Math.floor(hours / 24);
  return lang === "zh" ? days + " 天前" : days + "d ago";
}

export function stageLabel(stage: string | null | undefined, lang: "zh" | "en"): string {
  return STAGE_LABEL[normalizeStage(stage)][lang];
}
