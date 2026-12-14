#!/usr/bin/env python3
"""Claude Code PostToolUse hook, matcher Skill|Agent|Bash: work through agents
has just started and review-budget is not loaded — say so next to the tool
result, once per session.

What counts as the start of such work:

  Skill  a plan-execution skill loaded (subagent-driven-development,
         executing-plans);
  Agent  a dispatch whose description names a review, an implementation or a
         fix;
  Bash   an external reviewer run from the shell (`codex exec`, `codex review`).

Why a hook and not only the trigger rule: the rule is text loaded once, at the
start or the resume of a session. In a long session it sits far behind. On
2026-12-14 a session open since August started Codex and then an Opus agent on
one review, both at their defaults, with the rule last seen three weeks
earlier. The hook speaks at the moment the work starts.

Input: the PostToolUse JSON on stdin. Output: hookSpecificOutput with
additionalContext, or nothing. Whether review-budget is already loaded is read
from the session transcript (transcript_path): a Skill call for it, or the user
typing /review-budget. The note itself in the transcript means it was shown
already. An unreadable transcript counts as not loaded — one extra note is
cheaper than a run without the budget.

Exit status is always 0: the hook informs, it never blocks a tool call.
"""
import json
import re
import sys

PROCESS = re.compile(r"(?:^|:)(subagent-driven-development|executing-plans)$")
DISPATCH = re.compile(r"\b(review|implement|fix)|ревью|реализ|исправ", re.I)
EXTERNAL = re.compile(r"\bcodex\s+(exec|review)\b")
MARK = "review-budget is not loaded in this session"
SEEN = ('"skill":"review-budget"', "<command-name>/review-budget</command-name>",
        MARK.replace(" ", ""))

NOTE = (
    MARK + ". {what} — work through agents, which the review-budget trigger "
    "rule covers: load review-budget (Skill review-budget) before the next "
    "dispatch. It sets one review per task and its reviewer, the model and the "
    "effort of every agent and external reviewer, the fix rounds and the test "
    "runs; a process skill, if one runs, keeps the tasks, briefs and ledger."
)


def started(data):
    """What just started, in words, or None."""
    tool, inp = data.get("tool_name"), data.get("tool_input") or {}
    if tool == "Skill":
        skill = str(inp.get("skill", ""))
        return f"The skill {skill} just loaded" if PROCESS.search(skill) else None
    if tool == "Agent":
        desc = str(inp.get("description", ""))
        return f"An agent was just dispatched: {desc}" if DISPATCH.search(desc) else None
    if tool == "Bash":
        if EXTERNAL.search(str(inp.get("command", ""))):
            return "An external reviewer was just started from the shell (codex)"
    return None


def seen(path):
    try:
        with open(path, encoding="utf-8", errors="replace") as fh:
            for line in fh:
                flat = line.replace(" ", "")
                if any(mark.replace(" ", "") in flat for mark in SEEN):
                    return True
    except (OSError, TypeError):
        return False
    return False


def main():
    try:
        data = json.load(sys.stdin)
    except ValueError:
        return 0
    if not isinstance(data, dict):
        return 0
    what = started(data)
    if not what or seen(data.get("transcript_path")):
        return 0
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PostToolUse",
                                             "additionalContext": NOTE.format(what=what)}}))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception:  # the hook informs; it must never break a tool call
        sys.exit(0)
