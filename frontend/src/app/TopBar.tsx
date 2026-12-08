import { useEffect, useRef } from "react";
import { Tabs, TabsList, TabsTrigger } from "@/components/motion/tabs";
import { Icon } from "./Icon";
import { Loading } from "./Loading";
import { percent } from "./jobs";
import type { ActiveJob } from "./api";
import type { Contrast, Key, Lang, Theme } from "./prefs";

export type Section = "studies" | "lab" | "settings";

export const SECTIONS: { id: Section; label: Key; icon: string }[] = [
  { id: "studies", label: "nav.studies", icon: "folder-open" },
  { id: "lab", label: "nav.lab", icon: "flask" },
  { id: "settings", label: "nav.settings", icon: "key-round" },
];

interface Props {
  t: (key: Key, vars?: Record<string, string | number>) => string;
  section: Section;
  onSection: (s: Section) => void;
  offline: boolean;
  jobs: ActiveJob[];
  lang: Lang;
  onLang: (l: Lang) => void;
  theme: Theme;
  onTheme: (t: Theme) => void;
  contrast: Contrast;
  onContrast: (c: Contrast) => void;
}

function Choice<T extends string>({
  label,
  value,
  options,
  onChange,
}: {
  label: string;
  value: T;
  options: { value: T; text: string }[];
  onChange: (v: T) => void;
}) {
  return (
    <div className="pref">
      <span className="pref-label" id={`pref-${label}`}>
        {label}
      </span>
      <div className="seg" role="group" aria-labelledby={`pref-${label}`}>
        {options.map((o) => (
          <button
            key={o.value}
            type="button"
            aria-pressed={value === o.value}
            onClick={() => onChange(o.value)}
          >
            {o.text}
          </button>
        ))}
      </div>
    </div>
  );
}

export function TopBar(p: Props) {
  const { t } = p;
  const menu = useRef<HTMLDetailsElement>(null);

  useEffect(() => {
    const close = () => menu.current?.removeAttribute("open");
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape" && menu.current?.open) {
        close();
        menu.current.querySelector("summary")?.focus();
      }
    };
    const onDown = (e: PointerEvent) => {
      if (menu.current && !menu.current.contains(e.target as Node)) close();
    };
    document.addEventListener("keydown", onKey);
    document.addEventListener("pointerdown", onDown);
    return () => {
      document.removeEventListener("keydown", onKey);
      document.removeEventListener("pointerdown", onDown);
    };
  }, []);

  return (
    <header className="top">
      <span className="brand">{t("app.name")}</span>
      <Tabs<Section> value={p.section} onValueChange={p.onSection} variant="pill">
        <TabsList aria-label={t("nav.label")}>
          {SECTIONS.map((s) => (
            <TabsTrigger key={s.id} value={s.id} icon={<Icon name={s.icon} size={18} />}>
              {t(s.label)}
            </TabsTrigger>
          ))}
        </TabsList>
      </Tabs>
      <div className="right">
        <div className="jobs" aria-label={t("jobs.label")}>
          {p.jobs.length > 0 && (
            <a className="job-pill" href={`#/studies/${p.jobs[0].study_id}`}>
              <Loading
                inline
                label={
                  p.jobs.length === 1
                    ? `${t("jobs.kind.hearings")} ${t("jobs.percent", { pct: percent(p.jobs[0]) })}`
                    : t("jobs.running", { n: p.jobs.length })
                }
              />
            </a>
          )}
        </div>
        <span className="it">
          <Icon name="shield-check" size={18} />
          {p.offline ? t("model.offline") : t("model.online")}
        </span>
        <details className="appearance" ref={menu}>
          <summary aria-label={t("appearance.label")}>
            <Icon name="languages" size={18} />
            <span>{p.lang === "zh" ? "中文" : "EN"}</span>
          </summary>
          <div className="menu">
            <Choice<Lang>
              label={t("lang.label")}
              value={p.lang}
              onChange={p.onLang}
              options={[
                { value: "en", text: t("lang.en") },
                { value: "zh", text: t("lang.zh") },
              ]}
            />
            <Choice<Theme>
              label={t("appearance.theme")}
              value={p.theme}
              onChange={p.onTheme}
              options={[
                { value: "light", text: t("theme.light") },
                { value: "dark", text: t("theme.dark") },
              ]}
            />
            <Choice<Contrast>
              label={t("appearance.contrast")}
              value={p.contrast}
              onChange={p.onContrast}
              options={[
                { value: "standard", text: t("contrast.standard") },
                { value: "medium", text: t("contrast.medium") },
                { value: "high", text: t("contrast.high") },
              ]}
            />
          </div>
        </details>
      </div>
    </header>
  );
}
