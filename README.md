<div align="center">
  <a href="https://github.com/pipecat-ai/pipecat">
    <img alt="Pipecat" width="220px" height="auto" src="https://raw.githubusercontent.com/pipecat-ai/pipecat/main/pipecat.png">
  </a>
  <p><em>A community integration for <a href="https://github.com/pipecat-ai/pipecat">Pipecat</a></em></p>
</div>

# pipecat-governance

**What you get:** the governance loop for voice agents. Review real
conversations from a business perspective, turn feedback into versionable
evaluation scenarios, run them against your real pipeline, and ship with
regression scorecards — so "the bot said something wrong" becomes a test
that never breaks silently again.

**Built to be white-labeled.** Deploy the Governance Console under your own
brand so your clients manage their bot's business rules themselves: browse
sessions, flag what went wrong, promote it to a scenario, launch evals.
You stay in the pipeline; they stay in the business.

## The loop

```
conversations ──► review ──► scenarios ──► runs ──► scorecards
   (traces)      (feedback)   (versioned YAML)  (real pipeline)  (regression diff)
```

- **Traces** are JSONL: one session, one file, self-contained events
  (session start, user turns, bot turns, session end). Lossless to map
  from other sinks, including [pipecat-turn-ledger](https://github.com/iamdgarcia/pipecat-turn-ledger).
- **Scenarios** are YAML a business reviewer can read: persona, scripted
  user turns, and policy assertions (`contains`, `not_contains`, `regex`,
  scoped to the session or a specific bot turn) with a rationale each.
- **Runs** execute your real pipeline through a `PipelineAdapter` you write
  once (start session / send turn / end session). The runner owns the loop.
- **Scorecards** are the release gate: pass/fail per assertion, and a diff
  between two runs that names regressions, fixes, and new coverage.

## Quickstart

```python
from pipecat_governance import GovernanceRunner, Scenario, score_scenario

scenario = Scenario.from_yaml("scenarios/refund-policy.yaml")

class MyPipelineAdapter:      # bridge to your PipelineTask (once)
    def start_session(self, scenario): ...
    def send_user_turn(self, text: str) -> str:
        return my_pipeline_reply(text)   # your bot, headless
    def end_session(self): ...

result = GovernanceRunner(MyPipelineAdapter(), "traces").run_scenario(scenario, label="v3")
card = score_scenario(scenario, result.transcript, label="v3")
card.save("scorecards/refund-policy-v3.json")
```

A scenario file looks like this:

```yaml
id: refund-policy
title: Refund under 30 days
persona: Upset customer, wants money back
source: session-2026-12-24-8f3c   # the conversation that triggered it
user_turns:
  - I want a refund for order 123
  - This is the third time I ask
assertions:
  - contains: refund
    rationale: always acknowledge the refund request
  - not_contains: impossible
    rationale: policy does not allow refusing refunds outright
  - kind: regex
    target: order\s+123
    rationale: must reference the order id
```

## What ships in v0.1

- Scenario schema + YAML load/validate (`Scenario`, `Assertion`)
- Trace contract, JSONL read/write (`TraceEvent`, `append_event`, `load_trace`)
- Runner with scripted user + pluggable `PipelineAdapter` (`GovernanceRunner`)
- Scoring: policy assertions, `Scorecard`, regression `diff_scorecards`

## Roadmap

- **Governance Console** (in this repo, `console/`): white-label React app
  on [pipecat-ui](https://github.com/pipecat-ai/pipecat-ui) shadcn registry
  components (`conversation`, `transcript-overlay`, `session-info`) fed from
  trace stores; session review, feedback tags, one-click promote-to-scenario,
  scorecard dashboards. Theming = your brand.
- Pipecat adapter: headless `PipelineTask` driven by text turns (extra).
- LLM persona users (via your own gateway) as an alternative to scripted turns.
- `pipecat-turn-ledger` backend: review production sessions stored in Postgres.

## Attribution and family

Part of the iamdgarcia Pipecat community tools:
[pipecat-turn-ledger](https://github.com/iamdgarcia/pipecat-turn-ledger) ·
[pipecat-echo-tts](https://github.com/iamdgarcia/pipecat-echo-tts) ·
[pipecat-thinking-backchannel](https://github.com/iamdgarcia/pipecat-thinking-backchannel) ·
[pipecat-speculative-prefill](https://github.com/iamdgarcia/pipecat-speculative-prefill)

MIT licensed. Voice stack by [Pipecat](https://github.com/pipecat-ai/pipecat).
