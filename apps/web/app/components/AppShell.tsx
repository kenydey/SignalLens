"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useRef, useState, type ReactNode } from "react";
import { useI18n } from "../lib/i18n";
import {
  ActivityIcon, CalendarIcon, FileIcon, GearIcon, HomeIcon, LensIcon, MenuIcon, SearchIcon, ShieldIcon, TargetIcon, WrenchIcon,
} from "./icons";

type NavItem = { href: string; zh: string; en: string; icon: (props: { size?: number }) => ReactNode };

const NAV: NavItem[] = [
  { href: "/", zh: "工作台", en: "Workbench", icon: HomeIcon },
  { href: "/opportunities", zh: "商机", en: "Opportunities", icon: TargetIcon },
  { href: "/runs", zh: "运行记录", en: "Runs", icon: ActivityIcon },
  { href: "/schedules", zh: "周期任务", en: "Schedules", icon: CalendarIcon },
  { href: "/tools/health", zh: "工具", en: "Tools", icon: WrenchIcon },
  { href: "/suppressions", zh: "拉黑名单", en: "Suppressions", icon: ShieldIcon },
  { href: "/compliance", zh: "合规说明", en: "Compliance", icon: FileIcon },
  { href: "/settings", zh: "设置", en: "Settings", icon: GearIcon },
];

const CRUMBS: Record<string, { zh: string; en: string }> = {
  opportunities: { zh: "商机", en: "Opportunities" },
  detail: { zh: "详情", en: "Detail" },
  runs: { zh: "运行记录", en: "Runs" },
  schedules: { zh: "周期任务", en: "Schedules" },
  suppressions: { zh: "拉黑名单", en: "Suppressions" },
  compliance: { zh: "合规说明", en: "Compliance" },
  tools: { zh: "工具", en: "Tools" },
  health: { zh: "官网健康检查", en: "Website health" },
  sitemap: { zh: "sitemap 分析", en: "Sitemap analysis" },
  settings: { zh: "设置", en: "Settings" },
};

function normalize(pathname: string | null): string {
  if (!pathname) return "/";
  const trimmed = pathname.replace(/\/+$/, "");
  return trimmed === "" ? "/" : trimmed;
}

