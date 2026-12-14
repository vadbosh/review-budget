#!/usr/bin/env python3
"""PreToolUse hook on Bash, for Claude Code and Codex: refuse an external
reviewer run — `codex exec`, `codex review`, `claude -p` — that would hang on
its stdin or fall back to its default model or effort, and say what to add.

  codex exec    stdin closed: it reads an open stdin to its end and appends it
                to the prompt; in a background shell that end never comes. On
                2026-12-14 a review hung 9 minutes that way. `</dev/null`, a
                prompt file (`- < prompt.txt`), a heredoc or a pipe all end it.
                Model `-m` / `--model` or `-c model=…`; effort
                `-c model_reasoning_effort=…`.
  codex review  the same; stdin only for `-`; no `-m`, so `-c model=…`.
  claude -p     model `--model`, effort `--effort`. It does not wait on an
                open stdin (measured: answered at once with stdin held open
                25 s), so stdin is not checked.

The model and the effort are the user's choice, the review-budget skill asks
for them once; a default is nobody's choice.

Heredoc bodies and quoted strings are removed before the search, so a call
named in a prompt or a `rg 'codex exec'` passes; a wrapper in front
(`timeout 900`, `nohup`, `env X=y`) does not hide the call. `--help`, `-h` and
`--version` pass.

A refusal is exit status 2 with the reason on stderr — the form Claude Code
and Codex both read as "denied, tell the model why". Anything else, including
malformed input or a bug of its own, is exit 0 and no output.
"""
import json
import re
import sys

HEREDOC = re.compile(r"<<-?\s*(['\"]?)(\w+)\1[^\n]*\n.*?^\s*\2\s*$", re.S | re.M)
QUOTED = re.compile(r"'[^']*'|\"(?:\\.|[^\"\\])*\"")
CODEX = re.compile(r"(?:^|[\s;&|(/])codex\s+(exec|review)\b([^;&|\n]*)")
CLAUDE = re.compile(r"(?:^|[\s;&|(/])claude\b([^;&|\n]*)")
PRINT = re.compile(r"(?:^|\s)(?:-p|--print)(?:\s|$)")
CODEX_MODEL = re.compile(r"(?:^|\s)(?:-m|--model)(?:\s+|=)\S|(?:-c|--config)\s+model=")
CODEX_EFFORT = re.compile(r"(?:-c|--config)\s+model_reasoning_effort=")
CLAUDE_MODEL = re.compile(r"(?:^|\s)--model(?:\s+|=)\S")
CLAUDE_EFFORT = re.compile(r"(?:^|\s)--effort(?:\s+|=)\S")
HELP = re.compile(r"(?:^|\s)(?:--help|-h|--version|-V|-v)(?:\s|$)")
DASH = re.compile(r"(?:^|\s)-(?:\s|$)")


def strip(command):
    """The command with heredoc bodies and quoted strings removed: text, not code."""
    command = HEREDOC.sub(lambda m: m.group(0).split("\n", 1)[0] + "\n", command)
    return QUOTED.sub("''", command)


def codex_missing(text, m):
    sub, rest = m.group(1), m.group(2)
    line = text[:m.start() + 1].rsplit("\n", 1)[-1]
    piped = "|" in re.split(r"&&|\|\||;", line)[-1]
    missing = []
    if (sub == "exec" or DASH.search(rest)) and not piped and "<" not in rest:
        missing.append("a closed stdin (`</dev/null`, or the prompt as `- < prompt.txt`): "
                       "an open stdin is read to its end, and in the background it never ends")
    if not CODEX_MODEL.search(rest):
        missing.append("the model (" + ("`-m <model>`" if sub == "exec" else
                                        "`-c model=<model>`; `codex review` has no `-m`") + ")")
    if not CODEX_EFFORT.search(rest):
        missing.append("the effort (`-c model_reasoning_effort=<level>`)")
    return f"codex {sub}", missing


def claude_missing(rest):
    missing = []
    if not CLAUDE_MODEL.search(rest):
        missing.append("the model (`--model <model>`)")
    if not CLAUDE_EFFORT.search(rest):
        missing.append("the effort (`--effort <level>`)")
    return "claude -p", missing


def problems(command):
    """(call, what is missing) for the first external reviewer call that lacks
    something, or (None, [])."""
    text = strip(command)
    found = [(m.start(), "codex", m) for m in CODEX.finditer(text)]
    found += [(m.start(), "claude", m) for m in CLAUDE.finditer(text)]
    for _, kind, m in sorted(found, key=lambda f: f[0]):
        rest = m.group(2) if kind == "codex" else m.group(1)
        if HELP.search(rest):
            continue
        if kind == "codex":
            call, missing = codex_missing(text, m)
        elif PRINT.search(rest):
            call, missing = claude_missing(rest)
        else:
            continue
        if missing:
            return call, missing
    return None, []


def main():
    try:
        data = json.load(sys.stdin)
    except ValueError:
        return 0
    if not isinstance(data, dict) or data.get("tool_name") != "Bash":
        return 0
    call, missing = problems(str((data.get("tool_input") or {}).get("command", "")))
    if not missing:
        return 0
    print(f"review-budget: this `{call}` would run without " + "; without ".join(missing)
          + ". Add them and run it again. Model and effort are the user's choice: take "
          "them from the user's answer or ask once; the model name comes from that "
          "tool's own model list.", file=sys.stderr)
    return 2


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception:  # never break a tool call on a bug of its own
        sys.exit(0)
