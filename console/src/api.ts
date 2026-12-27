/* REST client for the governance server. All fetches go through api():
   it attaches the Bearer token (localStorage) and, on 401, asks for the
   token once, saves it and retries. Paths are relative so dev/preview
   proxy them to :8000 and the served build is same-origin. */

export interface Branding {
  name?: string;
  logo?: string;
  locale?: string;
  colors?: Record<string, string>;
}

export interface SessionSummary {
  id: string;
  bot_id: string;
  persona: string;
  label: string;
  started_at: number;
  ended_at: number | null;
  status: string;
  feedback_count: number;
}

export interface TurnEvent {
  session_id: string;
  type: string;
  idx: number | null;
  text: string;
  meta: string;
  ts: number;
}

export interface Feedback {
  id: number;
  session_id: string;
  turn_idx: number | null;
  tag: string;
  comment: string;
  reviewer: string;
  ts: number;
}

export interface SessionDetail extends SessionSummary {
  events: TurnEvent[];
  feedback: Feedback[];
}

export interface ScenarioRow {
  id: string;
  title: string;
  persona: string;
  yaml: string;
  source_session: string;
  created_by: string;
  ts: number;
}

export interface RunRow {
  id: string;
  scenario_ids: string[];
  label: string;
  status: string;
  created_at: number;
  started_at: number | null;
  finished_at: number | null;
}

export interface AssertionResult {
  kind: string;
  target: string;
  scope: string;
  passed: boolean;
  rationale: string;
}

export interface Scorecard {
  scenario_id: string;
  label: string;
  passed: boolean;
  results: AssertionResult[];
  turns: number;
  ts: number;
}

export interface RegressionDiff {
  regressions: string[];
  fixed: string[];
  still_failing: string[];
  new: string[];
  gate_passed: boolean;
}

export interface RunReport {
  run: RunRow | null;
  scorecards: Scorecard[];
  diff: RegressionDiff | null;
}

const TOKEN_KEY = "gov_token";

export const getToken = (): string => localStorage.getItem(TOKEN_KEY) || "";

export function clearToken(): void {
  localStorage.removeItem(TOKEN_KEY);
}

export async function api<T>(path: string, opts: RequestInit = {}, retried = false): Promise<T> {
  const headers: Record<string, string> = { ...(opts.headers as Record<string, string>) };
  const tok = getToken();
  if (tok) headers["Authorization"] = `Bearer ${tok}`;
  if (opts.body && !headers["Content-Type"]) headers["Content-Type"] = "application/json";
  const res = await fetch(path, { ...opts, headers });
  if (res.status === 401 && !retried) {
    const t = window.prompt("Console token (stored in this browser):");
    if (t !== null) {
      localStorage.setItem(TOKEN_KEY, t);
      return api<T>(path, opts, true);
    }
  }
  if (res.status === 204) return undefined as T;
  if (!res.ok) {
    if (res.status === 403) throw new Error("403 read-only token: this action needs the admin token");
    throw new Error(`${res.status} ${(await res.text()).slice(0, 200)}`);
  }
  return (await res.json()) as T;
}
