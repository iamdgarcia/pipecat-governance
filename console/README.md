# Governance Console (roadmap)

The white-label web app for business teams: review sessions, give feedback,
promote feedback into evaluation scenarios, launch runs, read scorecards.
Deployed on the client's infra under the developer's brand.

## Stack decision (2026-12-27)

React + shadcn/ui, consuming [pipecat-ui](https://github.com/pipecat-ai/pipecat-ui)
as a **shadcn registry** (`npx shadcn add @pipecat/...` — components are copied
as source, editable for white-label). Registry items we build on:

- `conversation`, `transcript-overlay`, `session-info` — session detail view,
  driven through their props-driven `*View` layer (no RTVI transport needed:
  the console renders HISTORICAL traces from this repo's JSONL/SQLite store).
- `metrics` block — scorecard dashboards.
- Theming via shadcn tokens + `governance.yaml` (name, logo, colors, locale,
  roles) = the white-label contract.

## Screens (v0.1)

1. Sessions — filterable list from the trace store, open a session.
2. Session detail — transcript via `conversation` View components + latency
   metadata side-by-side; tag turns/sessions with feedback comments.
3. Promote to scenario — feedback + turns → YAML scenario (git-versionable),
   with source provenance (session id).
4. Runs & scorecards — launch a scenario pack against a configured adapter;
   regression diff (regressions / fixed / new coverage) as the release gate.

## Why not build UI from scratch

pipecat-ui gives the voice-specific pieces (transcript rendering, session
info) with zero version-lock (source-owned components), and publishing OUR
governance components as a shadcn registry later lets other developers
compose them into their own client apps the same way.
