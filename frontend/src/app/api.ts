export interface StepState {
  id: string;
  status: string;
}

export interface Study {
  id: string;
  name: string;
  created_at: string;
  updated_at: string;
  read_only: boolean;
  run_count: number | null;
  next_step: string;
  done_count: number;
  steps: StepState[];
}

/** A failed request. The interface shows its own words, not the server's. */
export class ApiError extends Error {
  constructor(readonly status: number) {
    super(`HTTP ${status}`);
  }
}

async function call<T>(url: string, init?: RequestInit): Promise<T> {
  let res: Response;
  try {
    // A form upload sets its own boundary; only JSON bodies need a type.
    const headers: Record<string, string> =
      typeof init?.body === "string"
        ? { "Content-Type": "application/json" }
        : {};
    res = await fetch(url, { ...init, headers });
  } catch {
    throw new ApiError(0);
  }
  if (!res.ok) throw new ApiError(res.status);
  return (await res.json()) as T;
}

export const listStudies = () =>
  call<{ studies: Study[] }>("/api/studies").then((r) => r.studies);

export const createStudy = (name: string) =>
  call<Study>("/api/studies", {
    method: "POST",
    body: JSON.stringify({ name }),
  });

export const renameStudy = (id: string, name: string) =>
  call<Study>(`/api/studies/${encodeURIComponent(id)}`, {
    method: "PATCH",
    body: JSON.stringify({ name }),
  });

export const getStudy = (id: string) =>
  call<Study>(`/api/studies/${encodeURIComponent(id)}`);

export interface SourceRecord {
  id: string;
  name: string;
  origin: string;
  size_bytes: number;
  documents: number;
  added_at: string;
}

export interface SourcesSummary {
  sources: SourceRecord[];
  totals: { sources: number; documents: number; bytes: number };
  limits: { max_file_mb: number; types: string[] };
}

export interface AddResult {
  name: string;
  status: string;
  code: string;
  reason: string;
  size_bytes: number;
  documents: number;
}

export interface Dataset {
  dataset_id: string;
  title: string;
  description: string;
  license: string;
  document_count: number;
}

export const getSources = (id: string) =>
  call<SourcesSummary>(`/api/studies/${encodeURIComponent(id)}/sources`);

export const listDatasets = () => call<Dataset[]>("/api/datasets");

export const uploadSources = (id: string, files: File[]) => {
  const body = new FormData();
  files.forEach((f) => body.append("files", f, f.name));
  return call<{ results: AddResult[] }>(
    `/api/studies/${encodeURIComponent(id)}/sources/files`,
    { method: "POST", body },
  ).then((r) => r.results);
};

export const addDataset = (id: string, datasetId: string) =>
  call<{ results: AddResult[] }>(
    `/api/studies/${encodeURIComponent(id)}/sources/datasets`,
    { method: "POST", body: JSON.stringify({ dataset_id: datasetId }) },
  ).then((r) => r.results);

export interface Job {
  id: string;
  study_id: string;
  kind: string;
  status: string;
  progress: number | null;
  message_code: string;
  result: { hearings?: number; documents?: number } | null;
  error_code: string;
  error: string;
}

export interface ActiveJob extends Job {
  study_name: string;
}

const enc = encodeURIComponent;

export const startHearings = (id: string, query: string, count: number) =>
  call<Job>(`/api/studies/${enc(id)}/jobs/hearings`, {
    method: "POST",
    body: JSON.stringify({ query, count }),
  });

export const getJob = (id: string, jobId: string) =>
  call<Job>(`/api/studies/${enc(id)}/jobs/${enc(jobId)}`);

export const listJobs = (id: string) =>
  call<{ jobs: Job[] }>(`/api/studies/${enc(id)}/jobs`).then((r) => r.jobs);

export const cancelJob = (id: string, jobId: string) =>
  call<Job>(`/api/studies/${enc(id)}/jobs/${enc(jobId)}/cancel`, {
    method: "POST",
  });

export const activeJobs = () =>
  call<{ jobs: ActiveJob[] }>("/api/jobs/active").then((r) => r.jobs);
