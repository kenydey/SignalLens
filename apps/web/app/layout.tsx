import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "见微 / SignalLens",
  description: "Signal-first 的 B2B 商机发现引擎"
};

export default function RootLayout({
  children
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="zh-CN">
      <body>{children}</body>
    </html>
  );
}
