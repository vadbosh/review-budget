#!/usr/bin/env python3
"""Install the review-budget trigger rule into one assistant, and in Claude
Code its two hooks.

    wire.py <claude|opencode|codex> --src <repo> [--dry-run] [--no-hook]

The hook runs skills/review-budget/scripts/process-skill-hook.py after the
Skill, Agent and Bash tools and says so, once per session, when work through
agents starts without review-budget: subagent-driven-development or
executing-plans loads, a reviewer, implementer or fixer is dispatched, or an
external reviewer (codex exec, codex review) starts from the shell:

  claude    ~/.claude/settings.json  hooks.PostToolUse, matcher Skill|Agent|Bash

The second runs skills/review-budget/scripts/codex-exec-guard.py before Bash
and refuses an external reviewer run (codex exec, codex review, claude -p)
with an open stdin, or without an explicit model and effort:

  claude    ~/.claude/settings.json  hooks.PreToolUse, matcher Bash
  codex     ~/.codex/hooks.json      hooks.PreToolUse, matcher ^Bash$

Codex has no Skill or Agent tool, so it gets the second hook only. Opencode
gets none: its skill and shell calls were not observed here.

  claude    ~/.claude/rules/review-budget-trigger.md
  opencode  ~/.config/opencode/instructions/review-budget-trigger.md
            + an entry in opencode.json instructions[]
  codex     ~/.codex/memories/review-budget-trigger.md
            + an @-reference in ~/.codex/AGENTS.md

Writing the file is not enough for Opencode and Codex: each loads only what its
config points at, and an unreferenced rule is dead without saying so.

Exit codes: 0 done (or nothing to do), 1 failed, 3 assistant not installed.
Existing entries are never rewritten or reordered; a file this script is about
to change is copied to ~/.local/state/review-budget-backups first, the three
newest per file kept — never beside it, where Codex or Opencode would find it.
"""
import argparse
import json
import os
import shutil
import sys
import time

RULE = "review-budget-trigger.md"
H = os.path.expanduser("~")
STAMP = time.strftime("%Y%m%d-%H%M%S")
BACKUP_DIR = os.environ.get("REVIEW_BUDGET_BACKUP_DIR") or os.path.join(
    os.environ.get("XDG_STATE_HOME") or os.path.join(H, ".local", "state"),
    "review-budget-backups")
DRY = False

# Per assistant: (event, matcher, script in skills/review-budget/scripts).
# Codex has no Skill or Agent tool, so it gets the Bash guard only; Opencode
# gets none (its skill and shell calls were not observed here).
HOOKS = {
    "claude": (("PostToolUse", "Skill|Agent|Bash", "process-skill-hook.py"),
               ("PreToolUse", "Bash", "codex-exec-guard.py")),
    "codex": (("PreToolUse", "^Bash$", "codex-exec-guard.py"),),
}

IDE = {
    "claude": {"home": f"{H}/.claude", "rule_dir": f"{H}/.claude/rules",
               "hooks_file": f"{H}/.claude/settings.json",
               "scripts": f"{H}/.claude/skills/review-budget/scripts"},
    "opencode": {"home": f"{H}/.config/opencode",
                 "rule_dir": f"{H}/.config/opencode/instructions",
                 "config": f"{H}/.config/opencode/opencode.json"},
    "codex": {"home": f"{H}/.codex", "rule_dir": f"{H}/.codex/memories",
              "agents_md": f"{H}/.codex/AGENTS.md",
              "hooks_file": f"{H}/.codex/hooks.json",
              "scripts": f"{H}/.codex/skills/review-budget/scripts"},
}


def say(msg):
    print(f"    {'would ' if DRY else ''}{msg}")


def tilde(path):
    return path.replace(H, "~", 1) if path.startswith(H) else path


def backup(path):
    if not os.path.exists(path):
        return
    os.makedirs(BACKUP_DIR, exist_ok=True)
    os.chmod(BACKUP_DIR, 0o700)
    rel = os.path.relpath(path, H) if path.startswith(H + os.sep) else path.lstrip(os.sep)
    base = os.path.join(BACKUP_DIR, rel.replace(os.sep, "_") + ".bak.")
    shutil.copy2(path, base + STAMP)
    old = sorted((f for f in os.listdir(BACKUP_DIR)
                  if os.path.join(BACKUP_DIR, f).startswith(base)), reverse=True)
    for f in old[3:]:
        os.remove(os.path.join(BACKUP_DIR, f))


