"use client";

export function ScoreBar({ value }: { value: number | null }) {
  const percent = Math.max(0, Math.min(100, Math.round(value ?? 0)));
  return (
    <div className="score-bar" title={value === null ? "—" : String(Math.round(value))}>
      <div className="score-fill" style={{ width: `${percent}%` }} />
      <span className="score-text">{value === null ? "—" : Math.round(value)}</span>
    </div>
  );
}
