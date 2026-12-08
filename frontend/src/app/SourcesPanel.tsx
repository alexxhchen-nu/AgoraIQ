import { useCallback, useEffect, useRef, useState, type DragEvent } from "react";
import {
  addDataset,
  cancelJob,
  getJob,
  getSources,
  listDatasets,
  listJobs,
  startHearings,
  uploadSources,
  type AddResult,
  type Dataset,
  type Job,
  type SourcesSummary,
} from "./api";
import { isActive, jobError, jobMessage, percent } from "./jobs";
import { Icon } from "./Icon";
import { Loading } from "./Loading";
import type { Key } from "./prefs";

type T = (key: Key, vars?: Record<string, string | number>) => string;

const REASON = {
  unsupported_type: "sources.reason.unsupported_type",
  empty: "sources.reason.empty",
  too_large: "sources.reason.too_large",
  unreadable: "sources.reason.unreadable",
  no_text: "sources.reason.no_text",
  duplicate: "sources.reason.duplicate",
} as const satisfies Record<string, Key>;

const docs = (t: T, n: number) =>
  t(n === 1 ? "sources.docs.one" : "sources.docs.other", { n });
const count = (t: T, n: number) =>
  t(n === 1 ? "sources.count.one" : "sources.count.other", { n });

function size(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

function reasonText(t: T, r: AddResult, mb: number): string {
  const code = r.code as keyof typeof REASON;
  if (!(code in REASON)) return "";
  const ext = r.name.includes(".") ? r.name.split(".").pop() : "";
  return t(REASON[code], { type: ext ?? "", mb });
}

export function SourcesPanel({
  id,
  t,
  onChanged,
}: {
  id: string;
  t: T;
  onChanged: () => void;
}) {
  const [data, setData] = useState<SourcesSummary | null>(null);
  const [datasets, setDatasets] = useState<Dataset[] | null>(null);
  const [showSets, setShowSets] = useState(false);
  const [busy, setBusy] = useState(false);
  const [results, setResults] = useState<AddResult[]>([]);
  const [failed, setFailed] = useState(false);
  const [over, setOver] = useState(false);
  const input = useRef<HTMLInputElement>(null);
  const [showHearings, setShowHearings] = useState(false);
  const [query, setQuery] = useState("");
  const [howMany, setHowMany] = useState(3);
  const [job, setJob] = useState<Job | null>(null);
  const [stopping, setStopping] = useState(false);

  const load = useCallback(() => {
    getSources(id)
      .then(setData)
      .catch(() => setFailed(true));
  }, [id]);
  useEffect(load, [load]);

  // Pick up a job that is still running (or just ended) after a reload.
  useEffect(() => {
    let live = true;
    listJobs(id)
      .then((all) => {
        const j = all.find(isActive) ?? null;
        if (live) setJob(j);
      })
      .catch(() => undefined);
    return () => {
      live = false;
    };
  }, [id]);

  // Follow the job until it ends, then refresh the Study.
  useEffect(() => {
    if (!job || !isActive(job)) return;
    let live = true;
    const timer = window.setInterval(() => {
      getJob(id, job.id)
        .then((next) => {
          if (!live) return;
          setJob(next);
          if (!isActive(next)) {
            setStopping(false);
            load();
            onChanged();
          }
        })
        .catch(() => undefined);
    }, 1000);
    return () => {
      live = false;
      window.clearInterval(timer);
    };
  }, [id, job, load, onChanged]);

  async function fetchHearings() {
    setFailed(false);
    try {
      setJob(await startHearings(id, query.trim(), howMany));
      setShowHearings(false);
    } catch {
      setFailed(true);
    }
  }

  async function stopJob() {
    if (!job) return;
    setStopping(true);
    try {
      setJob(await cancelJob(id, job.id));
    } catch {
      setStopping(false);
    }
  }

  async function run(job: Promise<AddResult[]>) {
    setBusy(true);
    setFailed(false);
    try {
      setResults(await job);
      load();
      onChanged();
    } catch {
      setFailed(true);
    } finally {
      setBusy(false);
    }
  }

  const onFiles = (files: FileList | File[] | null) => {
    const list = files ? Array.from(files) : [];
    if (list.length) void run(uploadSources(id, list));
  };
  const onDrop = (e: DragEvent) => {
    e.preventDefault();
    setOver(false);
    onFiles(e.dataTransfer.files);
  };
  const openSets = () => {
    setShowSets((v) => !v);
    if (!datasets) listDatasets().then(setDatasets).catch(() => setFailed(true));
  };

  const mb = data?.limits.max_file_mb ?? 20;
  const types = (data?.limits.types ?? []).map((x) => x.slice(1)).join(", ");
  const tally = (s: string) => results.filter((r) => r.status === s).length;

  return (
    <div className="sources">
      {data && data.totals.sources > 0 && (
        <p className="totals">
          {count(t, data.totals.sources)} · {docs(t, data.totals.documents)}
        </p>
      )}

      <h3 className="h-xs">{t("sources.add.title")}</h3>
      <div className="groups">
        <div>
          <p className="group-label">{t("sources.group.computer")}</p>
          <button
            type="button"
            className="option"
            onClick={() => input.current?.click()}
            disabled={busy}
          >
            <span className="badge">
              <Icon name="upload" size={22} />
            </span>
            <span>
              <b>{t("sources.upload.title")}</b>
              <small>{t("sources.upload.line")}</small>
            </span>
          </button>
        </div>
        <div>
          <p className="group-label">{t("sources.group.practice")}</p>
          <button
            type="button"
            className="option"
            aria-expanded={showSets}
            onClick={openSets}
            disabled={busy}
          >
            <span className="badge">
              <Icon name="flask" size={22} />
            </span>
            <span>
              <b>{t("sources.dataset.title")}</b>
              <small>{t("sources.dataset.line")}</small>
            </span>
          </button>
        </div>
      </div>

      <div className="groups">
        <div>
          <p className="group-label">{t("sources.group.public")}</p>
          <button
            type="button"
            className="option"
            aria-expanded={showHearings}
            onClick={() => setShowHearings((v) => !v)}
            disabled={busy || (job !== null && isActive(job))}
          >
            <span className="badge">
              <Icon name="database" size={22} />
            </span>
            <span>
              <b>{t("sources.hearings.title")}</b>
              <small>{t("sources.hearings.line")}</small>
            </span>
          </button>
        </div>
      </div>

      {showHearings && (
        <form
          className="hearings-form"
          onSubmit={(e) => {
            e.preventDefault();
            void fetchHearings();
          }}
        >
          <label>
            {t("sources.hearings.query")}
            <input
              value={query}
              maxLength={200}
              autoComplete="off"
              onChange={(e) => setQuery(e.target.value)}
            />
          </label>
          <label>
            {t("sources.hearings.count")}
            <input
              type="number"
              min={1}
              max={20}
              value={howMany}
              onChange={(e) =>
                setHowMany(Math.min(20, Math.max(1, Number(e.target.value) || 1)))
              }
            />
          </label>
          <button className="btn" type="submit" disabled={!query.trim()}>
            {t("sources.hearings.start")}
          </button>
          <p className="hint">{t("sources.hearings.query.hint")}</p>
        </form>
      )}

      {job && (
        <div
          className={`jobcard ${job.status}`}
          role="status"
          aria-live="polite"
        >
          {isActive(job) ? (
            <>
              <div className="jobcard-head">
                <span>
                  {t("jobs.kind.hearings")}{" "}
                  {t("jobs.percent", { pct: percent(job) })}
                </span>
                <button
                  type="button"
                  className="btn quiet"
                  disabled={stopping}
                  onClick={() => void stopJob()}
                >
                  {t(stopping ? "jobs.cancelling" : "jobs.cancel")}
                </button>
              </div>
              <div
                className="bar"
                role="progressbar"
                aria-valuemin={0}
                aria-valuemax={100}
                aria-valuenow={percent(job)}
              >
                <i style={{ width: `${percent(job)}%` }} />
              </div>
              <small>{jobMessage(t, job)}</small>
            </>
          ) : job.status === "done" ? (
            <b>
              {t("jobs.done.hearings", {
                docs: docs(t, job.result?.documents ?? 0),
                hearings: t(
                  (job.result?.hearings ?? 0) === 1
                    ? "sources.hearings.one"
                    : "sources.hearings.other",
                  { n: job.result?.hearings ?? 0 },
                ),
              })}
            </b>
          ) : job.status === "cancelled" ? (
            <b>{t("jobs.cancelled")}</b>
          ) : (
            <b>{jobError(t, job)}</b>
          )}
        </div>
      )}

      <div
        className={"dropzone" + (over ? " over" : "")}
        onDragOver={(e) => {
          e.preventDefault();
          setOver(true);
        }}
        onDragLeave={() => setOver(false)}
        onDrop={onDrop}
      >
        <Icon name="upload" size={24} />
        <button
          type="button"
          className="link"
          onClick={() => input.current?.click()}
          disabled={busy}
        >
          {t("sources.drop")}
        </button>
        <small>{t("sources.drop.hint", { types, mb })}</small>
        <input
          ref={input}
          type="file"
          multiple
          hidden
          accept={(data?.limits.types ?? []).join(",")}
          aria-label={t("sources.upload.title")}
          onChange={(e) => {
            onFiles(e.target.files);
            e.target.value = "";
          }}
        />
      </div>

      {showSets && (
        <div className="datasets">
          <h3 className="h-xs">{t("sources.datasets.title")}</h3>
          {!datasets && <Loading label={t("loading")} />}
          <ul className="rows">
            {(datasets ?? []).map((d) => (
              <li key={d.dataset_id} className="row">
                <span className="row-main">
                  <b>{d.title}</b>
                  <small>
                    {docs(t, d.document_count)} · {d.license}
                  </small>
                </span>
                <button
                  type="button"
                  className="btn quiet"
                  disabled={busy}
                  onClick={() => void run(addDataset(id, d.dataset_id))}
                >
                  {t("sources.dataset.add")}
                </button>
              </li>
            ))}
          </ul>
        </div>
      )}

      {busy && <Loading label={t("sources.adding")} />}
      {failed && (
        <p className="error" role="alert">
          {t("sources.err")}
        </p>
      )}

      {results.length > 0 && !busy && (
        <div className="outcome" role="status">
          <p className="outcome-line">
            {t("sources.summary.line", {
              added: tally("added"),
              skipped: tally("duplicate"),
              failed: tally("failed"),
            })}
          </p>
          <ul className="rows">
            {results.map((r, i) => (
              <li key={i} className={`row ${r.status}`}>
                <span className="row-main">
                  <b>{r.name}</b>
                  <small>
                    {r.status === "added"
                      ? docs(t, r.documents)
                      : reasonText(t, r, mb)}
                    {r.size_bytes ? ` · ${size(r.size_bytes)}` : ""}
                  </small>
                </span>
                <span className={`chip ${r.status}`}>
                  {r.status === "added" && <Icon name="check" size={14} />}
                  {t(
                    r.status === "added"
                      ? "sources.result.added"
                      : r.status === "duplicate"
                        ? "sources.result.duplicate"
                        : "sources.result.failed",
                  )}
                </span>
              </li>
            ))}
          </ul>
        </div>
      )}

      <h3 className="h-xs">{t("sources.list.title")}</h3>
      {data && data.sources.length === 0 && (
        <p className="empty">{t("sources.empty")}</p>
      )}
      <ul className="rows">
        {(data?.sources ?? []).map((s) => (
          <li key={s.id} className="row">
            <span className="row-main">
              <b>{s.name}</b>
              <small>
                {t(
                  s.origin === "dataset"
                    ? "sources.origin.dataset"
                    : s.origin === "hearings"
                      ? "sources.origin.hearings"
                      : "sources.origin.upload",
                )}{" "}
                · {docs(t, s.documents)} · {size(s.size_bytes)}
              </small>
            </span>
          </li>
        ))}
      </ul>
    </div>
  );
}
