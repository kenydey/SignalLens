import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { I18nProvider } from "../../app/lib/i18n";
import { ScorePill } from "../../app/components/ScorePill";
import { StageBadge } from "../../app/components/StageBadge";
import { normalizeStage, scoreTier, signalLabel } from "../../app/lib/format";

describe("design tokens helpers", () => {
  it("scores map to four tiers", () => {
    expect(scoreTier(94)).toBe("strong");
    expect(scoreTier(72)).toBe("good");
    expect(scoreTier(60)).toBe("mid");
    expect(scoreTier(null)).toBe("low");
  });

  it("unknown stage falls back safely", () => {
    expect(normalizeStage("decision")).toBe("decision");
    expect(normalizeStage("weird")).toBe("unknown");
    expect(normalizeStage(null)).toBe("unknown");
  });

  it("signal labels are bilingual", () => {
    expect(signalLabel("expansion", "zh")).toBe("扩张/扩产");
    expect(signalLabel("expansion", "en")).toBe("Expansion");
  });
});

describe("redesigned badges", () => {
  it("ScorePill shows rounded score with tier class", () => {
    render(<ScorePill value={93.6} />);
    const el = screen.getByText("94");
    expect(el.className).toContain("sl-score-strong");
  });

  it("ScorePill shows placeholder for null", () => {
    render(<ScorePill value={null} />);
    expect(screen.getByText("—").className).toContain("sl-score-low");
  });

  it("StageBadge renders localized stage", () => {
    render(
      <I18nProvider>
        <StageBadge stage="decision" />
      </I18nProvider>
    );
    expect(screen.getByText("决策")).toBeInTheDocument();
  });
});