export function AppShell({ children }: { children: ReactNode }) {
  const { lang } = useI18n();
  const pathname = normalize(usePathname());
  const router = useRouter();
  const [navOpen, setNavOpen] = useState(false);
  const [query, setQuery] = useState("");
  const [health, setHealth] = useState<"checking" | "online" | "degraded" | "offline">("checking");
  const [healthDetail, setHealthDetail] = useState("");
  const inputRef = useRef<HTMLInputElement | null>(null);

  useEffect(() => {
    function onKey(event: KeyboardEvent) {
      if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "k") {
        event.preventDefault();
        inputRef.current?.focus();
        inputRef.current?.select();
      }
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  useEffect(() => {
    setNavOpen(false);
  }, [pathname]);

  // 后端探针：/healthz 与 /readyz 每 30 秒轮询一次，状态显示在侧栏底部
  useEffect(() => {
    let cancelled = false;
    async function ping() {
      try {
        const [hRes, rRes] = await Promise.all([fetch("/healthz"), fetch("/readyz")]);
        if (!hRes.ok || !rRes.ok) throw new Error("probe failed");
        const h = await hRes.json();
        const r = await rRes.json();
        if (cancelled) return;
        setHealth(h.status === "ok" && r.status === "ok" ? "online" : "degraded");
        setHealthDetail(JSON.stringify(r));
      } catch {
        if (!cancelled) {
          setHealth("offline");
          setHealthDetail("");
        }
      }
    }
    void ping();
    const timer = window.setInterval(ping, 30000);
    return () => {
      cancelled = true;
      window.clearInterval(timer);
    };
  }, []);

  const healthLabel =
    health === "checking" ? (lang === "zh" ? "检查后端状态…" : "Checking backend…")
    : health === "online" ? (lang === "zh" ? "后端在线 · worker 就绪" : "Backend online · worker ready")
    : health === "degraded" ? (lang === "zh" ? "后端降级运行" : "Backend degraded")
    : (lang === "zh" ? "后端离线" : "Backend offline");
  const healthDot = health === "online" ? "sl-dot" : health === "checking" ? "sl-dot sl-dot-warn" : health === "degraded" ? "sl-dot sl-dot-warn" : "sl-dot sl-dot-err";

  const isActive = (href: string) => {
    if (href === "/") return pathname === "/";
    if (href === "/tools/health") return pathname.startsWith("/tools");
    if (href === "/opportunities") return pathname.startsWith("/opportunities");
    if (href === "/runs") return pathname.startsWith("/runs");
    return pathname === href || pathname.startsWith(href + "/");
  };

  const segments = pathname === "/" ? [] : pathname.split("/").filter(Boolean);
  const crumbs = [{ label: lang === "zh" ? "工作台" : "Workbench", href: "/" }];
  segments.forEach((segment, index) => {
    const meta = CRUMBS[segment];
    const label = meta ? meta[lang] : segment;
    crumbs.push({ label, href: "/" + segments.slice(0, index + 1).join("/") });
  });

  function submitSearch() {
    const q = query.trim();
    if (!q) return;
    router.push("/opportunities?q=" + encodeURIComponent(q));
  }

  return (
    <div className={"sl-shell" + (navOpen ? " nav-open" : "")}>
      <aside className="sl-sidebar" aria-label={lang === "zh" ? "主导航" : "Main navigation"}>
        <Link href="/" className="sl-brand" style={{ textDecoration: "none", color: "inherit" }}>
          <span className="sl-brand-mark"><LensIcon size={20} /></span>
          <span>
            <span className="sl-brand-name">{lang === "zh" ? "见微" : "SignalLens"}</span>
            <br />
            <span className="sl-brand-sub">{lang === "zh" ? "SignalLens · 见微知著" : "See the signal"}</span>
          </span>
        </Link>
        <div className="sl-nav-label">{lang === "zh" ? "工作区" : "Workspace"}</div>
        <nav className="sl-nav">
          {NAV.map((item) => (
            <Link key={item.href} href={item.href} className={"sl-nav-link" + (isActive(item.href) ? " is-active" : "")}>
              {item.icon({ size: 18 })}
              <span>{lang === "zh" ? item.zh : item.en}</span>
            </Link>
          ))}
        </nav>
        <div className="sl-side-foot">
          <div className="sl-local-chip" title={healthDetail || undefined}>
            <span className={healthDot} />
            <span>{healthLabel}</span>
          </div>
          <div className="sl-local-chip">
            <span className="sl-dot sl-dot-plain" />
            <span>{lang === "zh" ? "本地 SQLite · 数据不出机" : "Local SQLite · stays on device"}</span>
          </div>
          <LangSwitchRow />
        </div>
      </aside>
      {navOpen && <div className="sl-nav-scrim" onClick={() => setNavOpen(false)} />}
      <div className="sl-main">
        <header className="sl-topbar">
          <button type="button" className="sl-icon-btn sl-menu-btn" aria-label={lang === "zh" ? "打开导航" : "Open navigation"} onClick={() => setNavOpen(true)}>
            <MenuIcon size={20} />
          </button>
          <nav className="sl-crumbs" aria-label="breadcrumb">
            {crumbs.map((crumb, index) => (
              <span key={crumb.href + index} style={{ display: "inline-flex", alignItems: "center", gap: 6 }}>
                {index > 0 && <span style={{ color: "var(--sl-ink-4)" }}>/</span>}
                {index === crumbs.length - 1 ? <strong>{crumb.label}</strong> : <Link href={crumb.href}>{crumb.label}</Link>}
              </span>
            ))}
          </nav>
          <div className="sl-search" role="search">
            <SearchIcon size={15} />
            <input
              ref={inputRef}
              aria-label={lang === "zh" ? "搜索公司" : "Search companies"}
              placeholder={lang === "zh" ? "搜索公司…（⌘K）" : "Search companies… (⌘K)"}
              value={query}
              onChange={(event) => setQuery(event.target.value)}
              onKeyDown={(event) => {
                if (event.key === "Enter") submitSearch();
              }}
            />
            <kbd>⌘K</kbd>
          </div>
        </header>
        <div className="sl-content">{children}</div>
      </div>
    </div>
  );
}

function LangSwitchRow() {
  const { lang, setLang } = useI18n();
  return (
    <button type="button" className="lang-switch" onClick={() => setLang(lang === "zh" ? "en" : "zh")} style={{ width: "100%", height: 30 }}>
      {lang === "zh" ? "切换 English" : "切换 中文"}
    </button>
  );
}
