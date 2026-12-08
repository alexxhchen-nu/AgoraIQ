import { Button, Glass } from "glisse";
import { useCallback, useEffect, useRef, useState } from "react";
import { NumberTicker } from "@/components/motion/number-ticker";
import { ApiError, getStudy, type Study } from "./api";
import { SlideConfirm } from "../vendor/bencho/SlideConfirm";
import "../vendor/bencho/SlideConfirm.css";
import { Icon } from "./Icon";
import { SourcesPanel } from "./SourcesPanel";
import { Loading } from "./Loading";
import type { Key } from "./prefs";

type T = (key: Key, vars?: Record<string, string | number>) => string;

const ICON: Record<string, string> = {
  sources: "folder-open",
  coding: "list-checks",
  adjudication: "scale",
  twin_world: "git-compare",
  report: "file-text",
};

// Typed lookups so every step id maps to a real locale key.
const TITLE = {
  sources: "step.sources",
  coding: "step.coding",
  adjudication: "step.adjudication",
  twin_world: "step.twin_world",
  report: "step.report",
} as const satisfies Record<string, Key>;
const LINE = {
  sources: "step.sources.line",
  coding: "step.coding.line",
  adjudication: "step.adjudication.line",
  twin_world: "step.twin_world.line",
  report: "step.report.line",
} as const satisfies Record<string, Key>;
const HEADLINE = {
  sources: "step.sources.headline",
  coding: "step.coding.headline",
  adjudication: "step.adjudication.headline",
  twin_world: "step.twin_world.headline",
  report: "step.report.headline",
} as const satisfies Record<string, Key>;
const CTA = {
  sources: "step.sources.cta",
  coding: "step.coding.cta",
  adjudication: "step.adjudication.cta",
  twin_world: "step.twin_world.cta",
  report: "step.report.cta",
} as const satisfies Record<string, Key>;
const STATUS = {
  done: "step.status.done",
  next: "step.status.next",
  todo: "step.status.todo",
} as const satisfies Record<string, Key>;

type StepId = keyof typeof TITLE;
const known = (id: string): id is StepId => id in TITLE;

function scrollToStep(id: string) {
  const reduce = matchMedia("(prefers-reduced-motion: reduce)").matches;
  document
    .getElementById(`step-${id}`)
    ?.scrollIntoView({ behavior: reduce ? "auto" : "smooth", block: "start" });
}

function NextBar({
  t,
  next,
  allDone,
  show,
}: {
  t: T;
  next: StepId;
  allDone: boolean;
  show: boolean;
}) {
  if (!show) return null;
  const target = allDone ? "report" : next;
  return (
    <Glass
      className="nextbar"
      role="region"
      aria-label={t("study.nextbar.label")}
      style={{ borderRadius: 999 }}
    >
      <span className="nextbar-text">
        {t("study.nextbar.up", { step: t(TITLE[target]) })}
      </span>
      <Button variant="filled" size="lg" onClick={() => scrollToStep(target)}>
        {t(CTA[target])}
      </Button>
    </Glass>
  );
}

/** The Report panel: say who can read it, then ask for a deliberate slide.
 * Publishing itself is not built yet, so the slide says so and publishes
 * nothing. */
function ReportPublish({ t }: { t: T }) {
  const [asked, setAsked] = useState(false);
  return (
    <div className="publish">
      <h3 className="h-xs">{t("report.publish.title")}</h3>
      <p className="note">{t("report.audience")}</p>
      <SlideConfirm
        label={t("report.slide")}
        doneLabel={t("report.slide.done")}
        onConfirm={() => setAsked(true)}
        width={300}
      />
      {asked && (
        <p className="note" role="status">
          {t("report.unavailable")}
        </p>
      )}
    </div>
  );
}

function Ring({ done, total }: { done: number; total: number }) {
  const r = 86;
  const len = 2 * Math.PI * r;
  return (
    <svg viewBox="0 0 200 200" aria-hidden="true" className="ring-svg">
      <circle
        cx="100"
        cy="100"
        r={r}
        fill="none"
        stroke="var(--ag-on-hero)"
        strokeOpacity=".2"
        strokeWidth="14"
      />
      <circle
        cx="100"
        cy="100"
        r={r}
        fill="none"
        stroke="var(--ag-accent-graphic)"
        strokeWidth="14"
        strokeLinecap="round"
        strokeDasharray={`${(done / total) * len} ${len}`}
        transform="rotate(-90 100 100)"
      />
    </svg>
  );
}

