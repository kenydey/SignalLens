"use client";

import { normalizeStage, STAGE_LABEL } from "../lib/format";
import { useI18n } from "../lib/i18n";

export function StageBadge({ stage }: { stage: string | null | undefined }) {
  const { lang } = useI18n();
  const normalized = normalizeStage(stage);
  return <span className={"sl-badge " + STAGE_LABEL[normalized].cls}>{STAGE_LABEL[normalized][lang]}</span>;
}
