# Changelog

Versions are the `version:` field in `skills/review-budget/SKILL.md`, and each
is tagged at the commit that introduced it.

Releasing, in one commit: bump `version:`, add the section here, commit, then
`./release.sh tag` and `git push --tags origin`. A tag is not moved afterwards.

## 1.6.1 — 2026-12-21

- **The "session model" answer is passed by name.** The skill said that an
  omitted model inherits the session's. That is not always so: in Claude Code,
  `CLAUDE_CODE_SUBAGENT_MODEL` or the agent type's own file can set another
  one. On one machine with the variable set to `sonnet`, 36 agents started
  without `model` ran on Sonnet.
- **Every option names an effort.** "Session model" had none, and neither did
  "strongest for T5", so the controller had to guess it. The options are now
  "session model, high" for reviewers, "session model, medium" for
  implementers and "strongest, medium for T5".
- **Tiers have model names in Claude Code**: strongest is `opus`, mid tier
  `sonnet`, cheapest `haiku`. `fable` is used only when the user names it.
  Without the names, one agent of two recommended Fable for the reviewers.
- **The test for a finding does not cause a re-review.** A fix that added its
  test in a file of its own "touched a file no finding named" and went to a
  second review. A test file now counts only when the fix changes something
  else in it.
- Scenarios S1, S7, S10 and S11 pass on Opus 5.6. The new scenarios S12–S14
  cover the three changes above.

## 1.6.0 — 2026-12-14

- **The external-reviewer guard covers `claude -p` and runs in Codex.**
  `codex-exec-guard.py` now also refuses `claude -p` / `claude --print`
  without `--model` and `--effort`; its stdin is not checked, because
  `claude -p` answered at once with stdin held open for 25 seconds. The guard
  is wired into `~/.codex/hooks.json` as well (`PreToolUse`, `^Bash$`), so
  Claude run from Codex is held to the same rule as Codex run from Claude
  Code. Codex runs a new hook only after "Trust all and continue".
- **A refusal is exit 2 with the reason on stderr**, the form both Claude
  Code and Codex read; it was a Claude Code-only JSON `deny` before.
- Checked live: in Claude Code and in Codex, `true || claude -p hi` was
  refused with the reason. `claude -p` from Codex in its default sandbox is
  refused by Codex itself (`approval request failed`): it needs the network
  and writes to `~/.claude`.

## 1.5.0 — 2026-12-14

- **One reviewer, external CLI included.** An external CLI such as
  `codex exec` may be the reviewer when the user asks for one. It gets a model
  and an effort like any reviewer, the model name from that CLI's own list,
  both passed by the flags its `--help` lists. Its stdin is closed or is the
  prompt: an open stdin made a background `codex exec` wait 9 minutes for
  input. "No — X" replaces the running reviewer, which is stopped first; two
  reviewers of one diff only when the user asks for both. Three rows in the
  Rationalizations table name the excuses.
- **The hook also fires without a process skill.** It now runs after `Skill`,
  `Agent` and `Bash`, once per session, when review-budget is not loaded and
  work through agents starts: a plan-execution skill loads, a reviewer,
  implementer or fixer is dispatched, or `codex exec` / `codex review` starts.
  `./install.sh` updates the matcher of an existing hook entry in place.
- **A second hook refuses a `codex exec` that would hang or run at defaults.**
  `PreToolUse` on `Bash` (`skills/review-budget/scripts/codex-exec-guard.py`,
  tests `tests/test_codex_guard.sh`) denies a `codex exec` or `codex review`
  call with an open stdin, or without `-m` / `-c model=…` and
  `-c model_reasoning_effort=…`, and names what to add. Wrappers in front
  (`timeout 900`, `nohup`, `env`) do not hide the call; a `codex exec` named
  in a quoted string or a heredoc body passes. Both runs of 2026-12-14 would
  have been refused: the first for all three, the restart with `< /dev/null`
  for the model and the effort.
- Found on 2026-12-14 in a session open since August: review-budget never
  loaded, Codex started at its defaults, and "No — opus" got an Opus reviewer
  added next to Codex instead of replacing it. Scenario S11.

## 1.4.1 — 2026-12-07

- **`__pycache__` does not ship.** The skill now holds a Python script, and a
  `python3 -m py_compile` of it left `scripts/__pycache__/` in the skill
  directory. `install.sh` copied it into all three assistants, and
  `release.sh check` failed with "shipped files not in HEAD". Both now skip
  `__pycache__`.

## 1.4.0 — 2026-12-07

- **A Claude Code hook for the moment a plan starts.** The installer adds a
  `PostToolUse` hook on the `Skill` tool to `~/.claude/settings.json`. When
  `subagent-driven-development` or `executing-plans` loads and the session
  transcript shows no review-budget, the hook says so next to the tool result.
  The trigger rule is read once, at the start or the resume of a session; in a
  long session it sits far behind when the plan starts. The script is
  `skills/review-budget/scripts/process-skill-hook.py`, its tests
  `tests/test_hook.sh`. `--no-hook` installs the skill and the rule without it.
- **Insurance, not a fix.** In the six agent runs in this machine's
  transcripts since 2026-11-09, review-budget loaded before the first dispatch
  every time: four times by the rule, twice because the user typed
  `/review-budget` first. Codex and Opencode get no hook: Codex reads a
  `SKILL.md` through `exec`, and Opencode's skill loading was not seen in its
  database, so neither had a call to test a hook against.

## 1.3.2 — 2026-11-30

