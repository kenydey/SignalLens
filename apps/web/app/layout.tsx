import type { Metadata } from "next";
import Link from "next/link";
import { I18nProvider } from "./lib/i18n";
import { LangSwitch } from "./components/LangSwitch";
import "./globals.css";

export const metadata: Metadata = {
  title: "见微 / SignalLens",
  description: "Signal-first 的 B2B 商机发现引擎",
};

const nav = [
  { href: "/", label: { zh: "新建搜索", en: "New Search" } },
  { href: "/opportunities", label: { zh: "商机列表", en: "Opportunities" } },
  { href: "/schedules", label: { zh: "周期任务", en: "Schedules" } },
  { href: "/suppressions", label: { zh: "拉黑名单", en: "Suppressions" } },
  { href: "/compliance", label: { zh: "合规说明", en: "Compliance" } },
];

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="zh-CN">
      <body>
        <I18nProvider>
          <header className="topbar">
            <Link href="/" className="brand">见微 · SignalLens</Link>
            <nav className="nav">
              {nav.map((item) => (
                <Link key={item.href} href={item.href}>{item.label.zh}</Link>
              ))}
            </nav>
            <LangSwitch />
          </header>
          <main className="page">{children}</main>
        </I18nProvider>
      </body>
    </html>
  );
}
