#!/usr/bin/env python3
"""Claude Code PreToolUse hook, matcher Bash: refuse a `codex exec` or
`codex review` run that would hang on its stdin or fall back to Codex's
default model or effort, and say what to add.

  stdin   `codex exec` reads an open stdin to its end and appends it to the
          prompt; in a background shell that end never comes. On 2026-12-14
          a review hung 9 minutes that way. Closed (`</dev/null`), a prompt
          file (`- < prompt.txt`), a heredoc or a pipe all give it an end.
          `codex review` reads stdin only for `-`.
  model   `-m` / `--model`, or `-c model=…` (`codex review` has no `-m`).
  effort  `-c model_reasoning_effort=…`.

The model and the effort are the user's choice, the review-budget skill asks
for them once; a default is nobody's choice.

Heredoc bodies and quoted strings are removed before the search, so a
`codex exec` named in a prompt or a `rg 'codex exec'` passes; a wrapper in
front (`timeout 900`, `nohup`, `env X=y`) does not hide the call.
`--help`, `-h` and `--version` pass. Exit status is always 0; a refusal is the
JSON permissionDecision "deny" with the reason.
"""
import json
import re
import sys

HEREDOC = re.compile(r"<<-?\s*(['\"]?)(\w+)\1[^\n]*\n.*?^\s*\2\s*$", re.S | re.M)
QUOTED = re.compile(r"'[^']*'|\"(?:\\.|[^\"\\])*\"")
CALL = re.compile(r"(?:^|[\s;&|(/])codex\s+(exec|review)\b([^;&|\n]*)")
MODEL = re.compile(r"(?:^|\s)(?:-m|--model)(?:\s+|=)\S|(?:-c|--config)\s+model=")
EFFORT = re.compile(r"(?:-c|--config)\s+model_reasoning_effort=")
HELP = re.compile(r"(?:^|\s)(?:--help|-h|--version|-V)(?:\s|$)")
DASH = re.compile(r"(?:^|\s)-(?:\s|$)")


def strip(command):
    """The command with heredoc bodies and quoted strings removed: text, not code."""
    command = HEREDOC.sub(lambda m: m.group(0).split("\n", 1)[0] + "\n", command)
    return QUOTED.sub("''", command)


def problems(command):
    """(subcommand, what is missing) for the first codex exec/review call."""
    text = strip(command)
    for m in CALL.finditer(text):
        sub, rest = m.group(1), m.group(2)
        if HELP.search(rest):
            continue
        line = text[:m.start() + 1].rsplit("\n", 1)[-1]
        segment = re.split(r"&&|\|\||;", line)[-1]
        piped = "|" in segment
        missing = []
        needs_stdin = sub == "exec" or DASH.search(rest)
        if needs_stdin and not piped and "<" not in rest:
            missing.append("a closed stdin (`</dev/null`, or the prompt as `- < prompt.txt`): "
                           "an open stdin is read to its end, and in the background it never ends")
        if not MODEL.search(rest):
            missing.append("the model (" + ("`-m <model>`" if sub == "exec" else
                                            "`-c model=<model>`; `codex review` has no `-m`") + ")")
        if not EFFORT.search(rest):
            missing.append("the effort (`-c model_reasoning_effort=<level>`)")
        if missing:
            return sub, missing
    return None, []


def main():
    try:
        data = json.load(sys.stdin)
    except ValueError:
        return 0
    if not isinstance(data, dict) or data.get("tool_name") != "Bash":
        return 0
    sub, missing = problems(str((data.get("tool_input") or {}).get("command", "")))
    if not missing:
        return 0
    reason = (f"review-budget: this `codex {sub}` would run without "
              + "; without ".join(missing)
              + ". Add them and run it again. Model and effort are the user's choice: "
              "take them from the user's answer or ask once; the model name comes from "
              "Codex's own model list.")
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse",
                                             "permissionDecision": "deny",
                                             "permissionDecisionReason": reason}}))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception:  # never break a tool call on a bug of its own
        sys.exit(0)
