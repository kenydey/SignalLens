"use client";

import { signalLabel } from "../lib/format";
import { useI18n } from "../lib/i18n";

export function SignalChip({ type, active = false, onClick }: { type: string; active?: boolean; onClick?: () => void }) {
  const { lang } = useI18n();
  const label = signalLabel(type, lang);
  if (onClick) {
    return (
      <button type="button" className={"sl-chip" + (active ? " is-on" : "")} aria-pressed={active} onClick={onClick}>
        {label}
      </button>
    );
  }
  return <span className="sl-chip">{label}</span>;
}
