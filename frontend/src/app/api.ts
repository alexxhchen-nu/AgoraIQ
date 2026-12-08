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
    res = await fetch(url, {
      ...init,
      headers: { "Content-Type": "application/json" },
    });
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
