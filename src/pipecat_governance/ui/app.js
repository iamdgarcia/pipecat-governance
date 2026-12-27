/* Governance Console — vanilla JS over the REST API. No build step. */
"use strict";
const $ = (s, el = document) => el.querySelector(s);
const esc = (s) => (s ?? "").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
let state = { tab: "sessions", session: null };

function token() { return localStorage.getItem("gov_token") || ""; }

async function api(path, opts = {}) {
  opts.headers = Object.assign({ "Authorization": token() ? `Bearer ${token()}` : "" },
                               opts.headers || {});
  const r = await fetch(path, opts);
  if (r.status === 401 && !opts._retried) {
    const t = prompt("Console token:");
    if (t) { localStorage.setItem("gov_token", t); return api(path, {...opts, _retried: true}); }
  }
  if (r.status === 403) throw new Error("read-only token: this action needs the admin token");
  if (r.status === 204) return null;
  if (!r.ok) throw new Error((await r.text()).slice(0, 200));
  return r.json();
}

async function boot() {
  try {
    const cfg = await api("/api/config");
    $("#brand").textContent = cfg.name || "Governance Console";
    if (cfg.logo) { const img = document.createElement("img"); img.src = cfg.logo; $("#brand").before(img); }
    if (cfg.colors) for (const [k, v] of Object.entries(cfg.colors)) document.documentElement.style.setProperty(k, v);
  } catch (e) { /* branding optional */ }
  document.querySelectorAll("nav button").forEach(b =>
    b.addEventListener("click", () => { state.tab = b.dataset.tab; state.session = null; render(); }));
  render();
}

function tabsHTML() { return ""; }

async function render() {
  document.querySelectorAll("nav button").forEach(b => b.classList.toggle("active", b.dataset.tab === state.tab));
  const m = $("#main");
  if (state.tab === "sessions") return renderSessions(m);
  if (state.tab === "scenarios") return renderScenarios(m);
  if (state.tab === "runs") return renderRuns(m);
}

