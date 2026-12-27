# Governance Console

The white-label React app for business teams: review sessions, give feedback,
promote feedback into evaluation scenarios, launch runs, read scorecards with
the regression gate. Talks to the `pipecat-governance` FastAPI server
(`python -m pipecat_governance.server`, default `http://localhost:8000`).

## Stack

Vite + React 19 + TypeScript + Tailwind CSS 4.

pipecat-ui is integrated as a **shadcn registry** (components copied as
editable source, per the roadmap below):

- `npx shadcn@latest registry add @pipecat` registered
  `@pipecat → https://ui.pipecat.ai/r/{name}.json` in `components.json`.
- `npx shadcn@latest add @pipecat/conversation @pipecat/session-info` copied
  `src/components/pipecat/{conversation,conversation-message,session-info}.tsx`
  plus the `ui/{button,collapsible,tooltip}` primitives and merged the
  base-nova token groups (`agent`/`client`/`speaker`/`active`) into
  `src/index.css`.
- We render HISTORICAL traces through the props-driven `*View` layer (no
  RTVI transport needed): `ConversationMessageItem` for transcript turns
  (storage events mapped to `ConversationMessage`), `SessionInfoView` for
  session metadata. The connected `Conversation` component (live RTVI) is
  available for a future live-review mode.
- shadcn tokens are aliased onto the white-label variables (see Theming), so
  registry components and our screens re-skin from one `governance.yaml`.
- To update later: `npx shadcn@latest add @pipecat/conversation
  @pipecat/session-info` again (files are source-owned, review the diff).

Screens (one SPA, three tabs):

1. **Sessions** — list + detail with differentiated user/bot transcript
   (click a turn to select it), feedback form (turn_idx, tag, comment,
   reviewer) and promote-to-scenario form (id, title, persona, user turns,
   assertions JSON; records `source_session` provenance).
2. **Scenarios** — list (expandable YAML) + create form.
3. **Runs** — launch (label + scenario checkboxes), scorecard report with
   the release gate: regressions / fixed / new / still failing.

Run ids launched from this browser are kept in `localStorage`
(`gov_run_ids`): the API has no "list runs" endpoint, only
`POST /api/runs` and `GET /api/runs/{id}`.

## Run it

```bash
cd console
npm install
npm run build        # tsc -b && vite build -> dist/
```

Serve the API and open the console against it:

```bash
# from the repo root:
PYTHONPATH=src python -m pipecat_governance.server --db console/dev/governance.db --port 8000

# dev server with HMR (proxies /api to :8000):
cd console && npm run dev

# or serve the production build (also proxies /api to :8000):
cd console && npm run preview
```

Seed demo data (sessions, feedback, scenarios, two runs where the second
regresses `refund-policy`):

```bash
python console/scripts/seed_dev_data.py   # add GOV_TOKEN=<admin token> if auth is on
```

Then open the printed URL and paste the run ids into the Runs tab.

**Next step (server side):** have the FastAPI server serve `console/dist/`
when it exists (mount `FileResponse`/`StaticFiles` in
`src/pipecat_governance/server.py`, replacing the legacy `ui/` routes), so a
white-label deployment is: build the console once, ship `dist/` next to the
db, run one process. Until then use `npm run dev`/`npm run preview`.

## Auth

If `governance.yaml` defines `auth.token` / `auth.readonly_token`, the API
answers 401 without a Bearer token and 403 when a read-only token attempts a
write. The console asks for the token on the first 401 (browser prompt),
stores it in `localStorage` under `gov_token` and sends
`Authorization: Bearer ...` on every request afterwards.

## Theming (white-label contract)

`/api/config` returns the `governance.yaml` branding: `name`, `logo` (URL:
sets the header image and the favicon), `locale`, and `colors` — a map of
CSS custom property names to values applied on `:root` at runtime. The same
variable names as the legacy vanilla UI (`--brand`, `--brand-ink`, `--bg`,
`--panel`, `--ink`, `--muted-ink`, `--line`, `--ok`, `--bad`, `--warn`), so
one `governance.yaml` re-skins both. The shadcn/base-nova tokens used by the
registry components are aliases of these variables (see the comment block in
`src/index.css`).

## Notes

- `npm install` here must bypass the corporate Artifactory mirror (401);
  the project `.npmrc` pins the public registry. On machines where an
  `_authToken` in the user `~/.npmrc` interferes, prefix npm/npx commands
  with `NPM_CONFIG_USERCONFIG=<empty file>`.
- The API server currently echoes the whole `governance.yaml` (including
  `auth:`) from `/api/config` — tokens reach every browser. Rotate tokens or
  strip `auth` server-side before any real deployment (server-side fix,
  tracked outside this console).
