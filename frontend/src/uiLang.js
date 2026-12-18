import { useEffect, useState } from "react";

/* Язык входа и аналитики. Язык анкеты пассажир выбирает сам, отдельно. */
const KEY = "opros-ui";
export const UI_LANGS = [["kk", "Қаз"], ["ru", "Рус"], ["en", "Eng"]];

export function useUiLang() {
  const [ui, setUi] = useState(() => {
    try {
      const saved = localStorage.getItem(KEY);
      return UI_LANGS.some(([id]) => id === saved) ? saved : "ru";
    } catch {
      return "ru";
    }
  });
  useEffect(() => {
    document.documentElement.lang = ui;
    try {
      localStorage.setItem(KEY, ui);
    } catch { /* приватный режим */ }
  }, [ui]);
  return [ui, setUi];
}
