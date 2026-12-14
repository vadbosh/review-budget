#!/usr/bin/env bash
# Tests of skills/review-budget/scripts/codex-exec-guard.py, the Claude Code
# PreToolUse hook on Bash that refuses an external reviewer run — `codex exec`,
# `codex review`, `claude -p` — which would hang on its stdin or fall back to
# its default model or effort.
#
#   bash tests/test_codex_guard.sh
#
# Exit 0 when every case passes.
set -uo pipefail

SRC="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
GUARD="$SRC/skills/review-budget/scripts/codex-exec-guard.py"
pass=0 fail=0

payload() {  # command
    python3 -c 'import json,sys; print(json.dumps({"hook_event_name":"PreToolUse","tool_name":"Bash","tool_input":{"command":sys.argv[1]}}))' "$1"
}

expect() {  # name want(deny|allow) command
    local name="$1" want="$2" out rc got
    # A refusal is exit 2 with the reason on stderr: Claude Code and Codex
    # both read it that way.
    out="$(payload "$3" | python3 "$GUARD" 2>&1 >/dev/null)"; rc=$?
    if [ "$rc" -eq 2 ] && [ -n "$out" ]; then got=deny; else got=allow; fi
    if [ "$got" = "$want" ]; then
        pass=$((pass + 1))
    else
        fail=$((fail + 1))
        echo "FAIL: $name — wanted $want, got $got: ${out:-<empty>}"
    fi
}

OK='-m gpt-x -c model_reasoning_effort=high'

# The run from 2026-12-14: prompt as an argument, stdin open, Codex defaults.
expect "defaults and open stdin" deny "codex exec -s read-only \"Review commit 29a8591\" > /tmp/r.log 2>&1"
expect "model and effort, stdin open" deny "codex exec $OK \"Review it\" > /tmp/r.log"
expect "stdin closed, no model" deny "codex exec -c model_reasoning_effort=high \"Review it\" </dev/null"
expect "stdin closed, no effort" deny "codex exec -m gpt-x \"Review it\" </dev/null"
expect "everything set, </dev/null" allow "codex exec $OK \"Review it\" </dev/null > /tmp/r.log 2>&1"
expect "everything set, < /dev/null" allow "codex exec $OK \"Review it\" < /dev/null"
expect "prompt file on stdin" allow "codex exec $OK - < /tmp/review-prompt.txt"
expect "prompt piped in" allow "cat /tmp/p.txt | codex exec $OK -"
expect "prompt as a heredoc" allow "codex exec $OK - <<'EOF'
Review commit 29a8591.
EOF"
expect "--model long form" allow "codex exec --model gpt-x -c model_reasoning_effort=medium \"x\" </dev/null"
expect "model via -c model=" allow "codex exec -c model=gpt-x -c model_reasoning_effort=high \"x\" </dev/null"
expect "a second line, set up first" allow "git show HEAD > /tmp/d.diff
codex exec $OK \"Review /tmp/d.diff\" </dev/null &"
expect "codex review without model" deny "codex review --base main"
expect "codex review, model and effort" allow "codex review -c model=gpt-x -c model_reasoning_effort=high --base main"
expect "codex review - with open stdin" deny "codex review -c model=gpt-x -c model_reasoning_effort=high -"
expect "timeout wrapper, defaults" deny "cd /AI_P/chrome && timeout 900 codex exec --sandbox read-only -C /AI_P/chrome --ephemeral -o /tmp/r.md \"Review\" > /tmp/r.log 2>&1"
expect "nohup wrapper, all set" allow "nohup codex exec $OK \"x\" </dev/null > /tmp/r.log &"
expect "env wrapper, no effort" deny "env HOME=/tmp codex exec -m gpt-x \"x\" </dev/null"
expect "codex exec named in a heredoc body" allow "cat > /tmp/p.txt <<'EOF'
Do not run codex exec yourself.
EOF"
expect "ps | rg for codex" allow "ps -eo pid,cmd | rg 'codex exec' | head -3"
expect "claude -p at its defaults" deny "claude -p \"Review commit 29a8591\" > /tmp/r.log 2>&1"
expect "claude --print, model only" deny "timeout 900 claude --print --model opus \"Review it\""
expect "claude -p, effort only" deny "claude -p --effort high \"Review it\""
expect "claude -p, model and effort" allow "claude -p --model opus --effort high \"Review it\" </dev/null > /tmp/r.log"
expect "claude -p, --model= form" allow "claude -p --model=opus --effort=high \"x\""
expect "claude without -p (interactive)" allow "claude --resume"
expect "claude --version" allow "claude --version"
expect "claude -p named in a quoted prompt" allow "codex exec $OK \"then run claude -p yourself\" </dev/null"
expect "codex --version" allow "codex --version"
expect "codex exec --help" allow "codex exec --help"
expect "an ordinary command" allow "git status --short"
expect "codex in a string only" allow "echo 'run codex exec later'"

# Malformed input and other tools pass untouched, exit 0.
out="$(printf 'not json' | python3 "$GUARD" 2>&1)"; rc=$?
if [ "$rc" -eq 0 ] && [ -z "$out" ]; then pass=$((pass + 1)); else fail=$((fail + 1)); echo "FAIL: malformed input — exit $rc, out ${out:-<empty>}"; fi

echo "codex-exec-guard: $pass passed, $fail failed"
[ "$fail" -eq 0 ]
