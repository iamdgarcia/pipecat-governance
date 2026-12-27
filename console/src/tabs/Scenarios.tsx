import { useCallback, useEffect, useState } from "react";
import { api, type ScenarioRow } from "../api";
import { ASSERTIONS_TEMPLATE, Btn, Field, Panel, fmtTs, inputCls } from "../ui";

export function ScenariosTab() {
  const [rows, setRows] = useState<ScenarioRow[]>([]);
  const [err, setErr] = useState("");
  const [f, setF] = useState({
    id: "",
    title: "",
    persona: "",
    turns: "",
    assertions: ASSERTIONS_TEMPLATE,
    sourceSession: "",
    createdBy: "",
  });
  const [msg, setMsg] = useState("");
  const [formErr, setFormErr] = useState("");
  const [busy, setBusy] = useState(false);

  const load = useCallback(() => {
    api<ScenarioRow[]>("/api/scenarios")
      .then(setRows)
      .catch((e) => setErr(String(e)));
  }, []);
  useEffect(load, [load]);

  const set = (k: keyof typeof f) => (e: { target: { value: string } }) =>
    setF({ ...f, [k]: e.target.value });

  const submit = async () => {
    setBusy(true);
    setFormErr("");
    setMsg("");
    try {
      const assertions: unknown = JSON.parse(f.assertions);
      if (!Array.isArray(assertions)) throw new Error("assertions must be a JSON array");
      await api("/api/scenarios", {
        method: "POST",
        body: JSON.stringify({
          id: f.id.trim(),
          title: f.title.trim(),
          persona: f.persona.trim(),
          user_turns: f.turns.split("\n").map((l) => l.trim()).filter(Boolean),
          assertions,
          source_session: f.sourceSession.trim(),
          created_by: f.createdBy.trim(),
        }),
      });
      setMsg(`Scenario "${f.id.trim()}" created.`);
      setF({ id: "", title: "", persona: "", turns: "", assertions: ASSERTIONS_TEMPLATE, sourceSession: "", createdBy: "" });
      load();
    } catch (e) {
      setFormErr(String(e));
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-4">
      <Panel
        title={`Scenarios (${rows.length})`}
        right={
          <Btn kind="ghost" onClick={load}>
            Refresh
          </Btn>
        }
      >
        {err && <p className="text-sm text-bad">{err}</p>}
        <ul className="divide-y divide-line">
          {rows.map((r) => (
            <li key={r.id} className="py-2">
              <details>
                <summary className="cursor-pointer text-sm">
                  <span className="font-medium">{r.id}</span> — {r.title}{" "}
                  <span className="text-xs text-muted-ink">
                    {r.persona} · {fmtTs(r.ts)}
                    {r.source_session ? ` · from session ${r.source_session}` : ""}
                    {r.created_by ? ` · by ${r.created_by}` : ""}
                  </span>
                </summary>
                <pre className="mt-2 overflow-auto rounded-md bg-bg p-2.5 text-xs">{r.yaml}</pre>
              </details>
            </li>
          ))}
          {!rows.length && !err && (
            <li className="py-4 text-sm text-muted-ink">
              No scenarios yet. Create one below or promote a reviewed session.
            </li>
          )}
        </ul>
      </Panel>

      <Panel title="New scenario">
        <div className="space-y-2">
          <div className="grid gap-2 sm:grid-cols-3">
            <Field label="Scenario id">
              <input className={inputCls} value={f.id} onChange={set("id")} placeholder="refund-policy" />
            </Field>
            <Field label="Title">
              <input className={inputCls} value={f.title} onChange={set("title")} />
            </Field>
            <Field label="Persona">
              <input className={inputCls} value={f.persona} onChange={set("persona")} />
            </Field>
          </div>
          <Field label="User turns (one per line)">
            <textarea className={inputCls} rows={3} value={f.turns} onChange={set("turns")} />
          </Field>
          <Field label='Assertions (JSON array: kind contains|not_contains|regex, target, scope "session"|turn index, rationale)'>
            <textarea className={inputCls} rows={4} value={f.assertions} onChange={set("assertions")} />
          </Field>
          <div className="grid gap-2 sm:grid-cols-2">
            <Field label="Source session (optional provenance)">
              <input className={inputCls} value={f.sourceSession} onChange={set("sourceSession")} />
            </Field>
            <Field label="Created by (optional)">
              <input className={inputCls} value={f.createdBy} onChange={set("createdBy")} />
            </Field>
          </div>
          {msg && <p className="text-sm text-ok">{msg}</p>}
          {formErr && <p className="text-sm text-bad">{formErr}</p>}
          <Btn onClick={submit} disabled={busy || !f.id.trim()}>
            {busy ? "Creating…" : "Create scenario"}
          </Btn>
        </div>
      </Panel>

      <p className="text-xs text-muted-ink">
        Scenarios are stored as YAML on the server and are the versionable business artifact
        reviewed in git.
      </p>
    </div>
  );
}
