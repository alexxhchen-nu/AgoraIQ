import { useEffect, useState } from "react";
import { DotMatrix } from "dot-anime-react";
import { Glass, SegmentedControl } from "glisse";
import { NumberTicker } from "@/components/motion/number-ticker";
import { Tabs, TabsList, TabsTrigger } from "@/components/motion/tabs";
import { SlideConfirm } from "../src/vendor/bencho/SlideConfirm";
import "../src/vendor/bencho/SlideConfirm.css";
import { COPY, QUOTES, type Copy, type Lang } from "./copy";
import { ICONS } from "./icons";
import { LabPage, SettingsPage } from "./pages";

type Variant = "A" | "B" | "C";
type Theme = "light" | "dark";
type Contrast = "standard" | "medium" | "high";
const VARIANTS: Variant[] = ["A", "B", "C"];
const STEP_ICONS = [
  "folder-open",
  "list-checks",
  "scale",
  "git-compare",
  "file-text",
];
const NOW = 2; // the current step (0-based)
const OPT_ICONS = ["upload", "database", "search", "flask"];

// Not in the 26-icon Kubai export; drawn to match its 1.5 line weight.
const EXTRA: Record<string, string[]> = {
  "arrow-left": ["M19 12L5 12", "M11 6L5 12L11 18"],
};

function Icon({ name, size = 20 }: { name: string; size?: number }) {
  const paths = ICONS[name] ?? EXTRA[name] ?? [];
  return (
    <svg
      className="i"
      width={size}
      height={size}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.5"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      {paths.map((d, i) => (
        <path key={i} d={d} />
      ))}
    </svg>
  );
}

// 5x5 ripple from the centre. Index = row * 5 + column.
const RIPPLE = [
  [12],
  [7, 11, 13, 17],
  [2, 6, 8, 10, 14, 16, 18, 22],
  [1, 3, 5, 9, 15, 19, 21, 23],
  [7, 11, 13, 17],
];

function Dots() {
  const still =
    typeof window !== "undefined" &&
    window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  return (
    <DotMatrix
      sequence={still ? [[2, 6, 8, 10, 14, 16, 18, 22]] : RIPPLE}
      cols={5}
      rows={5}
      dotSize={4}
      gap={2}
      shape="circle"
      interval={140}
      active={!still}
      color="var(--ag-text)"
      inactiveColor="color-mix(in srgb, var(--ag-text) 18%, transparent)"
      aria-hidden="true"
    />
  );
}

function statusOf(i: number) {
  return i < NOW ? "done" : i === NOW ? "now" : "up";
}

function Sentence({ text }: { text: string }) {
  // Keep hearing IDs and "read-only" on one line.
  const parts = text.split(/(CHRG-[0-9a-z]+|read-only)/g);
  return (
    <>
      {parts.map((p, i) =>
        i % 2 ? (
          <span className="nb" key={i}>
            {p}
          </span>
        ) : (
          p
        ),
      )}
    </>
  );
}

type Section = "studies" | "lab" | "settings";

function Header({
  t,
  lang,
  section,
  setSection,
}: {
  t: Copy;
  lang: Lang;
  section: Section;
  setSection: (s: Section) => void;
}) {
  return (
    <div className="top">
      <span className="brand">AgoraIQ</span>
      <Tabs<Section>
        value={section}
        onValueChange={setSection}
        variant="pill"
      >
        <TabsList aria-label="Sections">
          {t.tabs.map((x, i) => (
            <TabsTrigger
              key={x}
              value={(["studies", "lab", "settings"] as Section[])[i]}
              icon={<Icon name={["folder-open", "flask", "key-round"][i]} size={18} />}
            >
              {x}
            </TabsTrigger>
          ))}
        </TabsList>
      </Tabs>
      <div className="right">
        <div className="job">
          <Dots />
          {t.job}
        </div>
        <span className="it">
          <Icon name="shield-check" size={18} />
          {t.offline}
        </span>
        <span className="it">
          <Icon name="languages" size={18} />
          {lang === "en" ? "EN · 中文" : "中文 · EN"}
        </span>
      </div>
    </div>
  );
}

