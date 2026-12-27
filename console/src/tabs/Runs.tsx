import { useCallback, useEffect, useState } from "react";
import { api, type RunReport, type RunRow, type ScenarioRow } from "../api";
import { Badge, Btn, Field, Panel, fmtTs, inputCls } from "../ui";

/* Run ids live in localStorage: the API has no "list runs" endpoint (only
   POST /api/runs and GET /api/runs/{id}), so the console keeps the ids of
   runs it launched (or was told about) in this browser. */
const RUNS_KEY = "gov_run_ids";

function loadRunIds(): string[] {
  try {
    const v: unknown = JSON.parse(localStorage.getItem(RUNS_KEY) || "[]");
    return Array.isArray(v) ? v.filter((x): x is string => typeof x === "string") : [];
  } catch {
    return [];
  }
}

export function RunsTab() {
  const [scenarios, setScenarios] = useState<ScenarioRow[]>([]);
  const [label, setLabel] = useState("");
  const [checked, setChecked] = useState<Set<string>>(new Set());
  const [runIds, setRunIds] = useState<string[]>(loadRunIds);
  const [sel, setSel] = useState<string | null>(null);
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    api<ScenarioRow[]>("/api/scenarios")
      .then(setScenarios)
      .catch((e) => setErr(String(e)));
  }, []);

  const toggle = (id: string) => {
    const next = new Set(checked);
    if (next.has(id)) next.delete(id);
    else next.add(id);
    setChecked(next);
  };

  const launch = async () => {
    setBusy(true);
    setErr("");
    try {
      const { id } = await api<{ id: string }>("/api/runs", {
        method: "POST",
        body: JSON.stringify({ scenario_ids: [...checked], label: label.trim() }),
      });
      const ids = [id, ...runIds.filter((r) => r !== id)];
      setRunIds(ids);
      localStorage.setItem(RUNS_KEY, JSON.stringify(ids));
      setSel(id);
      setChecked(new Set());
      setLabel("");
    } catch (e) {
      setErr(String(e));
    } finally {
      setBusy(false);
    }
  };

  const titles: Record<string, string> = {};
  for (const s of scenarios) titles[s.id] = s.title;

  return (
    <div className="grid items-start gap-4 lg:grid-cols-[360px_1fr]">
      <div className="space-y-4">
        <Panel title="Launch run">
          {err && <p className="mb-2 text-sm text-bad">{err}</p>}
          <Field label="Label (bot version / prompt tag under test)">
            <input
              className={inputCls}
              value={label}
              onChange={(e) => setLabel(e.target.value)}
              placeholder="bot-v2.3"
            />
          </Field>
          <div className="mt-3">
            <span className="mb-1 block text-xs font-medium text-muted-ink">Scenarios</span>
            <ul className="space-y-1">
              {scenarios.map((s) => (
                <li key={s.id}>
                  <label className="flex cursor-pointer items-center gap-2 text-sm">
                    <input
                      type="checkbox"
                      checked={checked.has(s.id)}
                      onChange={() => toggle(s.id)}
                    />
                    <span className="truncate">{s.id}</span>
                    <span className="truncate text-xs text-muted-ink">{s.title}</span>
                  </label>
                </li>
              ))}
              {!scenarios.length && (
                <li className="text-sm text-muted-ink">
                  No scenarios yet — create or promote one first.
                </li>
              )}
            </ul>
          </div>
          <div className="mt-3">
            <Btn onClick={launch} disabled={busy || !checked.size}>
              {busy ? "Launching…" : `Launch run (${checked.size})`}
            </Btn>
          </div>
        </Panel>

        <Panel title={`Runs (${runIds.length})`}>
          <ul className="divide-y divide-line">
            {runIds.map((rid) => (
              <li key={rid}>
                <button
                  onClick={() => setSel(rid)}
                  className={`w-full cursor-pointer px-1 py-1.5 text-left text-sm hover:bg-bg ${
                    sel === rid ? "font-semibold" : ""
                  }`}
                >
                  {rid}
                </button>
              </li>
            ))}
            {!runIds.length && (
              <li className="py-3 text-sm text-muted-ink">
                No runs in this browser yet. Launch one above.
              </li>
            )}
          </ul>
        </Panel>
      </div>

      {sel ? (
        <RunPanel rid={sel} key={sel} titles={titles} />
      ) : (
        <Panel>
          <p className="text-sm text-muted-ink">
            Select a run to read its scorecard report and release gate.
          </p>
        </Panel>
      )}
    </div>
  );
}

