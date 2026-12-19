"use client";

import { useI18n } from "../lib/i18n";

export function LangSwitch() {
  const { lang, setLang } = useI18n();
  return (
    <button
      type="button"
      className="lang-switch"
      onClick={() => setLang(lang === "zh" ? "en" : "zh")}
    >
      {lang === "zh" ? "EN" : "中文"}
    </button>
  );
}