function Hero({
  t,
  slim,
  onStart,
}: {
  t: Copy;
  slim?: boolean;
  onStart: () => void;
}) {
  const dash = (NOW / 5) * 540;
  return (
    <section className={"hero" + (slim ? " slim" : "")}>
      <div>
        <div className="eyebrow">{t.eyebrow}</div>
        <h1>{t.h1}</h1>
        <p>{t.p}</p>
        {!slim && (
          <div className="cite">
            <Sentence text={t.cite} />
          </div>
        )}
        <div className="cta">
          <button className="btn-hero" onClick={onStart}>
            <Icon name="play" size={19} />
            {t.cta}
          </button>
          <span>{t.left}</span>
        </div>
      </div>
      {!slim && (
        <div className="progress">
          <svg viewBox="0 0 200 200" aria-hidden="true">
            <circle
              cx="100"
              cy="100"
              r="86"
              fill="none"
              stroke="var(--ag-on-hero)"
              strokeOpacity=".2"
              strokeWidth="14"
            />
            <circle
              cx="100"
              cy="100"
              r="86"
              fill="none"
              stroke="var(--ag-accent-graphic)"
              strokeWidth="14"
              strokeLinecap="round"
              strokeDasharray={`${dash} 540`}
              transform="rotate(-90 100 100)"
            />
          </svg>
          <div className="mid">
            <b>{NOW}/5</b>
            <small>{t.ringlabel}</small>
          </div>
        </div>
      )}
    </section>
  );
}

function StepCard({
  t,
  i,
  onOpen,
  current,
}: {
  t: Copy;
  i: number;
  onOpen: (i: number) => void;
  current?: boolean;
}) {
  const s = statusOf(i);
  const label = s === "done" ? t.done : s === "now" ? t.next : t.notStarted;
  return (
    <button
      className={`sc ${s}`}
      onClick={() => onOpen(i)}
      aria-current={current ? "true" : undefined}
    >
      <div className="badge">
        <Icon name={STEP_ICONS[i]} size={22} />
      </div>
      <h3>{t.steps[i].h}</h3>
      <p>{t.steps[i].p}</p>
      <span className="st">
        {s === "done" && <Icon name="check" size={14} />}
        {label}
      </span>
    </button>
  );
}

function AddMaterial({ t }: { t: Copy }) {
  return (
    <section className="add">
      <div>
        <h2>{t.addh}</h2>
        <p>{t.addp}</p>
      </div>
      <div className="opts">
        {t.opts.map((o, i) => (
          <button className="opt" key={o.h}>
            <Icon name={OPT_ICONS[i]} size={24} />
            <span>
              {o.h}
              <small>{o.s}</small>
            </span>
          </button>
        ))}
      </div>
    </section>
  );
}

function Adjudication({ t }: { t: Copy }) {
  const [left, setLeft] = useState(37);
  const [pick, setPick] = useState<number | null>(null);
  const [q, setQ] = useState(0);
  const decide = (c: number) => {
    setPick(c);
    window.setTimeout(() => {
      setLeft((n) => Math.max(0, n - 1));
      setQ((n) => (n + 1) % QUOTES.length);
      setPick(null);
    }, 420);
  };
  return (
    <div className="panel">
      <h2>{t.adj.h}</h2>
      <p className="lead">{t.adj.lead}</p>
      <div className="counter" aria-live="polite">
        <span className="num">
          <NumberTicker value={left} startOnView={false} />
        </span>
        {t.adj.counter}
      </div>
      <blockquote className="quote">
        {QUOTES[q]}
        <cite>{t.adj.quoteBy}</cite>
      </blockquote>
      <div className="choices" role="group" aria-label={t.adj.pick}>
        {t.adj.codes.map((c, i) => (
          <button
            key={c}
            className="choice"
            aria-pressed={pick === i}
            onClick={() => decide(i)}
          >
            {pick === i && <Icon name="check" size={18} />}
            {c}
          </button>
        ))}
      </div>
      <p className="note">{t.adj.exampleCodes}</p>
    </div>
  );
}

function Coding({ t }: { t: Copy }) {
  return (
    <div className="panel">
      <h2>{t.steps[1].h}</h2>
      <p className="lead">{t.steps[1].p}</p>
      <div className="twin">
        <div className="b">
          <b>
            <NumberTicker value={233} startOnView={false} />
          </b>
          <span className="lbl">{t.coding.turns}</span>
        </div>
        <div className="a">
          <b>
            <NumberTicker value={83.9} decimals={1} suffix="%" startOnView={false} />
          </b>
          <span className="lbl">{t.coding.agree}</span>
        </div>
      </div>
    </div>
  );
}

