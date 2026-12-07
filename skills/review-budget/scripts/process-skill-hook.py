#!/usr/bin/env python3
"""Claude Code PostToolUse hook, matcher Skill: a plan-execution skill
(subagent-driven-development, executing-plans) has just loaded and
review-budget has not — say so next to the tool result.

Why a hook and not only the trigger rule: the rule is text loaded once, at the
start or the resume of a session. In a long session it sits far behind, and the
process skill's own instructions drive the run; on 2026-11-14 a run of 16
dispatches went without review-budget while the rule was in the context. The
hook speaks at the moment the process skill loads.

Input: the PostToolUse JSON on stdin. Output: hookSpecificOutput with
additionalContext, or nothing. Whether review-budget is already loaded is read
from the session transcript (transcript_path): a Skill call for it, or the user
typing /review-budget. An unreadable transcript counts as not loaded — one
extra note is cheaper than a run without the budget.

Exit status is always 0: the hook informs, it never blocks a tool call.
"""
import json
import re
import sys

PROCESS = re.compile(r"(?:^|:)(subagent-driven-development|executing-plans)$")
LOADED = ('"skill":"review-budget"', "<command-name>/review-budget</command-name>")

NOTE = (
    "review-budget is not loaded in this session. The skill that just loaded "
    "runs a plan with agents, and the review-budget trigger rule covers that "
    "run: load review-budget next to it before the first dispatch (Skill "
    "review-budget). The process skill keeps the order of tasks, the briefs and "
    "the ledger; review-budget sets the number of reviews and fix rounds, when a "
    "fix is re-reviewed, how often tests run, and which models and effort."
)


def loaded(path):
    try:
        with open(path, encoding="utf-8", errors="replace") as fh:
            for line in fh:
                flat = line.replace(" ", "")
                if any(mark.replace(" ", "") in flat for mark in LOADED):
                    return True
    except (OSError, TypeError):
        return False
    return False


def main():
    try:
        data = json.load(sys.stdin)
    except ValueError:
        return 0
    if not isinstance(data, dict) or data.get("tool_name") != "Skill":
        return 0
    skill = str((data.get("tool_input") or {}).get("skill", ""))
    if not PROCESS.search(skill) or loaded(data.get("transcript_path")):
        return 0
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PostToolUse",
                                             "additionalContext": NOTE}}))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception:  # the hook informs; it must never break a tool call
        sys.exit(0)
