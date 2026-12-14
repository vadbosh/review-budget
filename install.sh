#!/usr/bin/env bash
# Install the review-budget skill, its trigger rule and, in Claude Code, its
# two hooks — Linux / macOS.
#
# The skill is Markdown plus two hook scripts: no binary, no PATH entry.
# Installing it is a copy into each assistant's skills directory, plus the
# trigger rule (rules/review-budget-trigger.md) and, in Claude Code, a
# PostToolUse hook (review-budget not loaded) and a PreToolUse hook on Bash
# (codex exec, codex review, claude -p without a closed stdin, model or
# effort) — the second one in Codex too — wired by lib/wire.py.
#
#   ./install.sh                 install into every assistant found
#   ./install.sh --dry-run       print what would happen, change nothing
#   ./install.sh --no-rule       the skill only, without the rule or the hook
#   ./install.sh --no-hook       the skill and the rule, without the hooks
#   ./install.sh --skills-dir D  install the skill into D, no rule
#
# Idempotent: re-running replaces only what changed. A file it overwrites is
# copied to ~/.local/state/review-budget-backups ONLY when that content is not
# already in the source repository — a hand edit is the one thing git cannot
# give back. Never beside the file; the three newest copies are kept.
# Nothing outside $HOME is touched.
set -euo pipefail

SRC="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
STAMP="$(date +%Y%m%d-%H%M%S)"
BACKUP_DIR="${REVIEW_BUDGET_BACKUP_DIR:-${XDG_STATE_HOME:-$HOME/.local/state}/review-budget-backups}"

# A copy goes to $BACKUP_DIR, never beside the file: a backup left in a skills
# directory or on PATH loads or runs as part of what it copies. Named by the
# path below $HOME with / turned into _, the three newest kept per file.
backup_file() {
    local dst="$1" name old n=0
    name="${dst#"$HOME"/}"
    name="${name//\//_}"
    mkdir -p "$BACKUP_DIR"
    chmod 700 "$BACKUP_DIR"
    cp -p "$dst" "$BACKUP_DIR/$name.bak.$STAMP"
    printf '%s\n' "$BACKUP_DIR/$name".bak.* | sort -r | while IFS= read -r old; do
        n=$((n + 1))
        if [ "$n" -gt 3 ]; then rm -f "$old"; fi
    done
    return 0
}

DRY_RUN=0
NO_RULE=0
NO_HOOK=0
SKILLS_DIR=""
while [ $# -gt 0 ]; do
    case "$1" in
        --dry-run)    DRY_RUN=1 ;;
        --no-rule)    NO_RULE=1 ;;
        --no-hook)    NO_HOOK=1 ;;
        # An empty value must not fall back to auto-detection: a wrapper passing
        # an unset variable would install into every assistant on the machine.
        --skills-dir)
            if [ $# -lt 2 ] || [ -z "$2" ]; then
                echo "--skills-dir needs a path" >&2; exit 2
            fi
            SKILLS_DIR="$2"; shift ;;
        -h|--help)    sed -n '2,21p' "${BASH_SOURCE[0]}" | sed 's/^# \?//'; exit 0 ;;
        *) echo "unknown option: $1" >&2; exit 2 ;;
    esac
    shift
done

# Colour only when stdout is a terminal — piping into a log must stay clean.
if [ -t 1 ]; then
    C_OK=$'\033[32m'; C_WARN=$'\033[33m'; C_OFF=$'\033[0m'
else
    C_OK=''; C_WARN=''; C_OFF=''
fi

say()  { printf '%s\n' "$*"; }
ok()   { printf '%s%s%s\n' "$C_OK"   "$*" "$C_OFF"; }
warn() { printf '%s%s%s\n' "$C_WARN" "$*" "$C_OFF"; }
# Not ${1/#$HOME/\~}: bash 3.2, the one macOS ships, keeps the backslash and
# prints \~/.claude — measured in the bash:3.2 image.
tilde() { case "$1" in "$HOME"*) printf '~%s' "${1#"$HOME"}" ;; *) printf '%s' "$1" ;; esac; }

# Is this exact content already in the source repository's object database?
# Then it is one `git checkout` away and a backup of it is worth nothing.
in_git_history() {
    local sha
    command -v git >/dev/null 2>&1 || return 1
    git -C "$SRC" rev-parse --git-dir >/dev/null 2>&1 || return 1
    sha="$(git -C "$SRC" hash-object "$1" 2>/dev/null)" || return 1
    [ -n "$sha" ] && git -C "$SRC" cat-file -e "$sha" 2>/dev/null
}