function Twin({ t }: { t: Copy }) {
  return (
    <div className="panel">
      <h2>{t.twin.h}</h2>
      <p className="lead">{t.twin.lead}</p>
      <div className="twin">
        <div className="a">
          <b>—</b>
          <span className="lbl">{t.twin.a}</span>
        </div>
        <div className="b">
          <b>—</b>
          <span className="lbl">{t.twin.b}</span>
        </div>
      </div>
      <p className="note" style={{ marginTop: 14 }}>
        {t.twin.example}
      </p>
    </div>
  );
}

function Report({ t }: { t: Copy }) {
  const [published, setPublished] = useState(false);
  return (
    <div className="panel">
      <h2>{t.report.h}</h2>
      <p className="lead">{t.report.lead}</p>
      <div className="actions">
        <button className="btn">
          <Icon name="file-text" size={20} />
          {t.report.download}
        </button>
      </div>
      <div className="sub">{t.report.publish}</div>
      <p className="note" style={{ marginBottom: 14 }}>
        <Sentence text={t.report.publishNote} />
      </p>
      <SlideConfirm
        key={t.report.slide}
        label={t.report.slide}
        doneLabel={t.report.slideDone}
        onConfirm={() => setPublished(true)}
        width={300}
      />
      <span className="note" aria-live="polite">
        {published ? t.report.slideDone : ""}
      </span>
    </div>
  );
}

function Sources({ t }: { t: Copy }) {
  return (
    <div className="panel">
      <h2>{t.steps[0].h}</h2>
      <p className="lead">
        <Sentence text={t.cite} />
      </p>
      <AddMaterial t={t} />
    </div>
  );
}

function StepPanel({ t, i }: { t: Copy; i: number }) {
  return [
    <Sources key="s" t={t} />,
    <Coding key="c" t={t} />,
    <Adjudication key="a" t={t} />,
    <Twin key="t" t={t} />,
    <Report key="r" t={t} />,
  ][i];
}

function BackBar({ t, onBack }: { t: Copy; onBack: () => void }) {
  return (
    <button className="back" onClick={onBack}>
      <Icon name="arrow-left" size={18} />
      {t.back}
    </button>
  );
}

/* ── Variant A: cards row, step opens a panel ─────────────── */
function VariantA({ t }: { t: Copy }) {
  const [open, setOpen] = useState<number | null>(null);
  if (open !== null)
    return (
      <>
        <BackBar t={t} onBack={() => setOpen(null)} />
        <StepPanel t={t} i={open} />
      </>
    );
  return (
    <>
      <Hero t={t} onStart={() => setOpen(NOW)} />
      <div className="steps">
        {t.steps.map((_, i) => (
          <StepCard key={i} t={t} i={i} onOpen={setOpen} />
        ))}
      </div>
      <AddMaterial t={t} />
    </>
  );
}

/* ── Variant B: rail + detail pane ────────────────────────── */
function VariantB({ t }: { t: Copy }) {
  const [sel, setSel] = useState(NOW);
  const go = (i: number) => {
    setSel(i);
    document
      .getElementById(`step-${i}`)
      ?.scrollIntoView({ behavior: "smooth", block: "start" });
  };
  return (
    <div className="rail-layout">
      <nav className="rail sticky-rail" aria-label="Steps">
        {t.steps.map((_, i) => (
          <StepCard key={i} t={t} i={i} onOpen={go} current={i === sel} />
        ))}
      </nav>
      <div className="stack">
        <Hero t={t} slim onStart={() => go(NOW)} />
        {t.steps.map((_, i) => (
          <section key={i} id={`step-${i}`} className="stack-item">
            <StepPanel t={t} i={i} />
          </section>
        ))}
      </div>
    </div>
  );
}

/* ── Variant C: focus stage with stepper ──────────────────── */
function VariantC({ t }: { t: Copy }) {
  const [cur, setCur] = useState(NOW);
  const nextI = Math.min(cur + 1, 4);
  return (
    <>
      <div className="stepper" role="tablist" aria-label="Steps">
        {t.steps.map((s, i) => (
          <button
            key={i}
            role="tab"
            aria-label={s.h}
            aria-selected={i === cur}
            className={i === cur ? "cur" : i < NOW ? "done" : ""}
            onClick={() => setCur(i)}
          />
        ))}
      </div>
      <div className="stage">
        <div>
          {cur === NOW && <Hero t={t} slim onStart={() => setCur(NOW)} />}
          <div style={{ height: cur === NOW ? 22 : 0 }} />
          <StepPanel t={t} i={cur} />
        </div>
        {cur < 4 && (
          <div className="peek">
            <StepCard t={t} i={nextI} onOpen={setCur} />
          </div>
        )}
      </div>
    </>
  );
}

