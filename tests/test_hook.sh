#!/usr/bin/env bash
# Tests of skills/review-budget/scripts/process-skill-hook.py, the Claude Code
# PostToolUse hook that points at review-budget when a plan-execution skill
# loads without it.
#
#   bash tests/test_hook.sh
#
# Each case feeds the hook the JSON Claude Code sends and checks whether it
# answered with additionalContext. Exit 0 when every case passes.
set -uo pipefail

SRC="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
HOOK="$SRC/skills/review-budget/scripts/process-skill-hook.py"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
pass=0 fail=0

# A transcript with no review-budget in it, and one where it was loaded.
printf '%s\n' '{"type":"user","message":{"content":"run the plan"}}' >"$TMP/without.jsonl"
printf '%s\n' '{"type":"assistant","message":{"content":[{"type":"tool_use","name":"Skill","input":{"skill":"review-budget"}}]}}' >"$TMP/with.jsonl"
printf '%s\n' '{"type":"user","message":{"content":"<command-name>/review-budget</command-name>"}}' >"$TMP/typed.jsonl"

payload() {  # tool skill transcript
    printf '{"hook_event_name":"PostToolUse","tool_name":"%s","tool_input":{"skill":"%s"},"transcript_path":"%s"}' "$1" "$2" "$3"
}

expect() {  # name want(yes|no) stdin
    local name="$1" want="$2" out got
    out="$(python3 "$HOOK" 2>/dev/null)"
    if printf '%s' "$out" | grep -q '"additionalContext"'; then got=yes; else got=no; fi
    if [ "$got" = "$want" ]; then
        pass=$((pass + 1))
    else
        fail=$((fail + 1))
        echo "FAIL: $name — wanted additionalContext=$want, got $got: ${out:-<empty>}"
    fi
}

expect "SDD, review-budget not loaded" yes <<<"$(payload Skill superpowers:subagent-driven-development "$TMP/without.jsonl")"
expect "executing-plans, not loaded" yes <<<"$(payload Skill superpowers:executing-plans "$TMP/without.jsonl")"
expect "SDD without a plugin prefix" yes <<<"$(payload Skill subagent-driven-development "$TMP/without.jsonl")"
expect "transcript not readable" yes <<<"$(payload Skill superpowers:subagent-driven-development "$TMP/missing.jsonl")"
expect "review-budget loaded by Skill" no <<<"$(payload Skill superpowers:subagent-driven-development "$TMP/with.jsonl")"
expect "review-budget typed as /review-budget" no <<<"$(payload Skill superpowers:subagent-driven-development "$TMP/typed.jsonl")"
expect "another superpowers skill" no <<<"$(payload Skill superpowers:brainstorming "$TMP/without.jsonl")"
expect "review-budget itself" no <<<"$(payload Skill review-budget "$TMP/without.jsonl")"
expect "not the Skill tool" no <<<"$(payload Bash superpowers:subagent-driven-development "$TMP/without.jsonl")"
expect "malformed input" no <<<'not json'

# The hook informs and never blocks: exit 0 whatever it was given.
printf 'not json' | python3 "$HOOK" >/dev/null 2>&1
rc=$?
if [ "$rc" -eq 0 ]; then pass=$((pass + 1)); else fail=$((fail + 1)); echo "FAIL: exit $rc on malformed input"; fi

echo "process-skill-hook: $pass passed, $fail failed"
[ "$fail" -eq 0 ]