install_file() {
    local src="$1" dst="$2"
    if [ -f "$dst" ] && cmp -s "$src" "$dst"; then
        say "    = $(tilde "$dst")"
        return 0
    fi
    if [ "$DRY_RUN" -eq 1 ]; then
        say "    would write $(tilde "$dst")"
        return 0
    fi
    mkdir -p "$(dirname "$dst")"
    if [ -f "$dst" ]; then
        if in_git_history "$dst"; then
            say "    ~ $(tilde "$dst")"
        else
            backup_file "$dst"
            say "    ~ $(tilde "$dst")  (backup in $(tilde "$BACKUP_DIR") — edited by hand, not in git)"
        fi
    else
        say "    + $(tilde "$dst")"
    fi
    cp "$src" "$dst"
    chmod 644 "$dst"
}

# Only assistants already present are written to — creating a config tree for
# one the person does not have would just litter their home.
detect_skill_dirs() {
    if [ -n "$SKILLS_DIR" ]; then
        printf '%s\n' "$SKILLS_DIR"
        return
    fi
    local d
    for d in "$HOME/.claude/skills" \
             "$HOME/.config/opencode/skills" \
             "$HOME/.codex/skills"; do
        [ -d "$(dirname "$d")" ] && printf '%s\n' "$d"
    done
}

say "── review-budget ──"
[ "$DRY_RUN" -eq 1 ] && warn "  dry run — nothing will be written"

found=0
while read -r dir; do
    [ -n "$dir" ] || continue
    found=$((found + 1))
    say "  $(tilde "$dir")"
    # Ask the source what it ships rather than listing files here: a fourth
    # reference page added to the skill and forgotten in this list would be
    # missing from every install with nothing to say so.
    while read -r f; do
        install_file "$SRC/skills/review-budget/$f" "$dir/review-budget/$f"
    done < <(cd "$SRC/skills/review-budget" && find . -type f ! -name '*.bak.*' ! -path '*/__pycache__/*' \
             | sed 's|^\./||' | sort)
done < <(detect_skill_dirs)

if [ "$found" -eq 0 ]; then
    warn "  no assistant directory found — nothing installed."
    warn "  Expected one of ~/.claude, ~/.config/opencode, ~/.codex."
    warn "  Point at one yourself: ./install.sh --skills-dir <path>"
    exit 1
fi

say "── verify ──"
rc=0
while read -r dir; do
    [ -n "$dir" ] || continue
    if [ "$DRY_RUN" -eq 1 ]; then
        say "  would verify $(tilde "$dir/review-budget")"
        continue
    fi
    if grep -q '^name: review-budget$' "$dir/review-budget/SKILL.md" 2>/dev/null; then
        ok "  ok — $(tilde "$dir/review-budget")"
    else
        warn "  FAILED — $(tilde "$dir/review-budget/SKILL.md") is not the review-budget skill"
        rc=1
    fi
done < <(detect_skill_dirs)

# The rule makes the skill load when work goes through agents, also next to
# another process skill whose description matches first. Not with
# --skills-dir: a custom directory says nothing about which assistant reads it,
# so there is no configuration to wire.
if [ -z "$SKILLS_DIR" ] && [ "$NO_RULE" -eq 0 ]; then
    say "── trigger rule and hooks ──"
    if ! command -v python3 >/dev/null 2>&1; then
        warn "  python3 not found — rule not installed; the skill loads by its description or by name"
        rc=1
    else
        for ide in claude opencode codex; do
            args=("$ide" --src "$SRC")
            [ "$DRY_RUN" -eq 1 ] && args+=(--dry-run)
            [ "$NO_HOOK" -eq 1 ] && args+=(--no-hook)
            set +e
            python3 "$SRC/lib/wire.py" "${args[@]}"
            wrc=$?
            set -e
            case "$wrc" in
                0) ok "  ok — $ide" ;;
                3) ;;  # assistant not installed
                *) warn "  FAILED — $ide, see the message above"; rc=1 ;;
            esac
        done
    fi
fi

say ""
say '  In your assistant: /review-budget before a multi-task run ($review-budget in Codex).'
say "  It asks for the models once, then sets how many reviews and test runs the work gets."
exit $rc