function Switcher(props: {
  t: Copy;
  variant: Variant;
  setVariant: (v: Variant) => void;
  theme: Theme;
  setTheme: (t: Theme) => void;
  contrast: Contrast;
  setContrast: (c: Contrast) => void;
  lang: Lang;
  setLang: (l: Lang) => void;
}) {
  const { t } = props;
  return (
    <Glass
      className="switcher"
      role="toolbar"
      aria-label="Prototype controls"
      style={{ borderRadius: 24 }}
    >
      <SegmentedControl
        size="sm"
        aria-label="Layout"
        value={props.variant}
        onValueChange={(v) => props.setVariant(v as Variant)}
        items={VARIANTS.map((v, i) => ({
          value: v,
          label: `${v} · ${t.variants[i]}`,
        }))}
      />
      <SegmentedControl
        size="sm"
        aria-label="Theme"
        value={props.theme}
        onValueChange={(v) => props.setTheme(v as Theme)}
        items={[
          { value: "light", label: t.theme[0] },
          { value: "dark", label: t.theme[1] },
        ]}
      />
      <SegmentedControl
        size="sm"
        aria-label="Contrast"
        value={props.contrast}
        onValueChange={(v) => props.setContrast(v as Contrast)}
        items={[
          { value: "standard", label: t.contrast[0] },
          { value: "medium", label: t.contrast[1] },
          { value: "high", label: t.contrast[2] },
        ]}
      />
      <SegmentedControl
        size="sm"
        aria-label="Language"
        value={props.lang}
        onValueChange={(v) => props.setLang(v as Lang)}
        items={[
          { value: "en", label: "EN" },
          { value: "zh", label: "中文" },
        ]}
      />
    </Glass>
  );
}

function param<T extends string>(key: string, ok: T[], dflt: T): T {
  const v = new URLSearchParams(location.search).get(key) as T | null;
  return v && ok.includes(v) ? v : dflt;
}

export function App() {
  const [variant, setVariant] = useState<Variant>(
    param<Variant>("variant", VARIANTS, "B"),
  );
  const [theme, setTheme] = useState<Theme>(
    param<Theme>("theme", ["light", "dark"], "light"),
  );
  const [contrast, setContrast] = useState<Contrast>(
    param<Contrast>("contrast", ["standard", "medium", "high"], "medium"),
  );
  const [lang, setLang] = useState<Lang>(param<Lang>("lang", ["en", "zh"], "en"));
  const t = COPY[lang];
  const [section, setSection] = useState<Section>(
    param<Section>("section", ["studies", "lab", "settings"], "studies"),
  );

  useEffect(() => {
    const h = document.documentElement;
    h.dataset.theme = theme;
    h.dataset.contrast = contrast;
    h.lang = lang === "en" ? "en" : "zh-CN";
    const u = new URL(location.href);
    u.searchParams.set("variant", variant);
    u.searchParams.set("theme", theme);
    u.searchParams.set("contrast", contrast);
    u.searchParams.set("lang", lang);
    u.searchParams.set("section", section);
    history.replaceState(null, "", u);
  }, [variant, theme, contrast, lang, section]);

  useEffect(() => {
    const on = (e: KeyboardEvent) => {
      const el = e.target as HTMLElement;
      if (/INPUT|TEXTAREA|SELECT/.test(el.tagName)) return;
      const i = VARIANTS.indexOf(variant);
      if (e.key === "ArrowRight")
        setVariant(VARIANTS[(i + 1) % VARIANTS.length]);
      if (e.key === "ArrowLeft")
        setVariant(VARIANTS[(i + VARIANTS.length - 1) % VARIANTS.length]);
    };
    window.addEventListener("keydown", on);
    return () => window.removeEventListener("keydown", on);
  }, [variant]);

  return (
    <div className="wrap">
      <Header t={t} lang={lang} section={section} setSection={setSection} />
      <main key={section + variant + lang}>
        {section === "lab" && <LabPage t={t} Icon={Icon} />}
        {section === "settings" && <SettingsPage t={t} Icon={Icon} />}
        {section === "studies" && variant === "A" && <VariantA t={t} />}
        {section === "studies" && variant === "B" && <VariantB t={t} />}
        {section === "studies" && variant === "C" && <VariantC t={t} />}
      </main>
      <Switcher
        t={t}
        variant={variant}
        setVariant={setVariant}
        theme={theme}
        setTheme={setTheme}
        contrast={contrast}
        setContrast={setContrast}
        lang={lang}
        setLang={setLang}
      />
    </div>
  );
}
