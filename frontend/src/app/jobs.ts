import { useEffect, useState } from "react";
import { activeJobs, type ActiveJob, type Job } from "./api";
import type { Key } from "./prefs";

type T = (key: Key, vars?: Record<string, string | number>) => string;

export const isActive = (j: Pick<Job, "status">) =>
  j.status === "queued" || j.status === "running";

const MESSAGE = {
  searching: "jobs.msg.searching",
  fetching: "jobs.msg.fetching",
  saving: "jobs.msg.saving",
} as const satisfies Record<string, Key>;

const ERROR = {
  no_results: "jobs.err.no_results",
  no_text: "jobs.err.no_text",
  duplicate: "jobs.err.duplicate",
  unknown: "jobs.err.unknown",
  interrupted: "jobs.err.interrupted",
} as const satisfies Record<string, Key>;

export function jobMessage(t: T, j: Job): string {
  const k = j.message_code as keyof typeof MESSAGE;
  return k in MESSAGE ? t(MESSAGE[k]) : "";
}

export function jobError(t: T, j: Job): string {
  const k = j.error_code as keyof typeof ERROR;
  return t(k in ERROR ? ERROR[k] : "jobs.err.unknown");
}

export const percent = (j: Job) => Math.round((j.progress ?? 0) * 100);

/** Jobs running anywhere. Polls quickly while something runs. */
export function useActiveJobs(): ActiveJob[] {
  const [jobs, setJobs] = useState<ActiveJob[]>([]);
  useEffect(() => {
    let live = true;
    let timer = 0;
    const tick = async () => {
      let next: ActiveJob[] = [];
      try {
        next = await activeJobs();
      } catch {
        next = [];
      }
      if (!live) return;
      setJobs((prev) =>
        JSON.stringify(prev) === JSON.stringify(next) ? prev : next,
      );
      timer = window.setTimeout(tick, next.length ? 1000 : 4000);
    };
    void tick();
    return () => {
      live = false;
      window.clearTimeout(timer);
    };
  }, []);
  return jobs;
}