- **A fix round goes to a fresh agent once the old one's cache has expired.**
  The skill said the rest of the findings "go to the implementer", and the
  controller resumed the agent that wrote the task. In Claude Code a
  subagent's prompt cache lives 5 minutes after its last request, unless
  `subagentPromptCacheTtl` sets another lifetime. A resume after that writes
  the agent's whole history into the cache again before it does anything. On
  this machine, 2026-11-01 to 2026-11-25, 29 resumes rewrote 5.2M tokens,
  230–318k each. Now the old agent is resumed only while its cache lives;
  otherwise a fresh one gets the task text, the findings, their paths and
  hunks. In another IDE the lifetime is not known, so the agent is fresh. A
  re-review follows the same rule, in each task, at the end of the run and
  after it.
- **The cache lifetime of the agents is not raised to an hour.** A 1-hour
  cache write costs 1.6 times a 5-minute one, for every write of every agent,
  not only for the rewrites.

## 1.3.1 — 2026-11-12

- **The skill no longer displaces a process skill.** The opening said "this
  skill is the whole procedure for such a run and needs no other skill", and a
  controller read it as a reason to skip `subagent-driven-development`, worktrees
  and parallel dispatch. Now: alone, it is the whole procedure; next to a process
  skill it does not replace it — both load, the other keeps the order of tasks,
  briefs and ledger, this one decides reviews, re-reviews, test cadence, models
  and effort. A row in the rationalization table says the same.
  `tests/scenarios.md`, S9.

## 1.3.0 — 2026-11-10

- **The question at the start asks for effort as well as the model.** Each
  option is a tier and an effort level: reviewers default to the strongest
  tier at high, implementers to the mid tier at medium. The answer is passed
  as `effort` on `Agent` in Claude Code, `reasoning_effort` on `spawn_agent`
  in Codex, and `providerID/modelID#variant` in Opencode, with the variant
  taken from the models tool. Before, the effort was each IDE's default, which
  nobody chose.
- **A migration, performance work or a large refactor is offered the
  strongest tier.** The mid tier fits tasks built against a written spec; a
  plan with such a task gets the recommended option "mid tier, medium;
  strongest for T5", with the tasks named.
- **A test-log reader.** A suite log longer than a screen is read by an agent
  on the cheapest tier, which returns each failure as file, test name and
  first error line. The controller's context and the next dispatch get that
  list, not the log. With the answer "none", the controller reads the log
  itself.

The three changes come from "Which Claude model should you build with?" on
the claude.dev blog, 2026-11-09. It advises raising effort before a bigger
model, the strongest model for migrations and performance work, and cheaper
subagents for verbose reading.

## 1.2.3 — 2026-11-09

- **`.gitignore`: the ai-gitignore block refreshed.** `CHANGE.md`,
  `PREREQUISITES.md`, `*-skill/` and `tmp/` are ignored only at the root now,
  and the duplicate `.codeium/` is gone. Nothing that ships changed.

## 1.2.2 — 2026-11-09

- **`release.sh check` fails when a shipped file is not in HEAD.** Every other
  check reads the working tree, so the uncommitted trigger rule fixed in 1.2.1
  passed as `agreed and released`. The skill files, the rule, `lib/wire.py`
  and `install.sh` are now looked up in HEAD — what a clone actually gets.

## 1.2.1 — 2026-11-09

- **The trigger rule is in the repository.** `rules/review-budget-trigger.md`
  matched the `.gitignore` pattern `review-*.md`, meant for cold-review files at
  the root, and was never committed. A fresh clone installed the skill and
  failed to wire the rule in all three IDEs with `No such file or directory`.
  The pattern is anchored to the root now: `/review-*.md`.

## 1.2.0 — 2026-11-08

- **Agents never wait on a permission prompt.** Every brief names the
  commands the IDE's permission settings put on `ask` and forbids them, with
  the command to use instead; where there is none, the controller runs that
  step itself. One such prompt per agent call had held whole runs until a
  human answered.

## 1.1.2 — 2026-11-08

- **The README names the repository to clone**, now that it is published at
  `github.com/vadbosh/review-budget`.

## 1.1.1 — 2026-11-08

- **`release.sh check` reads shipped files whose path has a space.** The leak
  check passed the file list word-split; a `$HOME` with a space in it was read
  as two paths that do not exist. The list is an array now.

## 1.1.0 — 2026-11-08

- **A trigger rule loads the skill whenever work goes through agents.**
  `rules/review-budget-trigger.md` goes to `~/.claude/rules`,
  `~/.config/opencode/instructions` (with an entry in `opencode.json`
  `instructions[]`) and `~/.codex/memories` (with an `@`-reference in
  `~/.codex/AGENTS.md`). Before, the skill loaded only by its description,
  which was checked once and in Claude Code only. `./install.sh --no-rule`
  installs the skill alone; `./release.sh check` compares the rule copies too.

## 1.0.1 — 2026-11-08

- **Works next to a process skill that has its own rules for models and its
  own ledger.** The user's answer about models now outranks any other rule
  that picks a model per task, per size or per round. When another process
  already keeps a ledger for the run, the skill writes its lines there: one
  run, one ledger.

## 1.0.0 — 2026-11-08

- **First release.** One review per task, one fix round with every finding,
  no re-review of a fix unless it changes an interface or touches a file no
  finding named. The full suite once per task, run by the coordinator; a warm
  test environment when the project allows one; the slow build once, at the
  end. Independent tasks run in parallel in their own worktrees. Docs and
  one-line fixes are done by the coordinator; a small change after the run gets
  one review and one build.
- **Models are asked once.** Reviewers and implementers get the model the user
  picks: `AskUserQuestion` and `Agent` in Claude Code, `request_user_input` and
  `spawn_agent` in Codex, `question` and `subagent` in Opencode 2.x.
- **Self-contained.** Needs no other skill or plugin.
