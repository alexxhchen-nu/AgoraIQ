import { useEffect, useState, type FormEvent } from "react";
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

function StudyCard({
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

  return (
    <tr className={"study" + (study.read_only ? " ro" : "")}>
      <td className="c-name" data-label={t("studies.col.name")}>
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
      </td>
      <td className="c-next" data-label={t("studies.col.next")}>
        {study.read_only ? (
          <span className="chip">{t("studies.readonly")}</span>
        ) : (
          <span className="chip next">
            {t(NEXT[study.next_step] ?? "step.sources")}
          </span>
        )}
      </td>
      <td className="c-when" data-label={t("studies.col.activity")}>
        {study.read_only
          ? t("studies.runs", { count: study.run_count ?? 0 })
          : when}
      </td>
      <td className="c-act">
        {!study.read_only && !editing && (
          <button
            className="btn quiet"
            type="button"
            onClick={() => setEditing(true)}
          >
            {t("studies.rename")}
          </button>
        )}
      </td>
    </tr>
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

  return (
    <section aria-labelledby="studies-title">
      <h1 id="studies-title">{t("page.studies.title")}</h1>
      <form className="create" onSubmit={create}>
        <h2 className="create-title">{t("studies.new.title")}</h2>
        <label htmlFor="new-study">{t("studies.new.label")}</label>
        <div className="row">
          <input
            id="new-study"
            value={name}
            maxLength={80}
            autoComplete="off"
            onChange={(e) => setName(e.target.value)}
            aria-describedby="new-study-hint"
          />
          <button className="btn" type="submit" disabled={busy || !name.trim()}>
            <Icon name="folder-open" size={18} />
            {t("studies.create")}
          </button>
        </div>
        <p id="new-study-hint" className="hint">
          {t("studies.new.hint")}
        </p>
        {error && (
          <p className="error" role="alert">
            {error}
          </p>
        )}
      </form>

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
        <table className="studies">
          <caption className="sr-only">{t("page.studies.title")}</caption>
          <thead>
            <tr>
              <th scope="col">{t("studies.col.name")}</th>
              <th scope="col">{t("studies.col.next")}</th>
              <th scope="col">{t("studies.col.activity")}</th>
              <th scope="col">
                <span className="sr-only">{t("studies.col.actions")}</span>
              </th>
            </tr>
          </thead>
          <tbody>
            {studies.map((x) => (
              <StudyCard
                key={x.id}
                study={x}
                t={t}
                lang={lang}
                onRenamed={replace}
              />
            ))}
          </tbody>
        </table>
      )}
    </section>
  );
}