export function StudyPage({ id, t }: { id: string; t: T }) {
  const [study, setStudy] = useState<Study | null>(null);
  const [problem, setProblem] = useState<"" | "missing" | "failed">("");
  const [current, setCurrent] = useState("");
  const heroRef = useRef<HTMLElement | null>(null);
  const [heroSeen, setHeroSeen] = useState(true);

  const load = useCallback(
    (keepCurrent: boolean) => {
      let live = true;
      getStudy(id)
        .then((s) => {
          if (!live) return;
          setStudy(s);
          if (!keepCurrent) setCurrent(s.next_step);
        })
        .catch((err) => {
          if (live)
            setProblem(
              err instanceof ApiError && err.status === 404
                ? "missing"
                : "failed",
            );
        });
      return () => {
        live = false;
      };
    },
    [id],
  );

  useEffect(() => {
    setStudy(null);
    setProblem("");
    return load(false);
  }, [load]);

  useEffect(() => {
    const el = heroRef.current;
    if (!el || typeof IntersectionObserver === "undefined") return;
    const io = new IntersectionObserver(([e]) =>
      setHeroSeen(e.isIntersecting),
    );
    io.observe(el);
    return () => io.disconnect();
  }, [study]);

  const back = (
    <a className="back" href="#/studies">
      <Icon name="arrow-left" size={18} />
      {t("study.back")}
    </a>
  );

  if (problem)
    return (
      <section>
        {back}
        <p className="error" role="alert">
          {t(problem === "missing" ? "study.notfound" : "study.err.load")}
        </p>
      </section>
    );
  if (!study)
    return (
      <section>
        {back}
        <Loading label={t("loading.study")} />
      </section>
    );

  if (study.read_only)
    return (
      <section>
        {back}
        <h1>{t("studies.early.name")}</h1>
        <p className="empty">{t("study.readonly.note")}</p>
        <p className="meta-line">
          {t("studies.runs", { count: study.run_count ?? 0 })}
        </p>
      </section>
    );

  const total = study.steps.length;
  const allDone = study.done_count === total;
  const next = known(study.next_step) ? study.next_step : "sources";
  const n = study.steps.findIndex((s) => s.id === next) + 1;

  return (
    <section aria-label={study.name}>
      {back}
      <div className="study-layout">
        <nav className="rail" aria-label={t("study.steps")}>
          {study.steps.map((s) =>
            known(s.id) ? (
              <button
                key={s.id}
                type="button"
                className={`rail-step ${s.status}`}
                aria-current={current === s.id ? "step" : undefined}
                onClick={() => {
                  setCurrent(s.id);
                  scrollToStep(s.id);
                }}
              >
                <span className="badge">
                  <Icon name={ICON[s.id]} size={22} />
                </span>
                <span className="rail-text">
                  <span className="rail-title">{t(TITLE[s.id])}</span>
                  <span className="rail-line">{t(LINE[s.id])}</span>
                </span>
                <span className="status">
                  {s.status === "done" && <Icon name="check" size={14} />}
                  {t(STATUS[s.status as keyof typeof STATUS])}
                </span>
              </button>
            ) : null,
          )}
        </nav>

        <div className="stack" data-glisse-backdrop="">
          <header className="hero" ref={heroRef}>
            <div className="hero-main">
              <p className="eyebrow">
                {allDone
                  ? study.name
                  : t("study.eyebrow", { name: study.name, n, total })}
              </p>
              <h1>
                {allDone ? t("study.alldone.headline") : t(HEADLINE[next])}
              </h1>
              {allDone && (
                <p className="hero-line">{t("study.alldone.line")}</p>
              )}
              <button
                type="button"
                className="btn-hero"
                onClick={() => scrollToStep(allDone ? "report" : next)}
              >
                {allDone ? t("step.report.cta") : t(CTA[next])}
              </button>
            </div>
            <div
              className="progress"
              role="progressbar"
              aria-valuemin={0}
              aria-valuemax={total}
              aria-valuenow={study.done_count}
              aria-valuetext={t("study.progress", {
                done: study.done_count,
                total,
              })}
            >
              <Ring done={study.done_count} total={total} />
              <div className="progress-mid">
                <b>
                  <NumberTicker value={study.done_count} startOnView={false} />
                  /{total}
                </b>
                <small>{t("study.progress.short")}</small>
              </div>
            </div>
          </header>

          {study.steps.map((s) =>
            known(s.id) ? (
              <section
                key={s.id}
                id={`step-${s.id}`}
                className="panel"
                aria-labelledby={`h-${s.id}`}
              >
                <h2 id={`h-${s.id}`} className="h-sm">
                  {t(TITLE[s.id])}
                </h2>
                <p className="lead">{t(LINE[s.id])}</p>
                {s.id === "sources" ? (
                  <SourcesPanel id={id} t={t} onChanged={() => load(true)} />
                ) : s.id === "report" ? (
                  <ReportPublish t={t} />
                ) : (
                  <p className="empty">{t("study.panel.empty")}</p>
                )}
              </section>
            ) : null,
          )}
        </div>
      </div>
      <NextBar t={t} next={next} allDone={allDone} show={!heroSeen} />
    </section>
  );
}
