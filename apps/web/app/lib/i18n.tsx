"use client";

import { createContext, useContext, useEffect, useState, type ReactNode } from "react";

const dict = {
  zh: {
    appName: "见微 / SignalLens",
    newRun: "新建搜索",
    recentRuns: "最近运行",
    schedules: "周期任务",
    opportunities: "商机列表",
    suppressions: "拉黑名单",
    compliance: "合规说明",
    keywords: "关键词（每行一个或逗号分隔）",
    offer: "业务 Offer（可选）",
    signalTypes: "信号类型",
    timeWindow: "时间窗（天）",
    industry: "行业（GB/T 4754-2017）",
    seedCsv: "上传种子公司 CSV（公司名/域名）",
    mode: "运行模式",
    live: "真实搜索",
    fixture: "Mock 演示",
    submit: "开始运行",
    status: "状态",
    stage: "阶段",
    warnings: "来源警告",
    company: "公司",
    domain: "域名",
    score: "总分",
    stage2: "阶段",
    contact: "主联系人",
    noResults: "暂无商机",
    loading: "加载中…",
    feedback: "反馈",
    suppress: "拉黑",
    exportCsv: "导出 CSV",
    exportXlsx: "导出 Excel",
    compliancePack: "合规审计包",
    empty: "没有足够证据的商机",
  },
  en: {
    appName: "SignalLens",
    newRun: "New Search",
    recentRuns: "Recent Runs",
    schedules: "Schedules",
    opportunities: "Opportunities",
    suppressions: "Suppressions",
    compliance: "Compliance",
    keywords: "Keywords (one per line or comma-separated)",
    offer: "Offer (optional)",
    signalTypes: "Signal Types",
    timeWindow: "Time window (days)",
    industry: "Industry (GB/T 4754-2017)",
    seedCsv: "Upload seed company CSV (name/domain)",
    mode: "Mode",
    live: "Live",
    fixture: "Fixture demo",
    submit: "Run",
    status: "Status",
    stage: "Stage",
    warnings: "Provider warnings",
    company: "Company",
    domain: "Domain",
    score: "Score",
    stage2: "Stage",
    contact: "Main contact",
    noResults: "No opportunities",
    loading: "Loading…",
    feedback: "Feedback",
    suppress: "Suppress",
    exportCsv: "Export CSV",
    exportXlsx: "Export XLSX",
    compliancePack: "Compliance pack",
    empty: "No opportunity with enough evidence",
  },
} as const;

export type Lang = "zh" | "en";
type Dict = { [K in keyof (typeof dict)["zh"]]: string };

const I18nContext = createContext<{ lang: Lang; setLang: (l: Lang) => void; t: Dict } | null>(null);

export function I18nProvider({ children }: { children: ReactNode }) {
  const [lang, setLangState] = useState<Lang>("zh");
  useEffect(() => {
    const saved = window.localStorage.getItem("sl-lang");
    if (saved === "zh" || saved === "en") setLangState(saved);
  }, []);
  const setLang = (l: Lang) => {
    setLangState(l);
    window.localStorage.setItem("sl-lang", l);
  };
  return <I18nContext.Provider value={{ lang, setLang, t: dict[lang] }}>{children}</I18nContext.Provider>;
}

export function useI18n() {
  const ctx = useContext(I18nContext);
  if (!ctx) throw new Error("useI18n 必须在 I18nProvider 内使用");
  return ctx;
}

export const SIGNAL_TYPES_ZH: Record<string, string> = {
  expansion: "扩张/扩产",
  hiring: "招聘",
  funding: "融资",
  product_launch: "产品发布",
  leadership: "高管变动",
  customer: "客户签约",
  partnership: "合作",
  procurement: "招标",
  contract_award: "中标",
  technology: "技术栈",
  regulatory: "监管",
};