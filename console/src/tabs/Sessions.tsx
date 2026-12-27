import { useCallback, useEffect, useState } from "react";

import { ConversationMessageItem } from "@/components/pipecat/conversation-message";
import { SessionInfoView } from "@/components/pipecat/session-info";

import {
  api,
  type Feedback,
  type SessionDetail,
  type SessionSummary,
  type TurnEvent,
} from "../api";
import { ASSERTIONS_TEMPLATE, Badge, Btn, Field, Panel, fmtTs, inputCls, slug } from "../ui";

export function SessionsTab() {
  const [sessions, setSessions] = useState<SessionSummary[]>([]);
  const [sel, setSel] = useState<string | null>(null);
  const [err, setErr] = useState("");

  const load = useCallback(() => {
    api<SessionSummary[]>("/api/sessions")
      .then(setSessions)
      .catch((e) => setErr(String(e)));
  }, []);
  useEffect(load, [load]);

  return (
    <div className="grid items-start gap-4 lg:grid-cols-[320px_1fr]">
      <Panel
        title={`Sessions (${sessions.length})`}
        right={
          <Btn kind="ghost" onClick={load}>
            Refresh
          </Btn>
        }
      >
        {err && <p className="text-sm text-bad">{err}</p>}
        <ul className="divide-y divide-line">
          {sessions.map((s) => (
            <li key={s.id}>
              <button
                onClick={() => setSel(s.id)}
                className={`w-full cursor-pointer px-1 py-2 text-left hover:bg-bg ${
                  sel === s.id ? "font-semibold" : ""
                }`}
              >
                <span className="flex items-center justify-between gap-2 text-sm">
                  <span className="truncate">{s.label || s.id}</span>
                  <Badge tone={s.status === "open" ? "warn" : "muted"}>{s.status}</Badge>
                </span>
                <span className="block text-xs text-muted-ink">
                  {s.persona || s.bot_id || "no persona"} · {fmtTs(s.started_at)} ·{" "}
                  {s.feedback_count} feedback
                </span>
              </button>
            </li>
          ))}
          {!sessions.length && !err && (
            <li className="py-4 text-sm text-muted-ink">
              No sessions yet. Point a GovernanceObserver at this server.
            </li>
          )}
        </ul>
      </Panel>

      {sel ? (
        <SessionPanel sid={sel} key={sel} />
      ) : (
        <Panel>
          <p className="text-sm text-muted-ink">Select a session to review its transcript.</p>
        </Panel>
      )}
    </div>
  );
}

function SessionPanel({ sid }: { sid: string }) {
  const [s, setS] = useState<SessionDetail | null>(null);
  const [err, setErr] = useState("");
  const [selTurn, setSelTurn] = useState<number | null>(null);

  const load = useCallback(() => {
    api<SessionDetail>(`/api/sessions/${encodeURIComponent(sid)}`)
      .then(setS)
      .catch((e) => setErr(String(e)));
  }, [sid]);
  useEffect(load, [load]);

  if (err)
    return (
      <Panel title={sid}>
        <p className="text-sm text-bad">{err}</p>
      </Panel>
    );
  if (!s)
    return (
      <Panel title={sid}>
        <p className="text-sm text-muted-ink">Loading…</p>
      </Panel>
    );

  const turns = s.events
    .filter((e) => e.type === "user_turn" || e.type === "bot_turn")
    .slice()
    .sort((a, b) => (a.idx ?? 0) - (b.idx ?? 0));

  return (
    <div className="space-y-4">
      <Panel
        title={s.label || s.id}
        right={
          <Btn kind="ghost" onClick={load}>
            Refresh
          </Btn>
        }
      >
        <p className="text-xs text-muted-ink">
          {s.id} · {s.persona || "no persona"} · {fmtTs(s.started_at)} → {fmtTs(s.ended_at)}
        </p>
        <SessionInfoView
          className="mt-2"
          sessionId={s.id}
          noTransportType
          noParticipantId
          noRTVIVersion
        />
        <div className="mt-3 space-y-3">
          {turns.map((t, i) => {
            const idx = t.idx ?? i;
            return (
              <div
                key={i}
                onClick={() => setSelTurn(idx)}
                className={`cursor-pointer rounded-lg px-2 py-1 ${
                  t.type === "user_turn" ? "mr-auto max-w-[75%]" : "ml-auto max-w-[75%]"
                } ${selTurn === idx ? "outline-2 outline-warn" : ""}`}
              >
                <ConversationMessageItem
                  message={{
                    role: t.type === "user_turn" ? "user" : "assistant",
                    parts: [{ text: t.text, final: true, createdAt: new Date(t.ts * 1000).toISOString() }],
                    createdAt: new Date(t.ts * 1000).toISOString(),
                  }}
                  assistantLabel="bot"
                />
              </div>
            );
          })}
          {!turns.length && <p className="text-sm text-muted-ink">No turns recorded.</p>}
        </div>
        <p className="mt-2 text-[11px] text-muted-ink">
          Click a turn to select it for feedback.
        </p>
      </Panel>

      <Panel title={`Feedback (${s.feedback.length})`}>
        <FeedbackList feedback={s.feedback} />
        <FeedbackForm sid={sid} turns={turns} selTurn={selTurn} setSelTurn={setSelTurn} onDone={load} />
      </Panel>

      <PromotePanel s={s} />
    </div>
  );
}

