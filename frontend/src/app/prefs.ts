import { useCallback, useEffect, useState } from "react";
import en from "./locales/en.json";
import zh from "./locales/zh.json";

export type Lang = "en" | "zh";
export type Theme = "light" | "dark";
export type Contrast = "standard" | "medium" | "high";
export type Key = keyof typeof en;

const TEXT: Record<Lang, Record<string, string>> = { en, zh };
const STORE = "agoraiq.prefs";

interface Prefs {
  lang: Lang;
  theme: Theme;
  contrast: Contrast;
}

function initial(): Prefs {
  const dflt: Prefs = {
    lang: navigator.language.toLowerCase().startsWith("zh") ? "zh" : "en",
    theme: matchMedia("(prefers-color-scheme: dark)").matches
      ? "dark"
      : "light",
    contrast: "medium",
  };
  try {
    const saved = JSON.parse(localStorage.getItem(STORE) ?? "{}");
    return {
      lang: saved.lang === "zh" || saved.lang === "en" ? saved.lang : dflt.lang,
      theme:
        saved.theme === "dark" || saved.theme === "light"
          ? saved.theme
          : dflt.theme,
      contrast: ["standard", "medium", "high"].includes(saved.contrast)
        ? saved.contrast
        : dflt.contrast,
    };
  } catch {
    return dflt;
  }
}

/** Language, theme and contrast. Saved in the browser, applied to <html>. */
export function usePrefs() {
  const [prefs, setPrefs] = useState<Prefs>(initial);

  useEffect(() => {
    const root = document.documentElement;
    root.dataset.theme = prefs.theme;
    root.dataset.contrast = prefs.contrast;
    root.lang = prefs.lang === "zh" ? "zh-CN" : "en";
    try {
      localStorage.setItem(STORE, JSON.stringify(prefs));
    } catch {
      // Storage can be blocked; the choice then lasts for this visit only.
    }
  }, [prefs]);

  const t = useCallback(
    (key: Key, vars?: Record<string, string | number>) => {
      let s = TEXT[prefs.lang][key] ?? key;
      for (const [k, v] of Object.entries(vars ?? {}))
        s = s.replace(`{${k}}`, String(v));
      return s;
    },
    [prefs.lang],
  );

  return {
    ...prefs,
    t,
    setLang: (lang: Lang) => setPrefs((p) => ({ ...p, lang })),
    setTheme: (theme: Theme) => setPrefs((p) => ({ ...p, theme })),
    setContrast: (contrast: Contrast) => setPrefs((p) => ({ ...p, contrast })),
  };
}
