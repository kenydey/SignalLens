import type { Metadata } from "next";
import "./styles/tokens.css";
import "./globals.css";
import { I18nProvider } from "./lib/i18n";
import { AppShell } from "./components/AppShell";

export const metadata: Metadata = {
  title: "见微 / SignalLens",
  description: "Signal-first 的 B2B 商机发现引擎 · 每条结论都能点回原文",
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="zh-CN">
      <body>
        <I18nProvider>
          <AppShell>{children}</AppShell>
        </I18nProvider>
      </body>
    </html>
  );
}
