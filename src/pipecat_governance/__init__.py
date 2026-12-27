"""pipecat-governance: governance loop for Pipecat voice agents.

Review conversations, turn business feedback into versionable evaluation
scenarios, run them against real pipelines, and ship with regression
scorecards. Built to be white-labeled: your clients manage their bot's
business rules, under your brand.
"""
from .runner import GovernanceRunner, PipelineAdapter, SessionResult
from .scenario import Assertion, Scenario
from .scoring import AssertionResult, Scorecard, diff_scorecards, score_scenario
from .trace import TraceEvent, append_event, load_trace, transcript_of

__version__ = "0.1.0"

__all__ = [
                      "Assertion",
                      "AssertionResult",
                      "GovernanceRunner",
                      "PipelineAdapter",
                      "Scenario",
                      "Scorecard",
                      "SessionResult",
                      "TraceEvent",
                      "__version__",
                      "append_event",
                      "diff_scorecards",
                      "load_trace",
                      "score_scenario",
                      "transcript_of",
]
