# -*- coding: utf-8 -*-
"""pipecat-governance: governance loop for Pipecat voice agents.

Review conversations, turn business feedback into versionable evaluation
scenarios, run them against real pipelines, and ship with regression
scorecards. Built to be white-labeled: your clients manage their bot's
business rules, under your brand.
"""
from .scenario import Assertion, Scenario
from .trace import TraceEvent, append_event, load_trace, transcript_of
from .runner import GovernanceRunner, PipelineAdapter, SessionResult
from .scoring import (AssertionResult, Scorecard, diff_scorecards,
                      score_scenario)

__version__ = "0.1.0"

__all__ = [
    "Assertion", "Scenario",
    "TraceEvent", "append_event", "load_trace", "transcript_of",
    "GovernanceRunner", "PipelineAdapter", "SessionResult",
    "AssertionResult", "Scorecard", "diff_scorecards", "score_scenario",
    "__version__",
]
