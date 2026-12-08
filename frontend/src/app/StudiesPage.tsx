import { useEffect, useState, type FormEvent, type MouseEvent } from "react";
import { NumberTicker } from "@/components/motion/number-ticker";
import { ApiError, createStudy, listStudies, renameStudy, type Study } from "./api";
import { Icon } from "./Icon";
import { Loading } from "./Loading";
import type { Key } from "./prefs";

type T = (key: Key, vars?: Record<string, string | number>) => string;

const NEXT: Record<string, Key> = {
  sources: "step.sources",
  coding: "step.coding",
  adjudication: "step.adjudication",
  twin_world: "step.twin_world",
  report: "step.report",
};

function errorText(t: T, err: unknown): string {
  const status = err instanceof ApiError ? err.status : 0;
  if (status === 409) return t("studies.err.duplicate");
  if (status === 400 || status === 422) return t("studies.err.name");
  if (status === 403) return t("studies.err.readonly");
  return t("studies.err.generic");
}

/** Five small bars, one per step. Done steps are filled. */
function Segments({ study, t }: { study: Study; t: T }) {
  const total = study.steps.length;
  return (
    <div
      className="segments"
      role="img"
      aria-label={t("study.progress", { done: study.done_count, total })}
    >
      <div className="seg-bars" aria-hidden="true">
        {study.steps.map((s) => (
          <i key={s.id} className={s.status} />
        ))}
      </div>
      <span className="seg-text">
        {study.done_count}/{total}
      </span>
    </div>
  );
}

function StudyRow({
  study,
  t,
  lang,
  onRenamed,
}: {
  study: Study;
  t: T;
  lang: string;
  onRenamed: (s: Study) => void;
}) {
  const [editing, setEditing] = useState(false);
  const [name, setName] = useState(study.name);
  const [error, setError] = useState("");
  const when = new Intl.DateTimeFormat(lang === "zh" ? "zh-CN" : "en", {
    dateStyle: "medium",
    timeStyle: "short",
  }).format(new Date(study.updated_at));

  async function save(e: FormEvent) {
    e.preventDefault();
    try {
      onRenamed(await renameStudy(study.id, name));
      setEditing(false);
      setError("");
    } catch (err) {
      setError(errorText(t, err));
    }
  }

  // The whole card opens the Study. Buttons, fields and the link itself keep
  // their own behaviour, so the keyboard path is unchanged.
  const open = (e: MouseEvent<HTMLLIElement>) => {
    if (editing) return;
    if ((e.target as HTMLElement).closest("a,button,input,form")) return;
    location.hash = `/studies/${study.id}`;
  };

  return (
    <li
      className={"study" + (study.read_only ? " ro" : "") + (editing ? "" : " clickable")}
      onClick={open}
    >
      <div className="study-main">
        {editing ? (
          <form className="inline" onSubmit={save}>
            <label className="sr-only" htmlFor={`rename-${study.id}`}>
              {t("studies.rename.label")}
            </label>
            <input
              id={`rename-${study.id}`}
              value={name}
              maxLength={80}
              autoFocus
              onChange={(e) => setName(e.target.value)}
            />
            <button className="btn" type="submit">
              {t("studies.save")}
            </button>
            <button
              className="btn quiet"
              type="button"
              onClick={() => {
                setEditing(false);
                setName(study.name);
                setError("");
              }}
            >
              {t("studies.cancel")}
            </button>
          </form>
        ) : (
          <a className="study-name" href={`#/studies/${study.id}`}>
            {study.read_only ? t("studies.early.name") : study.name}
          </a>
        )}
        {error && (
          <p className="error" role="alert">
            {error}
          </p>
        )}
        <p className="study-when">
          {study.read_only
            ? t("studies.runs", { count: study.run_count ?? 0 })
            : when}
        </p>
      </div>
      <div className="study-side">
        {study.read_only ? (
          <span className="chip">{t("studies.readonly")}</span>
        ) : (
          <>
            <Segments study={study} t={t} />
            <span className="chip next">
              {t(NEXT[study.next_step] ?? "step.sources")}
            </span>
          </>
        )}
        {!study.read_only && !editing && (
          <button
            className="btn quiet"
            type="button"
            onClick={() => setEditing(true)}
          >
            {t("studies.rename")}
          </button>
        )}
      </div>
    </li>
  );
}

export function StudiesPage({ t, lang }: { t: T; lang: string }) {
  const [studies, setStudies] = useState<Study[] | null>(null);
  const [failed, setFailed] = useState(false);
  const [name, setName] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    let live = true;
    listStudies()
      .then((s) => live && setStudies(s))
      .catch(() => live && setFailed(true));
    return () => {
      live = false;
    };
  }, []);

  async function create(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    try {
      const made = await createStudy(name);
      setStudies((all) => [made, ...(all ?? [])]);
      setName("");
      setError("");
    } catch (err) {
      setError(errorText(t, err));
    } finally {
      setBusy(false);
    }
  }

  const replace = (s: Study) =>
    setStudies((all) => (all ?? []).map((x) => (x.id === s.id ? s : x)));

  const mine = (studies ?? []).filter((s) => !s.read_only);
  const latest = mine[0];
  const has = mine.length > 0;

  return (
    <section aria-labelledby="studies-title">
      <header className="hero hero-studies">
        <div className="hero-main">
          <p className="eyebrow">{t("page.studies.title")}</p>
          <h1 id="studies-title">
            {has ? t("studies.hero.title.has") : t("studies.hero.title.none")}
          </h1>
          <p className="hero-line">
            {has ? t("studies.hero.line.has") : t("studies.hero.line.none")}
          </p>
          {latest ? (
            <a className="btn-hero" href={`#/studies/${latest.id}`}>
              {t("studies.continue", { name: latest.name })}
            </a>
          ) : (
            <a className="btn-hero" href="#new-study" onClick={(e) => {
              e.preventDefault();
              document.getElementById("new-study")?.focus();
            }}>
              {t("studies.new.title")}
            </a>
          )}
        </div>
        <div className="hero-stat" aria-hidden="true">
          <b>
            <NumberTicker value={mine.length} startOnView={false} />
          </b>
          <small>{t("studies.stat.label")}</small>
        </div>
      </header>

      <div className="studies-layout">
        <div>
          {!studies && !failed && <Loading label={t("loading.studies")} />}
          {failed && (
            <p className="error" role="alert">
              {t("studies.err.load")}
            </p>
          )}
          {studies && studies.length === 0 && (
            <p className="empty">{t("studies.empty")}</p>
          )}
          {studies && studies.length > 0 && (
            <ul className="study-list" aria-label={t("page.studies.title")}>
              {studies.map((x) => (
                <StudyRow
                  key={x.id}
                  study={x}
                  t={t}
                  lang={lang}
                  onRenamed={replace}
                />
              ))}
            </ul>
          )}
        </div>

        <form className="create" onSubmit={create}>
          <h2 className="create-title">{t("studies.new.title")}</h2>
          <label htmlFor="new-study">{t("studies.new.label")}</label>
          <input
            id="new-study"
            value={name}
            maxLength={80}
            autoComplete="off"
            onChange={(e) => setName(e.target.value)}
            aria-describedby="new-study-hint"
          />
          <p id="new-study-hint" className="hint">
            {t("studies.new.hint")}
          </p>
          <button className="btn" type="submit" disabled={busy || !name.trim()}>
            <Icon name="folder-open" size={18} />
            {t("studies.create")}
          </button>
          {error && (
            <p className="error" role="alert">
              {error}
            </p>
          )}
        </form>
      </div>
    </section>
  );
}