def copy_if_changed(src, dst):
    new = open(src, "rb").read()
    if os.path.exists(dst) and open(dst, "rb").read() == new:
        print(f"    = {tilde(dst)}")
        return
    say(f"write {tilde(dst)}")
    if DRY:
        return
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    with open(dst, "wb") as fh:
        fh.write(new)
    os.chmod(dst, 0o644)


def wire_opencode_instruction(cfg):
    path, entry = cfg["config"], f"~/.config/opencode/instructions/{RULE}"
    if not os.path.exists(path):
        raise ValueError(f"{tilde(path)} not found — add {entry} to instructions[] by hand")
    data = json.load(open(path, encoding="utf-8"))
    arr = data.setdefault("instructions", [])
    if entry in arr:
        return
    say(f"add {entry} to {tilde(path)} instructions[]")
    if DRY:
        return
    backup(path)
    arr.append(entry)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=2, ensure_ascii=False)
        fh.write("\n")
    os.replace(tmp, path)


def wire_codex_ref(cfg):
    # Matched by basename: a reference may legitimately live under another
    # directory, and a second @-line would load the same rule twice.
    path, ref = cfg["agents_md"], f"@{cfg['rule_dir']}/{RULE}"
    text = open(path, encoding="utf-8").read() if os.path.exists(path) else ""
    if any(line.strip().startswith("@") and line.strip().endswith("/" + RULE)
           for line in text.splitlines()):
        return
    say(f"add {ref} to {tilde(path)}")
    if DRY:
        return
    backup(path)
    with open(path, "a", encoding="utf-8") as fh:
        fh.write(("" if text.endswith("\n") or not text else "\n") + ref + "\n")


def wire_hook(cfg, event, matcher, script):
    """One <event> entry running <script>; kept, never duplicated, its command
    and matcher brought up to date in place."""
    path = cfg["hooks_file"]
    cmd = f"python3 {cfg['scripts']}/{script}"
    data = json.load(open(path, encoding="utf-8")) if os.path.exists(path) else {}
    entries = data.setdefault("hooks", {}).setdefault(event, [])
    for group in entries:
        for h in group.get("hooks", []):
            if script in str(h.get("command", "")):
                if h["command"] == cmd and group.get("matcher") == matcher:
                    return
                say(f"update the {event} {script} hook in {tilde(path)}: matcher {matcher}")
                if not DRY:
                    backup(path)
                    h["command"] = cmd
                    group["matcher"] = matcher
                    _save_json(path, data)
                return
    say(f"add a {event} {script} hook to {tilde(path)}")
    if DRY:
        return
    backup(path)
    entries.append({"matcher": matcher, "hooks": [{
        "type": "command", "command": cmd, "timeout": 10}]})
    _save_json(path, data)
    if "codex" in path:
        say("Codex runs a new hook only once trusted: at its next start choose "
            "\"Trust all and continue\"")


def _save_json(path, data):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=2, ensure_ascii=False)
        fh.write("\n")
    os.replace(tmp, path)


def main():
    global DRY
    ap = argparse.ArgumentParser()
    ap.add_argument("ide", choices=sorted(IDE))
    ap.add_argument("--src", required=True)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--no-hook", action="store_true")
    a = ap.parse_args()
    DRY = a.dry_run
    cfg = IDE[a.ide]
    if not os.path.isdir(cfg["home"]):
        return 3
    try:
        copy_if_changed(os.path.join(a.src, "rules", RULE),
                        os.path.join(cfg["rule_dir"], RULE))
        if a.ide == "opencode":
            wire_opencode_instruction(cfg)
        elif a.ide == "codex":
            wire_codex_ref(cfg)
        if not a.no_hook:
            for event, matcher, script in HOOKS.get(a.ide, ()):
                wire_hook(cfg, event, matcher, script)
    except (OSError, ValueError) as exc:
        print(f"    ! {a.ide}: {exc} — not wired", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