function RunPanel({ rid, titles }: { rid: string; titles: Record<string, string> }) {
  const [rep, setRep] = useState<RunReport | null>(null);
  const [err, setErr] = useState("");

  const load = useCallback(() => {
    api<RunReport>(`/api/runs/${encodeURIComponent(rid)}`)
      .then(setRep)
      .catch((e) => setErr(String(e)));
  }, [rid]);
  useEffect(load, [load]);

  // A runner executes queued runs (claims GET /api/runs/next, posts
  // scorecards); poll while this run is still in flight.
  const status = rep?.run?.status;
  useEffect(() => {
    if (!status || status === "done") return;
    const t = setInterval(load, 5000);
    return () => clearInterval(t);
  }, [status, load]);

  if (err)
    return (
      <Panel title={rid}>
        <p className="text-sm text-bad">{err}</p>
      </Panel>
    );
  if (!rep)
    return (
      <Panel title={rid}>
        <p className="text-sm text-muted-ink">Loading…</p>
      </Panel>
    );

  const run: RunRow | null = rep.run;
  const diff = rep.diff;

  return (
    <div className="space-y-4">
      <Panel
        title={run ? `Run ${run.id}${run.label ? ` — ${run.label}` : ""}` : rid}
        right={
          <Btn kind="ghost" onClick={load}>
            Refresh
          </Btn>
        }
      >
        {run && (
          <p className="text-xs text-muted-ink">
            status <Badge tone={run.status === "done" ? "ok" : "warn"}>{run.status}</Badge> ·
            created {fmtTs(run.created_at)}
            {run.finished_at ? ` · finished ${fmtTs(run.finished_at)}` : ""} ·{" "}
            {run.scenario_ids.length} scenarios
          </p>
        )}
        <div className="mt-3">
          {diff ? (
            <div
              className={`rounded-md px-3 py-2 text-sm font-medium ${
                diff.gate_passed ? "bg-ok/10 text-ok" : "bg-bad/10 text-bad"
              }`}
            >
              {diff.gate_passed
                ? "Gate PASSED — no regressions"
                : `Gate FAILED — ${diff.regressions.length} regression${diff.regressions.length === 1 ? "" : "s"}`}
            </div>
          ) : (
            <p className="text-sm text-muted-ink">
              No scorecards yet — the runner claims queued runs via /api/runs/next and posts
              results. Polling every 5s.
            </p>
          )}
        </div>
        {diff && (
          <div className="mt-3 flex flex-wrap gap-2 text-xs">
            {diff.regressions.length > 0 && (
              <span className="rounded-full bg-bad/10 px-2 py-0.5 font-medium text-bad">
                regressions: {diff.regressions.join(", ")}
              </span>
            )}
            {diff.fixed.length > 0 && (
              <span className="rounded-full bg-ok/10 px-2 py-0.5 font-medium text-ok">
                fixed: {diff.fixed.join(", ")}
              </span>
            )}
            {diff.new.length > 0 && (
              <span className="rounded-full bg-brand/10 px-2 py-0.5 font-medium text-brand">
                new: {diff.new.join(", ")}
              </span>
            )}
            {diff.still_failing.length > 0 && (
              <span className="rounded-full bg-warn/10 px-2 py-0.5 font-medium text-warn">
                still failing: {diff.still_failing.join(", ")}
              </span>
            )}
          </div>
        )}
      </Panel>

      {rep.scorecards.map((c) => (
        <Panel
          key={c.scenario_id}
          title={
            <span>
              {titles[c.scenario_id] || c.scenario_id}{" "}
              <span className="font-normal text-muted-ink">
                ({c.scenario_id}
                {c.label ? ` · ${c.label}` : ""} · {c.turns} turns)
              </span>
            </span>
          }
          right={<Badge tone={c.passed ? "ok" : "bad"}>{c.passed ? "pass" : "fail"}</Badge>}
        >
          <table className="w-full text-xs">
            <thead>
              <tr className="text-left text-muted-ink">
                <th className="py-1 pr-2 font-medium">result</th>
                <th className="py-1 pr-2 font-medium">kind</th>
                <th className="py-1 pr-2 font-medium">target</th>
                <th className="py-1 pr-2 font-medium">scope</th>
                <th className="py-1 font-medium">rationale</th>
              </tr>
            </thead>
            <tbody>
              {c.results.map((r, i) => (
                <tr key={i} className="border-t border-line align-top">
                  <td className="py-1 pr-2">
                    <Badge tone={r.passed ? "ok" : "bad"}>{r.passed ? "pass" : "fail"}</Badge>
                  </td>
                  <td className="py-1 pr-2">{r.kind}</td>
                  <td className="py-1 pr-2 font-mono">{r.target}</td>
                  <td className="py-1 pr-2">{r.scope}</td>
                  <td className="py-1 text-muted-ink">{r.rationale}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </Panel>
      ))}
    </div>
  );
}
