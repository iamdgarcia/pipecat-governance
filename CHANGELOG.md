# Changelog

## Unreleased

- Token auth for white-label deployments: `auth.token` (admin) and
  `auth.readonly_token` (viewer) in `governance.yaml`; bearer checks on every
  API route and `/ingest`; UI prompts and remembers the token; observer and
  eval CLI accept the token. Auth disabled when no tokens configured.

## 0.3.0 (2026-12-27)

The loop runs end-to-end against real pipelines.

- `PipecatAdapter`: drives a live `PipelineTask` (queues user turns like a
  transport does, syncs on turn completion, sync facade over a private loop);
  discovers the running `TextTurnCollector` and `GovernanceObserver` inside
  the task (pipecat clones processors; observers are shared).
- `ScriptedBot` + `TextTurnCollector`: eval-rig primitives (the scripted bot
  stands where LLM+TTS would inside a governance pipeline).
- Observer: `begin_session()` public; plain-http shipping skips the SSL
  context so a broken SSL_CERT_FILE env can never break the voice call.
- E2E test: real pipeline + real HTTP console -> review -> scenario -> run ->
  gate (`tests/test_e2e.py`); runnable example in `examples/`.

## 0.2.0 (2026-12-27)

The governance loop as a self-hosted product.

- Governance Console server: FastAPI + SQLite (`python -m pipecat_governance.server`),
  ingest API, sessions, feedback, scenarios, run queue, scorecards with
  regression diffs, functional web UI (vanilla JS, white-label via governance.yaml).
- GovernanceObserver: one-line pipeline integration (utterance-level capture,
  non-blocking, call-safe). Requires the pipecat extra.
- Eval runner CLI (`python -m pipecat_governance.eval`): claims queued runs,
  executes scenarios through the project adapter, posts scorecards.
- Extras: server (fastapi+uvicorn), pipecat; httpx now a core dep.
- 21 tests (storage, server API, observer against real pipecat frames, eval E2E).

## 0.1.0 (2026-12-27)

Initial release: the governance loop contracts and runner.

- Scenario schema (YAML): persona, scripted user turns, policy assertions
  (`contains` / `not_contains` / `regex`, session or bot-turn scope, rationale).
- Trace contract: JSONL session traces (session start/end, user/bot turns).
- `GovernanceRunner`: scripted user loop over a pluggable `PipelineAdapter`.
- Scoring: `Scorecard` per scenario and `diff_scorecards` regression report
  (regressions / fixed / still failing / new coverage, gate flag).
- Governance Console roadmap: white-label React app on the pipecat-ui
  shadcn registry (`conversation`, `transcript-overlay`, `session-info`,
  `metrics`), fed from the trace store.
