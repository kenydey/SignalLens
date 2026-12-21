import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { I18nProvider } from "../../app/lib/i18n";
import { LangSwitch } from "../../app/components/LangSwitch";
import { ScoreBar } from "../../app/components/ScoreBar";
import { StatusBadge } from "../../app/components/StatusBadge";

describe("StatusBadge", () => {
  it("渲染中文状态", () => {
    render(
      <I18nProvider>
        <StatusBadge status="running" />
      </I18nProvider>
    );
    expect(screen.getByText("运行中")).toBeInTheDocument();
  });

  it("失败状态可见", () => {
    render(
      <I18nProvider>
        <StatusBadge status="failed" />
      </I18nProvider>
    );
    expect(screen.getByText("失败")).toBeInTheDocument();
  });
});

describe("ScoreBar", () => {
  it("显示四舍五入分值", () => {
    render(<ScoreBar value={73.4} />);
    expect(screen.getByText("73")).toBeInTheDocument();
  });

  it("空值显示占位", () => {
    render(<ScoreBar value={null} />);
    expect(screen.getByText("—")).toBeInTheDocument();
  });
});

describe("I18n", () => {
  it("默认中文，可切换英文", () => {
    render(
      <I18nProvider>
        <LangSwitch />
      </I18nProvider>
    );
    expect(screen.getByText("EN")).toBeInTheDocument();
    fireEvent.click(screen.getByText("EN"));
    expect(screen.getByText("中文")).toBeInTheDocument();
  });
});
