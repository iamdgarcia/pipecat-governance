# Changelog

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
