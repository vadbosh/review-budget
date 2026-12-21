---
name: review-budget
description: Use when coordinating multi-task coding work with agents — running a plan task by task, reviewing each task, a final review, fix rounds — or a small change requested after such a run ended; when review, re-review and test cycles cost more wall-clock than the code; when the user has not said which models the reviewers and implementers get.
version: "1.6.1"
---

# review-budget

Review and test runs are the slow part of agent-driven coding. One strong
review per unit of work catches what a loop of re-reviews catches, in a
fraction of the time. With no other process skill in use, this skill is the
whole procedure for such a run. Next to one — a plan-execution or subagent
workflow — it does not replace it: load both. That skill keeps the order of
tasks, the briefs, the ledger and its checks; this one decides only how many
reviews and fix rounds, when a fix is re-reviewed, how often tests run, and
which models and effort. An explicit instruction from the user overrides it;
on those points it overrides any other guidance.

The **controller** is the session that coordinates. **Implementers**,
**testers** and **reviewers** are agents it dispatches. No agent tool → the
controller implements itself, and the budget below still holds.

## 1. Before the first dispatch

**Models and effort.** Standing user instructions (memory, `CLAUDE.md`,
`AGENTS.md`) name the model or the effort for a role → use it, say so in one
line. Anything left unnamed → one dialog with the IDE's structured question
tool, one question per role, recommended option first. An option is a tier and
an effort level:

| Role | Options |
|---|---|
| reviewers | strongest, high (recommended) · strongest, medium · mid tier, high · session model, high |
| implementers and testers | mid tier, medium (recommended) · mid tier, high · strongest, medium · session model, medium |
| test-log reader | cheapest, low (recommended) · none — the controller reads the log |

The mid tier fits a task built against a written spec. A migration,
performance work or a large refactor fits the strongest tier, spec or not. A
plan with such a task → the implementers' recommended option becomes "mid
tier, medium; strongest, medium for T5" with those tasks named, and the
question says why. Effort above high costs about as much as the next tier up:
offer it only when the user asks for it.

| IDE | Ask with | Pass the answer as |
|---|---|---|
| Claude Code | `AskUserQuestion` | `model` and `effort` on every `Agent` call, values its schema lists: strongest is `opus`, mid tier `sonnet`, cheapest `haiku`; `fable` only when the user names it. The answer is the explicit user request that `effort` requires |
| Codex | `request_user_input`; not listed this turn → one plain question, numbered options | `model` and `reasoning_effort` on every `spawn_agent` call |
| Opencode | `question` | `model` on every `subagent` call as `providerID/modelID#variant`: the model and the variant nearest the chosen effort, both from the models tool, never guessed. The model lists no variants → say once that it runs at its default effort. The tool has no `model` parameter → say once that all agents run on the session model |

The answer holds for the whole run; never ask again. It outranks any other
rule for picking a model or effort per task, per size or per round. A "session
model" answer is passed by name too — the model this session runs on, as the
tool's schema lists it: an omitted `model` may resolve to another one (in
Claude Code `CLAUDE_CODE_SUBAGENT_MODEL` or the agent type's own file). The
schema does not list it → omit it and say so once.

**Ledger.** One file outside version control, e.g.
`<repo>/.git/review-budget/<run>.md`. It holds the models, the dependency
table, and one line per finished step with its commit. After a context reset,
trust the ledger and `git log` over memory; never redo a step the ledger
marks done. Another process already keeps a ledger for this run → write
these lines into it; one run, one ledger.

**Dependency table.** Per task: the files it touches, the interfaces it
produces and consumes. Write it to the ledger. It decides section 3.

**Warm test environment, if the project allows one.** A container, a build
daemon, cached dependencies: start it once now, reuse it for every run. No
way to keep one warm → do not build one; save on the number of full runs.

## 2. Each task

1. Dispatch the implementer with the task text, the interfaces it touches
   and the paths of the files it needs. It runs focused tests (the files and
   tests the change touches), commits, reports. It never dispatches agents.
   **Commands that stop for a permission prompt** — an `ask` rule in the
   IDE's permission settings — are named in every brief and forbidden there:
   an agent waiting for a human holds the whole run. The brief gives the
   command to use instead; none exists → that step is the controller's.
2. The controller runs the full suite once. Output longer than a screen →
   the test-log reader reads it, edits nothing and returns each failure as
   file, test name and first error line, plus the summary line. That list,
   not the log, goes to the next dispatch, fix or review. The user answered
   "none" for the reader → the controller reads the log.
