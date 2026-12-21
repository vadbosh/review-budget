# review-budget

A light skill for Claude Code, Codex and Opencode that helps use LLM agents
for coding fast and without waste. It sets how many reviews, fix rounds and
test runs the work gets, and which models do them.

[Русская версия](README.RU.md)

## Why

When an assistant runs a plan with agents, most of the time goes to waiting.
A task gets a review, a fix, a re-review of the fix and another fix. The full
test suite runs after each step, the release build after each task. The
re-reviews rarely find what the first review missed. The skill comes from a
real project where these loops slowed the work more than they improved it.

## What it solves

- one review per task instead of a loop of re-reviews
- the full test suite once per task instead of after every step
- the slow release build once, at the end
- independent tasks run in parallel
- the user chooses the model and the effort level for the reviewers, the
  implementers and the test-log reader, so nobody pays for the strongest
  model or the highest effort without deciding to

The skill is self-contained: it needs no other skill or plugin. It does not
replace a process skill that runs plans with agents: both load. This one
decides only the number of reviews, test runs and the models.

## Algorithm

The coordinator is the assistant session that dispatches the agents.

1. **Before the first dispatch:**
   - ask once which model and effort level the reviewers, the implementers
     and the test-log reader get; a migration, performance work or a large
     refactor in the plan is offered the strongest model; skip the question
     when the user's instructions already name them;
   - write a dependency table: the files and interfaces of each task;
   - start a warm test environment, if the project allows one.
2. **Each task:**
   - the implementer writes the code and runs only the tests it touches;
     commands that would stop for a permission prompt are forbidden in its
     brief, so no agent waits for a human;
   - the coordinator runs the full suite once; a long log goes to the
     test-log reader on a cheap model, which returns only the failures;
   - one review on the reviewer model, which reads that test output;
   - one fix round with every finding.
3. **No re-review of the fix**, unless it changes an interface other code
   uses or touches a file no finding named. Adding the test for a finding does
   not count.
4. **Tasks with no shared files or interfaces** run at the same time, each in
   its own worktree.
5. **At the end:** one whole-branch review, one fix round, the full suite,
   then the release build once.
6. **Docs, comments, version bumps and one-line fixes** are done by the
   coordinator itself.
7. **A small change after the run** is made by the coordinator, with one
   review and one build — no new plan.

## Install

```bash
git clone https://github.com/vadbosh/review-budget
cd review-budget
./install.sh            # every assistant found under ~/.claude, ~/.codex, ~/.config/opencode
./install.sh --dry-run  # show what would be written
./install.sh --no-rule  # the skill only, without the trigger rule or the hook
./install.sh --no-hook  # the skill and the rule, without the hooks
```

The installer also adds a trigger rule, `rules/review-budget-trigger.md`. It
tells the assistant to load the skill whenever work goes through agents, also
when another process skill was loaded first. Without the rule, say
`/review-budget` (`$review-budget` in Codex) before a run.

In Claude Code the installer also adds a `PostToolUse` hook on the `Skill`,
`Agent` and `Bash` tools to `~/.claude/settings.json`. It fires once per
session, when work through agents starts and review-budget is not loaded.
Three things count as that start: `subagent-driven-development` or
`executing-plans` loads; a reviewer, implementer or fixer is dispatched;
`codex exec` or `codex review` starts a review from the shell. The rule is read once, at the start of a session; the
hook fires at the moment the work starts.

A second hook, `PreToolUse` on `Bash`, checks every external reviewer call:
`codex exec`, `codex review` and `claude -p`. It refuses one that would wait
on an open stdin or fall back to the tool's default model or effort, and names
what to add. Codex gets this hook too, in `~/.codex/hooks.json`; Codex runs a
new hook only after "Trust all and continue" at its next start. Opencode gets
the rule only.

Running `claude -p` from Codex needs the network and writes to `~/.claude`, so
in Codex's default sandbox it asks for approval.

## Models by assistant

| Assistant | Question | Per-agent model and effort |
|---|---|---|
| Claude Code | `AskUserQuestion` | `model` and `effort` on each `Agent` call |
| Codex | `request_user_input` | `model` and `reasoning_effort` on each `spawn_agent` call |
| Opencode | `question` | `model` on each `subagent` call as `providerID/modelID#variant`, the variant from the models tool (Opencode 2.x) |

MIT License.
