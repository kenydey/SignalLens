"use client";

import { scoreClass, scoreText } from "../lib/format";

export function ScorePill({ value, size = "md" }: { value: number | null | undefined; size?: "md" | "sm" }) {
  return (
    <span className={scoreClass(value, size)} title={value === null || value === undefined ? "未评分" : String(Math.round(value))}>
      {scoreText(value)}
    </span>
  );
}