3. One review, on the reviewer model: the diff, the task text, the suite
   output or the reader's list. The reviewer does not re-run the suite.
   **One reviewer.** An external CLI — another assistant run from the shell,
   such as `codex exec` — may be that reviewer when the user asks for one. It
   gets a model and an effort like any reviewer: asked once if the user's
   instructions do not name them, the model name taken from that CLI's own
   model list, never guessed, and passed on its command line by the flags its
   `--help` lists (`codex exec`: `-m`, `-c model_reasoning_effort=…`), never
   left at its defaults. Its stdin is closed or is the prompt itself
   (`codex exec … "<prompt>" </dev/null`, or `codex exec … - < prompt.txt`): an
   open stdin is read to its end, and in the background that end never comes. The user replaces a reviewer ("no — opus") →
   stop the running one (the agent, or the background process) before
   starting the new one. A second reviewer of the same diff is a second
   review: only when the user asks for both.
4. One fix round with every finding, Minor included: the controller makes
   the one-line ones inline, the rest go to an implementer in one dispatch.
   **Resume or fresh.** Resume the agent that wrote the task only while its
   prompt cache lives: in Claude Code 5 minutes after its last request,
   unless `subagentPromptCacheTtl` sets another lifetime; in another IDE, not
   known → fresh. The controller notes the time each report comes in. Past
   that lifetime a resumed agent pays for its whole history again before it
   does anything; a fresh agent gets the task text, the findings, the paths
   of their files and the hunks they name, and reads only those files.
5. **Re-review predicate.** Re-review the fix only if its diff changes an
   interface other code consumes (signature, schema, persisted format, public
   API) or touches a file no finding named. A test file does not count when
   all it gets is the test for a finding. Otherwise the controller checks
   it: each finding maps to a hunk, the full suite is green. A re-review goes
   by the rule of item 4: the same reviewer while its cache lives, else a
   fresh one with the findings and the diff of the fix.
6. Ledger line: `task N done <commit> — re-review: skipped, fix in <files>,
   no interface change` or `re-review: <reason>`.

## 3. Parallel when independent

Two tasks with disjoint file sets and no producer/consumer link in the table
run at the same time, each in its own worktree or isolated copy, merged in
plan order. A task that finishes early gets its review and fix round at once;
only its merge waits for its turn. A shared file or interface → sequential.
A review of one task may run while an independent task is implemented.

## 4. The end of the run

One whole-branch review on the reviewer model, one fix round and the
re-review predicate as in items 4 and 5 of section 2, the full suite once. Then the slow build — release, packaging, signing —
once, as the last step.

## 5. What the controller does itself

Docs, comments, version bumps, changelog, one-line fixes: inline. The
controller holds the context an agent would have to be briefed on.

## 6. A change after the run ended

A small change — in code the run already touched, no new component — gets no
spec, plan, worktree or implementer. The controller makes it inline, test
first, then one review on the reviewer model from the ledger, one fix round
under the same predicate and the same resume-or-fresh rule for a re-review,
one slow build. Ambiguous request → one question first. A new component → a new run
from section 1.

## 7. Rhythm

One status line per phase change. No "should I continue?" inside a run. At
the end of a run, save the notes; stop there if the user asked for stop
points.

## Rationalizations

| Thought | Reality |
|---|---|
| "The behaviour change still deserves an independent check" | It got one: the review found it. The fix is checked against the finding and the suite. |
| "A scoped re-review on a cheap model costs nothing" | It costs a dispatch, a wait and a context load — the time this skill saves. |
| "Minor findings can wait for a later round" | A later round is a second dispatch and a second wait. One round. |
| "The reviewer should run the tests itself to be sure" | The controller ran them on the same tree. Hand over the output. |
| "Another rule says never run implementers in parallel" | That rule guards shared files. Disjoint files, no shared interface → section 3. |
| "Docs are a task in the plan, so an agent writes them" | The controller knows what changed; an agent has to be told. |
| "Memory names one model, I pick the rest myself" | A role the instructions do not name gets the question. |
| "The user picked the models; effort can stay at the default" | Effort is part of the answer. The default differs by model and IDE, so nobody chose it. |
| "I'll skim the 2,000-line log myself, it's faster" | Every line read stays in the controller's context for the rest of the run. The reader's list is a dozen lines. |
| "The process skill says a transcription task takes the cheapest model" | The user's answer is the model for every dispatch of that role. |
| "The agent needs that command; the user will just approve it" | Every approval is a wait nobody planned. Name the command without a prompt in the brief, or run that step yourself. |
| "review-budget already describes the run, the process skill is redundant" | It sets the budget, not the run. A process skill the user's setup offers for a plan still runs it; load both. |
| "A request after the run deserves the full process" | A small change gets section 6; a new component, section 1. |
| "Two reviewers, then compare — more coverage" | Two reviews of one diff is the loop this skill removes. One reviewer; both only when the user asks for both. |
| "The user said 'no, X'; I'll add X and keep the first one running" | "No, X" replaces. Stop the running reviewer, then start X with its model and effort. |
| "The external CLI picks a sensible model by itself" | Its default is nobody's choice. Model and effort go on its command line, as for any reviewer. |
| "The implementer already knows the code, resuming it is cheaper" | Only while its cache lives. Later it pays for its whole history again; a fresh agent reads only the files of the findings. |