/* ---- sessions ---- */
async function renderSessions(m) {
  if (!state.session) {
    const rows = await api("/api/sessions");
    m.innerHTML = `<div class="panel"><h3>Sessions</h3>
      ${rows.length ? `<table><tr><th>Session</th><th>Persona</th><th>Started</th><th>Feedback</th><th></th></tr>
      ${rows.map(r => `<tr data-id="${esc(r.id)}"><td>${esc(r.id)}</td><td>${esc(r.persona || "—")}</td>
        <td>${new Date((r.started_at || 0) * 1000).toLocaleString()}</td>
        <td>${r.feedback_count ? `<span class="badge open">${r.feedback_count}</span>` : "—"}</td>
        <td><span class="badge ${r.status === "open" ? "open" : "closed"}">${esc(r.status)}</span></td></tr>`).join("")}
      </table>` : `<p class="muted">No sessions yet. Add <code>GovernanceObserver(url=".../ingest")</code> to your pipeline.</p>`}
    </div>`;
    m.querySelectorAll("tr[data-id]").forEach(tr =>
      tr.addEventListener("click", () => { state.session = tr.dataset.id; render(); }));
    return;
  }
  const s = await api(`/api/sessions/${state.session}`);
  const turns = s.events.filter(e => e.type === "user_turn" || e.type === "bot_turn");
  m.innerHTML = `<div class="panel">
    <button class="ghost" id="back">&larr; Sessions</button>
    <h3>${esc(s.id)}</h3>
    <p class="muted">persona: ${esc(s.persona || "—")} · label: ${esc(s.label || "—")} · ${esc(s.status)}</p>
    <div id="transcript">${turns.map(e => `
      <div class="turn ${e.type === "user_turn" ? "user" : "bot"}" data-idx="${e.idx}">
        <div class="who">${e.type === "user_turn" ? "user" : "bot"} · #${e.idx}</div>${esc(e.text)}</div>`).join("")}
    </div></div>
    <div class="panel"><h3>Feedback</h3>
      <div class="row"><select id="f-idx"><option value="">session</option>
        ${turns.map(e => `<option value="${e.idx}">turn #${e.idx} (${e.type === "user_turn" ? "user" : "bot"})</option>`).join("")}</select>
      <input id="f-tag" placeholder="tag (e.g. wrong-policy, tone, missed-upsell)"></div>
      <p><textarea id="f-comment" rows="2" placeholder="what should have happened instead?"></textarea></p>
      <div class="row"><input id="f-reviewer" placeholder="reviewer (optional)"><button class="act" id="f-save">Save feedback</button></div>
      ${s.feedback.length ? `<table>${s.feedback.map(f => `<tr><td>#${f.turn_idx ?? "session"}</td><td><span class="badge open">${esc(f.tag)}</span></td><td>${esc(f.comment)}</td></tr>`).join("")}</table>` : ""}
    </div>
    <div class="panel"><h3>Promote to scenario</h3>
      <p class="muted">Turns this feedback into a versionable evaluation scenario (YAML).</p>
      <div class="row"><input id="p-id" placeholder="scenario-id (kebab-case)"><input id="p-title" placeholder="title"></div>
      <p><textarea id="p-turns" rows="3" placeholder="user turns, one per line (defaults to this session's user turns)"></textarea></p>
      <div class="row"><textarea id="p-asserts" rows="3" placeholder='assertions JSON list, e.g. [{"kind":"contains","target":"refund","rationale":"policy"}]'></textarea>
      <button class="act" id="p-save">Create scenario</button></div>
    </div>`;
  $("#back").addEventListener("click", () => { state.session = null; render(); });
  $("#f-save").addEventListener("click", async () => {
    await api(`/api/sessions/${s.id}/feedback`, { method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ turn_idx: $("#f-idx").value === "" ? null : Number($("#f-idx").value),
        tag: $("#f-tag").value, comment: $("#f-comment").value, reviewer: $("#f-reviewer").value }) });
    render();
  });
  $("#p-save").addEventListener("click", async () => {
    const userTurns = ($("#p-turns").value.trim() || turns.filter(t => t.type === "user_turn").map(t => t.text).join("\n"))
      .split("\n").map(x => x.trim()).filter(Boolean);
    let asserts;
    try { asserts = JSON.parse($("#p-asserts").value || "[]"); }
    catch (e) { alert("assertions must be a JSON list"); return; }
    const yaml = { id: $("#p-id").value, title: $("#p-title").value, persona: s.persona || "reviewed session",
      user_turns: userTurns, assertions: asserts, source: s.id };
    await api("/api/scenarios", { method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ ...yaml, source_session: s.id }) });
    state.tab = "scenarios"; state.session = null; render();
  });
  // highlight turns referenced by feedback
  s.feedback.forEach(f => { if (f.turn_idx != null) { const el = $(`[data-idx="${f.turn_idx}"]`); if (el) el.classList.add("flash"); } });
}

/* ---- scenarios ---- */
async function renderScenarios(m) {
  const rows = await api("/api/scenarios");
  m.innerHTML = `<div class="panel"><h3>Scenarios</h3>
    ${rows.length ? `<table><tr><th>ID</th><th>Title</th><th>Persona</th><th>Source</th><th>Created</th></tr>
    ${rows.map(r => `<tr><td>${esc(r.id)}</td><td>${esc(r.title)}</td><td>${esc(r.persona)}</td>
      <td class="muted">${esc(r.source_session || "—")}</td><td class="muted">${new Date(r.ts * 1000).toLocaleDateString()}</td></tr>`).join("")}
    </table>` : `<p class="muted">None yet — review a session and promote feedback into a scenario.</p>`}
    <details><summary>Add scenario (YAML / JSON)</summary>
      <p><textarea id="s-yaml" rows="10" placeholder='{"id":"...","title":"...","persona":"...","user_turns":[...],"assertions":[...]}'></textarea></p>
      <button class="act" id="s-save">Save scenario</button></details>
  </div>`;
  $("#s-save").addEventListener("click", async () => {
    await api("/api/scenarios", { method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ yaml: $("#s-yaml").value }) });
    render();
  });
}

/* ---- runs ---- */
async function renderRuns(m) {
  m.innerHTML = `<div class="panel"><h3>Launch a run</h3>
    <p class="muted">A run evaluates scenarios through the adapter configured in the agent project
    (<code>python -m pipecat_governance.eval --server ...</code> pulls it).</p>
    <div class="row"><input id="r-label" placeholder="label (bot/prompt version, e.g. v4)"></div>
    <p id="r-pick">loading scenarios…</p>
    <button class="act" id="r-go">Queue run</button></div>
    <div class="panel" id="r-report"><h3>Report</h3><p class="muted">open a run to see its scorecards</p></div>`;
  const rows = await api("/api/scenarios");
  $("#r-pick").innerHTML = rows.map(r =>
    `<label><input type="checkbox" class="r-sc" value="${esc(r.id)}" checked> ${esc(r.id)} — ${esc(r.title)}</label><br>`).join("");
  $("#r-go").addEventListener("click", async () => {
    const ids = [...document.querySelectorAll(".r-sc:checked")].map(x => x.value);
    if (!ids.length) return alert("pick at least one scenario");
    const res = await api("/api/runs", { method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ scenario_ids: ids, label: $("#r-label").value }) });
    alert(`run ${res.id} queued — the agent project runner will pick it up`);
    state.run = res.id; loadReport();
  });
  if (state.run) loadReport();
  async function loadReport() {
    const rep = await api(`/api/runs/${state.run}`);
    const d = rep.diff || {};
    $("#r-report").innerHTML = `<h3>Report ${esc(state.run)}</h3>
      <div class="kv">
        <b>gate</b><span>${d.gate_passed === undefined ? "pending" : (d.gate_passed ? '<span class="badge ok">PASSED</span>' : '<span class="badge bad">FAILED</span>')}</span>
        <b>regressions</b><span>${(d.regressions || []).join(", ") || "—"}</span>
        <b>fixed</b><span>${(d.fixed || []).join(", ") || "—"}</span>
        <b>new</b><span>${(d.new || []).join(", ") || "—"}</span>
        <b>still failing</b><span>${(d.still_failing || []).join(", ") || "—"}</span></div>
      ${rep.scorecards.map(c => `<p><b>${esc(c.scenario_id)}</b>
        ${c.passed ? '<span class="badge ok">pass</span>' : '<span class="badge bad">fail</span>'}</p>`).join("")}
      <p class="muted">refresh to update once the runner finishes</p>`;
  }
}

boot();
