// The JSON contract shared with the vanilla demo (agoraiq.demo_site).

export type Lang = "en" | "zh";

export interface Role {
  group: string;
  district?: string;
  session?: string;
}

export interface Quote {
  text: string;
  doc_id: string;
  start: number;
  end: number;
  role: Role;
}

export interface Run {
  baseline: number;
  treatment: number;
}

export interface Scenario {
  strategy: string;
  runs: Run[];
  why: Quote[];
}

export interface Payload {
  dataset: { id: string; kind: string; document_count: number };
  agreement: { percent_agreement: number; cohens_kappa: number };
  groups: { code_id: string; quotes: Quote[] }[];
  scenarios: Scenario[];
}

export interface DemoData {
  payload: Payload;
  copy: Record<Lang, Record<string, string>>;
}