function FeedbackList({ feedback }: { feedback: Feedback[] }) {
  if (!feedback.length) return <p className="mb-3 text-sm text-muted-ink">No feedback yet.</p>;
  return (
    <ul className="mb-3 space-y-1.5">
      {feedback.map((f) => (
        <li key={f.id} className="rounded-md border border-line px-2.5 py-1.5 text-sm">
          <span className="flex items-center gap-2">
            {f.tag && <Badge tone={f.tag === "good" ? "ok" : "bad"}>{f.tag}</Badge>}
            <span className="text-xs text-muted-ink">
              {f.turn_idx != null ? `turn ${f.turn_idx}` : "session"} · {f.reviewer || "anon"} ·{" "}
              {fmtTs(f.ts)}
            </span>
          </span>
          {f.comment && <span className="mt-0.5 block">{f.comment}</span>}
        </li>
      ))}
    </ul>
  );
}

function FeedbackForm({
  sid,
  turns,
  selTurn,
  setSelTurn,
  onDone,
}: {
  sid: string;
  turns: TurnEvent[];
  selTurn: number | null;
  setSelTurn: (n: number | null) => void;
  onDone: () => void;
}) {
  const [tag, setTag] = useState("");
  const [comment, setComment] = useState("");
  const [reviewer, setReviewer] = useState("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");

  const idxs = [...new Set(turns.map((t) => t.idx).filter((x): x is number => x != null))].sort(
    (a, b) => a - b,
  );

  const submit = async () => {
    setBusy(true);
    setErr("");
    try {
      await api(`/api/sessions/${encodeURIComponent(sid)}/feedback`, {
        method: "POST",
        body: JSON.stringify({
          turn_idx: selTurn,
          tag: tag.trim(),
          comment: comment.trim(),
          reviewer: reviewer.trim(),
        }),
      });
      setTag("");
      setComment("");
      onDone();
    } catch (e) {
      setErr(String(e));
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-2 border-t border-line pt-3">
      <div className="grid gap-2 sm:grid-cols-3">
        <Field label="Turn">
          <select
            className={inputCls}
            value={selTurn == null ? "" : String(selTurn)}
            onChange={(e) => setSelTurn(e.target.value === "" ? null : Number(e.target.value))}
          >
            <option value="">whole session</option>
            {idxs.map((i) => (
              <option key={i} value={i}>
                turn {i}
              </option>
            ))}
          </select>
        </Field>
        <Field label="Tag">
          <input
            className={inputCls}
            list="feedback-tags"
            value={tag}
            onChange={(e) => setTag(e.target.value)}
            placeholder="good / policy-violation / …"
          />
          <datalist id="feedback-tags">
            <option value="good" />
            <option value="policy-violation" />
            <option value="hallucination" />
          </datalist>
        </Field>
        <Field label="Reviewer">
          <input className={inputCls} value={reviewer} onChange={(e) => setReviewer(e.target.value)} />
        </Field>
      </div>
      <Field label="Comment">
        <textarea
          className={inputCls}
          rows={2}
          value={comment}
          onChange={(e) => setComment(e.target.value)}
        />
      </Field>
      {err && <p className="text-sm text-bad">{err}</p>}
      <Btn onClick={submit} disabled={busy}>
        {busy ? "Saving…" : "Add feedback"}
      </Btn>
    </div>
  );
}

function PromotePanel({ s }: { s: SessionDetail }) {
  const userTurns = s.events
    .filter((e) => e.type === "user_turn")
    .slice()
    .sort((a, b) => (a.idx ?? 0) - (b.idx ?? 0));

  const [open, setOpen] = useState(false);
  const [f, setF] = useState({
    id: slug(s.label || s.id),
    title: s.label || s.id,
    persona: s.persona || "",
    turns: userTurns.map((t) => t.text).join("\n"),
    assertions: ASSERTIONS_TEMPLATE,
    createdBy: "",
  });
  const [msg, setMsg] = useState("");
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);

  const set = (k: keyof typeof f) => (e: { target: { value: string } }) =>
    setF({ ...f, [k]: e.target.value });

  const submit = async () => {
    setBusy(true);
    setErr("");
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
          source_session: s.id,
          created_by: f.createdBy.trim(),
        }),
      });
      setMsg(`Scenario "${f.id.trim()}" created. See the Scenarios tab.`);
    } catch (e) {
      setErr(String(e));
    } finally {
      setBusy(false);
    }
  };

  return (
    <Panel
      title="Promote to scenario"
      right={
        <Btn kind="ghost" onClick={() => setOpen(!open)}>
          {open ? "Hide" : "Open form"}
        </Btn>
      }
    >
      {!open ? (
        <p className="text-sm text-muted-ink">
          Turn this session into a reusable evaluation scenario (versionable YAML on the server).
        </p>
      ) : (
        <div className="space-y-2">
          <div className="grid gap-2 sm:grid-cols-3">
            <Field label="Scenario id">
              <input className={inputCls} value={f.id} onChange={set("id")} />
            </Field>
            <Field label="Title">
              <input className={inputCls} value={f.title} onChange={set("title")} />
            </Field>
            <Field label="Persona">
              <input className={inputCls} value={f.persona} onChange={set("persona")} />
            </Field>
          </div>
          <Field label="User turns (one per line)">
            <textarea className={inputCls} rows={4} value={f.turns} onChange={set("turns")} />
          </Field>
          <Field label='Assertions (JSON array: kind contains|not_contains|regex, target, scope "session"|turn index, rationale)'>
            <textarea className={inputCls} rows={4} value={f.assertions} onChange={set("assertions")} />
          </Field>
          <Field label="Created by (optional)">
            <input className={inputCls} value={f.createdBy} onChange={set("createdBy")} />
          </Field>
          {msg && <p className="text-sm text-ok">{msg}</p>}
          {err && <p className="text-sm text-bad">{err}</p>}
          <Btn onClick={submit} disabled={busy || !f.id.trim()}>
            {busy ? "Creating…" : "Create scenario"}
          </Btn>
          <p className="text-[11px] text-muted-ink">Source session recorded: {s.id}</p>
        </div>
      )}
    </Panel>
  );
}
