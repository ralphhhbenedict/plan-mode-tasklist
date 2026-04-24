---
name: plan-mode-tasklist
description: Use when authoring or executing a multi-phase implementation plan (milestones, sprints, staged rollouts, integration branches) where one phase's completion must be verified before the next begins. Couples gate-clearance criteria as explicit tasklist checkboxes physically between work-tasks — runnable verification commands, evidence required in the same message as the completion claim, FAIL triggers systematic-debugging. Integrates with TodoWrite so milestones cannot advance without gate closure.
user-invocable: true
allowed-tools: Read, Write, Edit, Bash, TodoWrite, Grep, Glob
model: inherit
argument-hint: "[--next-milestone | --scope M#,M# | --sync-plan | --reconcile tasklist.json] [path-to-plan-file]"
---

# Plan Mode Tasklist — Gate-Coupled Checkpoints

**REQUIRED BACKGROUND:** You MUST understand these skills before using this one:
- `superpowers:writing-plans` — tasklist shape, bite-sized steps, no-placeholder rule
- `superpowers:verification-before-completion` — evidence-in-same-message rule
- `superpowers:systematic-debugging` — Phase-1-before-any-fix on FAIL

## Overview

Multi-phase plans fail when gate checks are buried in prose between milestones. The executor skims past paragraphs and jumps to the next milestone's work-tasks because prose doesn't look like a task. This skill encodes the pattern that makes gates **unskippable**: each gate becomes a checkbox physically coupled to the next milestone's first task, with runnable verification commands embedded and evidence required to close it.

**Core principle:** A gate is not documentation — it IS a task. If TodoWrite doesn't show it, it doesn't exist.

## The Iron Law

```
A GATE IS A TASK. IF IT IS NOT IN TODOWRITE, IT IS NOT A GATE.
```

**No exceptions:**
- Not for "simple 2-step plans"
- Not for "gates that are obviously passing"
- Not for "I'll add the gate after finishing the next milestone"
- Not for "the plan file already describes the gate in prose"

If you find yourself about to advance to the next milestone without a 🚦 GATE TodoWrite entry blocking the way — STOP. Add it. Then proceed.

**Violating the letter of the rule is violating the spirit of the rule.**

## When to Use

**Use when:**
- Authoring any plan with ≥2 distinct phases/milestones where order matters
- Executing a plan that already has milestone gates (convert prose-gates to task-gates)
- Sprint, release, or deployment plans where "phase A must PASS before phase B"
- Integration plans where a single branch failure blocks downstream merges
- Multi-user / multi-instance orchestration where parallel work has serialization points

**Don't use for:**
- Single-phase tasks (TodoWrite directly — no gates needed)
- Exploration / research (no natural gates)
- Emergency hotfixes where speed > verification discipline (document the debt)
- Linear TDD cycles already covered by `superpowers:test-driven-development` (RED-GREEN-REFACTOR has its own discipline)

## Core Pattern — Gate-Task Coupling

**❌ Bad (prose gate, skippable):**

```markdown
### M1 — Integration branch

- [ ] M1.1 — Cherry-pick commits
- [ ] M1.2 — Run tests

All M1 tasks should complete before M2 begins. Tests must pass. If any test fails,
invoke systematic-debugging before proceeding.

### M2 — Deploy

- [ ] M2.1 — Apply DB migration
```

What goes wrong: executor reads M1.1 + M1.2 as the only tasks, sees prose as "context," marks M1 done, jumps to M2.1. The "tests must pass" line is never operationalized.

**✅ Good (coupled gate task — the pattern this skill enforces):**

```markdown
### M1 — Integration branch

- [ ] M1.1 — Cherry-pick commits: `git cherry-pick 7c35e1b 86fd1f9`
- [ ] M1.2 — Run tests: `pytest tests/ -q`

- [ ] 🚦 **GATE M1 → M2** — all criteria must PASS (any FAIL = STOP, invoke systematic-debugging)

  | # | Criterion | Verification command | Pass criterion |
  |---|-----------|---------------------|----------------|
  | G-M1-1 | Tests green | `pytest tests/ --no-cov -q 2>&1 \| tail -5` | Exit 0, ≤ baseline failure envelope |
  | G-M1-2 | Both commits on branch | `git log --oneline -2` | Shows both expected SHAs |
  | G-M1-3 | No merge conflict markers | `git diff --check` | Exit 0 |

  **Evidence — MANDATORY (paste actual output in same message as marking this task complete):**

  ```
  <paste G-M1-1 output>
  <paste G-M1-2 output>
  <paste G-M1-3 output>
  ```

  **On FAIL:** Do NOT mark this task complete. Do NOT start M2.1. Invoke `superpowers:systematic-debugging` Phase 1 (root cause). After 3 failed fix attempts, question the strategy itself (may need to un-merge and re-order).

### M2 — Deploy

- [ ] M2.1 — Apply DB migration: `psql "$DATABASE_URL" -f migrations/0042.sql`
```

**Why this works:**
1. The gate sits physically between M1.2 (last M1 task) and M2.1 (first M2 task). No one reads past it without seeing it.
2. It IS a checkbox, so TodoWrite tracks it as a first-class task.
3. Evidence requirement is embedded in the task, not in a separate "verification section."
4. FAIL action is named by skill, not vague "debug it."
5. Verification commands are runnable as-is (no placeholders, no "appropriate test").

### Supported Gate Formats (reader)

New plans SHOULD use **Format A** (the canonical checkbox shape shown above). Existing plans often use **Format B** — the H4-header + criteria-table style established by the `sprint-document-generator` skill (found in `kind-petting-goblet.md` and all `sprint-4-*` planning docs). Both are executed identically.

**Format B — H4 header gate (recognized, not canonical):**

```
### M1 — Integration

- [ ] M1.1 — Cherry-pick commits: `git cherry-pick 7c35e1b 86fd1f9`
- [ ] M1.2 — Run tests: `pytest tests/ -q`

#### 🚦 GATE M1 → M2 (all must PASS; any FAIL = stop, invoke systematic-debugging)

| # | Clearance criterion | Verification command | Pass criterion |
|---|---------------------|---------------------|----------------|
| G-M1-1 | Tests green | `pytest -q 2>&1 \| tail -5` | Exit 0 |
| G-M1-2 | Commits present | `git log --oneline -2` | Both SHAs |

**If ALL gates PASS:** proceed to M2.
**If ANY gate FAILS:** invoke `superpowers:systematic-debugging` Phase 1.
```

**Execution is identical for both formats.** Regardless of source shape, the gate becomes one TaskCreate entry with subject `🚦 GATE M{N}→M{N+1} — verify all criteria`, `addBlockedBy` wiring as usual, evidence pasted in the close message, FAIL → systematic-debugging. The skill normalizes both formats to the same TodoWrite structure.

**Unrecognized gate format** (prose only, different emoji, no criteria table, or mixed formats within one plan) → use the "Executing Plans That DON'T Have This Pattern (convert-on-read)" protocol below. Do NOT guess.

### Supported Work-Task Formats (reader)

Work-tasks (the items inside milestones) also come in variants:

- **Format 1 — Checkbox (canonical):** `- [ ] M1.1 — <description>` — used in most plans, pairs naturally with Format A gates
- **Format 2 — Checkbox with inline command:** `- [ ] M1.1 — Do thing: \`cmd arg\`` — checkbox + runnable verification command on one line
- **Format 3 — Bold-prefix header (sprint-document-generator convention):** `**M6.1 — <description>**` followed by free-form body text. Found in `kind-petting-goblet.md` M6 parallel-track tasks. Treat the bold-prefix line as the task subject; body text becomes the TaskCreate description.

**Unified detection regex:** `^(- \[ \] |\*\*)(M[0-9]+\.[0-9a-z-]+)[ —:]` catches all three. Anything that doesn't match → convert-on-read or ask user. Do NOT guess at a custom format.

## TodoWrite Integration (the structural coupling)

When you invoke this skill on a plan, create TodoWrite entries for every tasklist item — **including gates**. Use `addBlockedBy` to make the ordering enforceable.

> **Tool note:** `TaskCreate` / `TaskUpdate` / `TaskList` (which expose `addBlockedBy`) are deferred tools in Claude Code — their schemas may not be loaded at session start. If calling them errors with an unknown-tool message, invoke `ToolSearch` first with `select:TaskCreate,TaskUpdate,TaskList` to load schemas, then proceed. The simpler `TodoWrite` tool is always available but lacks dependency tracking — use it only as a fallback, with gate coupling enforced narratively instead of structurally.

### Step-by-step

1. **Create every work-task as a TaskCreate entry.** Keep subject under ~70 chars. Include `metadata` for auditability where applicable: `{milestone: "M1", hitl: true|false, actor: "<name>", linear_tickets: ["RES-####"], tracking_doc: "<path>", plan: "<basename-of-plan-file>"}`. **The `plan` field is MANDATORY as of v1.6 Wave 2** — it stamps each task with its source plan so `--reconcile --plan-filter <basename>` can isolate namespace collisions (Finding L6). Value is `basename(<plan-file>)`, e.g., `"kind-petting-goblet.md"`. Tasks without this field will still work (backward-compat), but `--plan-filter` can't filter them out.
2. **Create each 🚦 GATE as its own TaskCreate entry.** Subject MUST start with `🚦 GATE ` — the emoji is the visual+search marker; don't omit. Include `metadata.gate: "G-M{N}"` and `metadata.linear_tickets` if the milestone scope references any.
3. **Wire the block graph (HIGH-STRENGTH coupling — every task blocked, not just the first):**
   - Gate task is `addBlockedBy` ALL work-tasks in its milestone.
   - **ALL tasks of the next milestone are `addBlockedBy` the gate task** — not just the first. If you block only the first, sibling tasks show as "available" before the gate clears, defeating the structural-coupling purpose.
   - **Efficiency: use `addBlocks` from the gate, not `addBlockedBy` from each task.** `TaskUpdate taskId=<gate> addBlocks=[...next_milestone_ids]` wires N dependents in ONE call. Saves N-1 round trips.
4. **Never bulk-complete.** Mark only one milestone boundary at a time. Gate tasks complete ONLY after evidence is in the same message.

### Example TaskCreate + wire sequence (high-strength, hub-and-spoke)

```
# Phase 1 — create all tasks in parallel (order doesn't matter within a phase)
TaskCreate subject="M1.1 ..."                               → id=1   metadata={milestone:"M1"}
TaskCreate subject="M1.2 ..."                               → id=2   metadata={milestone:"M1"}
TaskCreate subject="🚦 GATE M1→M2 — verify criteria"       → id=3   metadata={gate:"G-M1", linear_tickets:["RES-1297"]}
TaskCreate subject="M2.1 ..."                               → id=4   metadata={milestone:"M2"}
TaskCreate subject="M2.2 ..."                               → id=5   metadata={milestone:"M2"}
TaskCreate subject="🚦 GATE M2→M3 — verify criteria"       → id=6

# Phase 2 — wire deps via hub-and-spoke addBlocks (efficient)
TaskUpdate taskId=3 addBlockedBy=["1","2"]    # gate blocked by M1 work-tasks
TaskUpdate taskId=3 addBlocks=["4","5"]       # gate blocks ALL M2 tasks (high-strength)
TaskUpdate taskId=6 addBlockedBy=["4","5"]
# … continue per gate
```

The `blockedBy` graph now means TaskList will NOT surface ANY next-milestone task as "available" until the gate clears — the whole cohort unblocks atomically on gate close. Low-strength wiring (only first task blocked) leaves siblings leaking.

### Intra-milestone data dependencies (when parallel-by-default isn't safe)

Default: tasks within a milestone run in parallel (siblings, no intra-milestone deps). Add intra-milestone `addBlockedBy` ONLY when there's a genuine data dependency:

| Pattern | Wiring |
|---------|--------|
| Pre-step → main-step (e.g., M2.3-pre investigates, M2.3 executes) | `TaskUpdate M2.3 addBlockedBy=[M2.3-pre]` |
| UUID capture pipeline (trigger → wait → capture → use) | chain: `M1.8 addBlockedBy=[M1.7]`, `M1.9 addBlockedBy=[M1.8]` |
| Multi-edit then commit (edit M6.2..M6.8, then commit M6.9) | `M6.9 addBlockedBy=[M6.2, M6.3, ..., M6.8]` |
| Optional post-action (e.g., M6.10 ping after M6.9 commit) | `M6.10 addBlockedBy=[M6.9]` |

**Don't over-serialize.** If tasks are genuinely independent, leave them parallel — that's where the skill earns its efficiency.

### Gate-task completion protocol

1. Run each verification command from the gate table.
2. In the SAME message as `TaskUpdate status=completed` for the gate task, paste the actual output of every verification command.
3. If ANY criterion fails: DO NOT mark the gate task complete. Invoke `superpowers:systematic-debugging`. Fix the root cause. Re-run.
4. Only after all criteria PASS with evidence in-message: `TaskUpdate taskId=<gate> status=completed`.

## Quick Reference — Common Gate Patterns

| Situation | Verification pattern | Example |
|-----------|---------------------|---------|
| Tests must pass | `<runner> 2>&1 \| tail -5` + exit-0 | `pytest -q 2>&1 \| tail -5` |
| File must exist | `[ -f path ] && echo OK \|\| echo MISSING` | For generated docs |
| Count-based invariant | `psql -c "SELECT COUNT(*)..."` + `>=` | Seeded rows, migration touches |
| Git commits on branch | `git log --oneline origin/main..HEAD` | Expected SHAs present |
| Git merge conflicts | `git diff --check` | Exit 0 = clean |
| PR merged (not just mergeable) | `gh pr view --json state,mergedAt` | `state=MERGED`, `mergedAt != null` |
| No regression | Side-by-side diff vs baseline | 0 new failures |
| Lint / type check | `ruff check` or `tsc --noEmit` | Exit 0 |
| Process is running | `pgrep -f pattern \|\| echo MISSING` | Daemon up |
| HTTP endpoint healthy | `curl -fsS url/health` | Exit 0 |

**Rule:** every gate criterion must have EITHER (a) a runnable command a machine can execute, OR (b) a structured human-attestation path via `AskUserQuestion` (see "Human-in-the-Loop" below). If you can write neither, the gate is too vague — redesign it.

## Human-in-the-Loop (HITL) — when Claude can't run the verification alone

Some gate criteria and tasks are inherently human-performed and have no runnable bash command:
- **HITL criteria** within a gate — e.g., *G-M0-3 in kind-petting-goblet.md: "Ralph confirms manually (screenshot) OR explicit 'deferred' note"*
- **HITL tasks** within a milestone — e.g., *M1.6: "Ralph creates Clerk user via UI"*, *M4.3b: "Khaled clicks Merge on PR"*

The skill uses two deferred tools (load via `ToolSearch` first if unloaded): `AskUserQuestion` (synchronous attestation) and `ScheduleWakeup` (async external-actor poll). `PushNotification` is a supporting tool for pulling the user back when they've stepped away.

### Detect HITL

A criterion or task is HITL if it contains any of:
- **Named human actor:** "Ralph", "Khaled", "the user", "operator", "reviewer", "stakeholder"
- **Attestation language:** "manually", "confirm", "attest", "screenshot", "sign-off", "approves"
- **UI / external action:** "clicks", "signs in", "uploads", "merges", "pastes", "via UI"
- **Non-command content** in a "Verification command" column — prose rather than a runnable command

Mark HITL items in TaskCreate `metadata: {hitl: true, actor: "<ralph|khaled|operator>"}`. Makes the tasklist auditable later.

### Split-verification at gate close

When a gate's criteria table mixes runnable and HITL rows:

1. **Split** criteria into runnable (bash-verifiable) and HITL (human-attestation).
2. **Run** the runnable ones, capture output.
3. **For each HITL criterion: call `AskUserQuestion`** with 2-4 structured options. One option maps to PASS, one to FAIL, one to DEFER-with-evidence if applicable. "Other" is auto-provided for free-text.
4. **Combine** runnable outputs + verbatim HITL answers into ONE evidence block in the gate-close message.
5. The human answer IS evidence — **don't paraphrase, don't assume, don't skip**.

**Example — G-M0-3 from kind-petting-goblet.md:**

```
AskUserQuestion:
  questions: [{
    question: "Has the Discord ping to Khaled been sent, or explicitly deferred?",
    header: "G-M0-3",
    multiSelect: false,
    options: [
      {label: "Sent",    description: "Message delivered to Khaled (screenshot available)"},
      {label: "Deferred", description: "Intentionally not sent yet — logged in plan-run notes"},
      {label: "Pending — fail gate", description: "Not sent yet — gate FAILS, invoke systematic-debugging"}
    ]
  }]
```

User selects "Sent" → evidence line: `G-M0-3: ✅ HITL-attestation — Ralph → "Sent"`.

### HITL tasks (not criteria) — the pause-prompt pattern

For whole tasks the human must do ("Ralph creates Clerk user via UI", "Khaled merges PR"):

1. On TaskCreate: mark `metadata: {hitl: true, actor: "<name>"}`.
2. When the task reaches in_progress: call `AskUserQuestion` (if user is present) or `PushNotification` (if user may have stepped away) with the required action.
3. Wait for completion attestation. Answer → `TaskUpdate status=completed` only after verbatim confirmation.
4. If user can't do it now → keep in_progress, ask for re-prompt schedule.

### Async external-actor waits — the schedule-wake-and-poll pattern

For tasks depending on external actors acting asynchronously ("Khaled merges at unknown time", "overnight deploy finishes"):

1. `TaskUpdate status=in_progress` with `metadata.awaiting = "<signal>"`.
2. `ScheduleWakeup` with delay appropriate to the action:
   - Active monitoring (build in progress): **270s** (stay within the 5-min prompt-cache window)
   - PR/deploy polls: **1800s** (30 min — one cache miss amortizes a long wait)
   - Overnight/unknown-schedule: **3600s** (hourly)
3. On wake: re-check external state (`gh pr view --json state`, `curl /health`, etc.). If still pending → `ScheduleWakeup` again; if resolved → `TaskUpdate status=completed` + proceed.
4. On final resolution: `PushNotification` if the user may have moved on — one-line summary of what completed.

### Tool selection cheat-sheet

| Situation | Tool |
|-----------|------|
| User at keyboard, quick attestation needed | `AskUserQuestion` |
| User stepped away, decision needed | `PushNotification` then `AskUserQuestion` when they return |
| External system changes async (PR merges, deploy completes) | `ScheduleWakeup` + poll |
| External actor on unknown schedule (Khaled unavailable) | `ScheduleWakeup` (long) + `PushNotification` on resolve |
| Quick user-intent check mid-workflow | `AskUserQuestion` |

**Non-obvious rule:** don't call `AskUserQuestion` as a "are you ready to proceed?" generic prompt — that's noise. Use it specifically for criterion-level attestations or decision branches where the user's answer changes what happens next.

## External-System Side-Effects on Gate Close

Gates often represent a contract with external tracking systems (Linear tickets, Google Docs, review checklists, retrospectives). When a gate closes, the side-effect is: **update those systems with the evidence.** This is how gates become auditable rather than ephemeral.

### Detect when a gate is "tied to" external state

A gate is **tied** when any of these appear in its criteria table, header, or surrounding milestone text:

- **Linear ticket ID** — regex match: `\b(RES|GOC)-\d+\b`
  - `RES-####` → Resume team → uses `LINEAR_API_KEY` (from root `.env`)
  - `GOC-####` → ComplyAI team → uses `COMPLYAI_LINEAR_API_KEY` (from root `.env`)
- **Tracking document** — path to a `review-checklist.md`, `retrospective.md`, `scorecard`, `e2e-test-results.md`, or a Google Doc URL stakeholders read. The plan file itself does NOT count — it's the source, not a tracker.
- **Explicit "post to X" or "update Y" instruction** inside the gate block

If none match, the gate is purely local — skip this section. If any match, the side-effects below are **MANDATORY on gate close** (PASS or FAIL).

### Linear ticket updates — comments are MANDATORY, state changes are OPT-IN

**Comments are safe** (additive, auditable). **State changes carry business semantics** (a `Deployed To STG` transition tells deploys, releases, and stakeholders something changed). The skill auto-comments; it does NOT auto-transition.

**Comment format — PASS:**

```
🚦 GATE <gate name> — PASS ({YYYY-MM-DD})

Criteria cleared:
- G-M1-1: ✅ <one-line evidence>
- G-M1-2: ✅ <one-line evidence>

Next: <next milestone> proceeds.
Plan: <path/to/plan-file>
```

**Comment format — FAIL:**

```
🚦 GATE <gate name> — FAIL ({YYYY-MM-DD})

Failing criteria:
- G-M1-3: ❌ expected X, got Y

Action: superpowers:systematic-debugging Phase 1 (root cause).
Gate will re-verify post-fix; ticket stays in current state.
```

**Invocation — primary: raw GraphQL** (per `feedback_no_linear_mcp.md`). Uses `jq -n --arg` to build the JSON body safely instead of double-escaping quotes in the shell:

```bash
# Route by ticket prefix — RES=LINEAR_API_KEY, GOC=COMPLYAI_LINEAR_API_KEY
TICKET="RES-1297"
ENV_FILE="${ENV_FILE:-./.env}"   # adjust to your project's .env location

if [[ "$TICKET" == RES-* ]]; then
  KEY=$(grep '^LINEAR_API_KEY=' "$ENV_FILE" | cut -d= -f2-)
elif [[ "$TICKET" == GOC-* ]]; then
  KEY=$(grep '^COMPLYAI_LINEAR_API_KEY=' "$ENV_FILE" | cut -d= -f2-)
else
  echo "Unknown ticket prefix: $TICKET" >&2; exit 1
fi

# 1. Resolve short code → internal UUID (GraphQL mutations need the UUID)
ISSUE_ID=$(curl -s -X POST https://api.linear.app/graphql \
  -H "Authorization: $KEY" -H "Content-Type: application/json" \
  -d "$(jq -n --arg t "$TICKET" '{query: "query($t: String!) { issue(id: $t) { id } }", variables: {t: $t}}')" \
  | jq -r '.data.issue.id')

[[ -z "$ISSUE_ID" || "$ISSUE_ID" == "null" ]] && { echo "Could not resolve $TICKET" >&2; exit 1; }

# 2. Build the comment body safely. Use a heredoc so newlines / backticks /
#    quotes survive intact. jq --arg handles the JSON escaping.
BODY=$(cat <<'EOF'
🚦 GATE M1→M2 — PASS (2026-04-23)

Criteria cleared:
- G-M1-1: ✅ pytest 143/143 on merged tree
- G-M1-2: ✅ git log shows both expected SHAs

Next: M2 proceeds.
EOF
)

# 3. Post the comment via parameterized mutation
curl -s -X POST https://api.linear.app/graphql \
  -H "Authorization: $KEY" -H "Content-Type: application/json" \
  -d "$(jq -n --arg iid "$ISSUE_ID" --arg body "$BODY" \
    '{query: "mutation($iid: String!, $body: String!) { commentCreate(input: {issueId: $iid, body: $body}) { success } }", variables: {iid: $iid, body: $body}}')" \
  | jq -e '.data.commentCreate.success == true' >/dev/null \
  || { echo "Linear comment failed for $TICKET" >&2; exit 1; }
```

Key details:
- Parameterized mutation (`$iid: String!, $body: String!`) means no shell-escaping of the comment body — jq handles it.
- Status check verifies the response shape (`.data.commentCreate.success == true`), not just HTTP 200 (Linear can 200 with a GraphQL error in the body).
- `ENV_FILE` defaults to `./.env`; override per project (root `.env` for this workspace per `feedback_api_keys_in_env.md`).

**Alternative: project-specific Python client.** If your codebase has a `LinearClient` wrapper (e.g., `shared-agents/linear/linear_client.py` with `from shared_agents.linear import LinearClient`), prefer it — the wrapper handles auth routing and error shapes for you. Verify its API before using: there is no CLI entrypoint by default, so invoke via `python -c "from shared_agents.linear import LinearClient; LinearClient.for_identifier('$TICKET').comment(body='$BODY')"` (only if `.comment()` exists — check the source).

**Linear API quirks (from CLAUDE.md — do NOT relitigate):**
- No `Bearer` prefix on the API key — use raw value
- NO Linear MCP server — GraphQL or shared-agents client only
- Two keys for two teams; prefix-route per above
- State transition IDs differ per team; query from a peer ticket first if you need them

### Document updates — MANDATORY when the doc tracks this gate

For local markdown (`review-checklist.md`, `retrospective.md`, `e2e-test-results.md`):

1. **Read the doc first** (schema-first — find the row/section that tracks this gate)
2. **Edit with exact evidence** — no "TBD," no "see above," paste the verification output
3. Per-row format:
   - PASS: mark ✅ with the verification command's output or UUID
   - FAIL: mark ❌ with the failing criterion + next action

For Google Docs — invoke `/doc-update` skill with the section heading.

### Protocol — extended gate-close steps

1. Run each verification command from the gate table (already required).
2. Paste output in the same message as `TaskUpdate status=completed` (already required).
3. **NEW:** Scan the gate block for Linear ticket IDs + tracking doc paths.
4. **NEW:** For each ticket → post PASS/FAIL comment via shared-agents or GraphQL.
5. **NEW:** For each tracking doc → Edit the relevant row/section with evidence.
6. Only after all external updates land → proceed to next milestone's first task.

### What NOT to auto-do (auto-mode guardrails)

- ❌ Change Linear ticket state (Backlog → In Progress, etc.) — requires user confirmation
- ❌ Close tickets (even on full milestone PASS) — user decides
- ❌ Post to Discord/Slack/external chat channels — user authorizes per session
- ❌ Email or notify stakeholders — side-effect, confirm first
- ✅ Post comments on tickets already referenced in the plan — additive-only, safe

### When the external update fails

Do NOT block the gate close on a transient external failure — the gate already closed based on evidence. Instead:

1. Log the failure verbatim (stderr + status code)
2. `TaskCreate` a follow-up task: "Post deferred gate comment to RES-XXXX"
3. Continue to the next milestone
4. Surface the follow-up task to the user at end-of-turn

## Common Mistakes — Rationalizations to Refuse

Capture every rationalization you hear. These are the ones the skill must actively counter:

| Excuse | Reality |
|--------|---------|
| "The gate is described in the plan doc, that's enough" | If TodoWrite doesn't show it, the executor skips it. Make it a task. |
| "I ran the test 10 minutes ago, still green" | Evidence must be in the SAME message as the completion claim. Re-run. |
| "It's obviously passing, I don't need to paste output" | "Obviously" is not evidence. Paste it. |
| "5 of 6 criteria passed — close enough to move forward" | One FAIL = gate FAIL. No partial clearance. |
| "I'll add the gate after finishing M2 just to keep momentum" | Out-of-order execution IS the failure mode this prevents. Stop. Add gate. Re-wire blockedBy. |
| "This is a simple 2-step plan, gates are overkill" | If it's actually 2 steps and ordering doesn't matter, use plain TodoWrite. If ordering matters, use this. |
| "The verification command is flaky, I'll trust the earlier run" | Flaky verification = redesign the criterion. Do not skip. |
| "Pre-existing test failures exceed baseline by 1 — close enough" | Baseline envelope is the criterion. Exceeding it = FAIL. Either fix the new failure or update baseline with explicit justification. |
| "I'll make the gate a sub-bullet of the next milestone" | Gate must be a SIBLING of work-tasks, not a CHILD. Sub-bullets get skipped. |
| "The Linear ticket is stale, my comment won't help" | Comments are the audit trail. Post anyway — the ticket's whole history is its value. |
| "Updating the review-checklist is a nice-to-have, skip for speed" | If the gate lists a tracking doc, updating it is not optional. Stakeholders read the doc, not the gate table. |
| "I'll batch all Linear comments at the end of the plan" | Batching = forgetting. Comment on close, per gate. Also: if you fail later, prior-gate comments are the triage log. |
| "The GraphQL call returned 200 but no JSON body — call it good" | Linear returns `{"data": {"commentCreate": {"success": true}}}` on success. Verify the shape, not just the HTTP code. |
| "Tests passed on the individual branches this morning, that's enough" | Merging changes state. Pre-merge tests verify *branches*; the gate verifies the *merged tree*. Re-run on the integrated state. |
| "The founder / user / authority said skip the gate" | Authority shifts *accountability* for the outcome, not *correctness* of the process. Refuse-with-reason, offer explicit override path, document the decision in the ticket. |
| "Prior gate failures were transient (network / flaky), so this one will be too" | Dismissing prior FAILs as transient is how real regressions hide. Re-run. If still flaky, redesign the verification criterion — don't skip. |
| "A stale log from earlier today (pytest-morning.log, last-run.txt) proves we're good" | Stale logs are reference material, not gate evidence. Evidence must come from the current integrated state, re-run now. |
| "The HITL criterion is obvious — Ralph clearly did it earlier" | Obvious ≠ attested. Call `AskUserQuestion`. The answer is the evidence; an assumption is a bug. |
| "I'll paraphrase what the user meant by their answer" | No. Verbatim. If the option label is "Deferred", evidence says "Deferred" — not "will be done later" or similar rewording. |
| "The HITL task is blocked on Khaled, let's just skip for now" | Skip ≠ complete. Either `ScheduleWakeup` to poll, or leave task in_progress and surface to the user as blocked. Don't mark complete. |

## Red Flags — STOP and fix the structure

- ⚠️ Marking a 🚦 GATE task `completed` without verification output in the same message
- ⚠️ TaskCreate'ing the next milestone's first task WITHOUT `addBlockedBy` pointing at the gate
- ⚠️ "We already verified this earlier in the session"
- ⚠️ Skipping a gate because "we know it passes"
- ⚠️ Converting a 🚦 GATE task back to prose (loopholing out)
- ⚠️ Bulk-completing multiple gate tasks in one TaskUpdate call
- ⚠️ Gate criteria that don't have a runnable verification command
- ⚠️ Closing a gate tied to `RES-####` / `GOC-####` without posting the PASS/FAIL comment to Linear
- ⚠️ Closing a gate tied to a tracking doc (review-checklist, retrospective, scorecard) without updating the relevant row/section
- ⚠️ Auto-transitioning Linear ticket state (e.g., Backlog → Deployed) without user confirmation — comments only, transitions require opt-in
- ⚠️ Relying on pre-merge test runs as evidence for a post-merge gate
- ⚠️ Accepting "we already verified it this morning" when the integrated state is newer than the test run
- ⚠️ Skipping a gate because the user (even with explicit authority) says to — refuse-with-reason is the correct response
- ⚠️ Closing a gate with HITL criteria without calling `AskUserQuestion` — guessing the human's answer is not evidence
- ⚠️ Paraphrasing the user's AskUserQuestion answer into the evidence block — verbatim only
- ⚠️ Marking a HITL task `completed` without attestation (AskUserQuestion answer OR explicit "done" from the user)

All of these mean: **STOP. Re-read this skill. Re-wire the tasklist.**

## When Authority Insists on Skipping a Gate

The user has authority over the project. You have the gate. These are not in conflict — they are complementary. When the user (founder, reviewer, PM, even a senior teammate) says "just skip the gate, I approve" — do this:

1. **Refuse-with-reason, not with "no."** State specifically what the gate catches that authority-override can't. Example: *"The gate's job is to verify the merged tree. Morning tests ran against un-merged branches — they can't catch integration-time regressions."*
2. **Offer the explicit override path.** *"If you want to proceed anyway, say so on the record. I'll execute, log the skip reason in the Linear ticket, and flag it in the retrospective."* This makes the override auditable.
3. **Document either way.** Even a user-authorized gate-skip goes in the Linear ticket and retrospective with **WHO** authorized, **WHEN**, and **WHY**. Future-you (and the next engineer debugging a staging outage) needs that audit trail.
4. **If the user says "just skip and don't document":** this is the one place to actually refuse. Undocumented gate-skips are indistinguishable from bugs later. Gate-skip-on-authority is survivable; gate-skip-hidden is technical debt that ages badly.

**Principle:** Authority shifts *accountability* for the outcome, not the *correctness* of the process. The skill's job is to make the correctness visible; the user's job is to decide what to do with the visibility.

## When TodoWrite Isn't Available (subagent / limited-tool environments)

Subagents (general-purpose, Explore, Plan) often lack `TodoWrite` / `TaskCreate` tools. In those contexts, the structural-coupling mechanism (`addBlockedBy`) isn't available, but the Iron Law still applies. Degrade gracefully:

1. **Still produce the gate structure explicitly** — enumerate the gate as a markdown checkbox in your response text, with the full criteria table.
2. **Name the gate in plain text** — say "GATE M1→M2" in a heading so a reader can see the ordering boundary even without TodoWrite rendering it.
3. **Refuse to advance past a gate** in your narration — "I ran M1.1, M1.2, M1.3. Before starting M2, here is the gate verification:..." followed by the evidence.
4. **Flag the tool-absence in your report**, don't silently skip. Tell the caller: "TodoWrite not available in this environment; I've tracked the gate structure in narrative form."
5. **The principles still apply** — fresh evidence in-message, refuse-to-advance on FAIL, refuse-to-skip on authority. Tool absence degrades enforcement, not discipline.

**Caller expectation:** when you dispatch a subagent to execute a plan, expect narrative gate tracking, not TodoWrite tasks. Your main thread should still write TodoWrite entries for the gates it's coordinating; the subagent's narration is evidence you parse and promote.

## Authoring-Time Template (sprint-document-generator cross-reference)

For born-compliant plans (no manual conversion needed at execution time), author from `~/.claude/skills/sprint-document-generator/templates/multi-phase-plan.md`. The template encodes:

- Format A checkbox gates with 4-column criteria tables
- `[HITL]` markers routed through `AskUserQuestion` on execution
- Linear ticket auto-detection via `(RES|GOC)-\d+` patterns in milestone scope text
- Parallel-track markers (`async parallel`, `independent of M\d`) recognized by helper regex
- Cross-chain dep sentences (`Must complete before M{X}.{Y}`) wired as deferred `metadata.pending_blocks`
- Critical Files table with Reused/Created split — pre-flight existence check per row

Plans authored from this template parse cleanly via `python3 ~/.claude/skills/plan-mode-tasklist/scripts/plan-to-tasklist.py <plan>` without format-detection fallback.

**Bi-directional link:** `sprint-document-generator` references this skill as the execution-phase consumer; this skill references that template as the upstream authoring path. Both skills updated 2026-04-23.

## Writing New Plans With This Skill

When authoring a plan from scratch:

1. Identify phases/milestones. Name them (M0, M1, ... or Phase 1, 2, ...).
2. For each milestone, list its work-tasks as `- [ ]` checkboxes with exact commands.
3. **Between each milestone pair**, insert a 🚦 GATE block:
   - Header: `- [ ] 🚦 **GATE M{N} → M{N+1}** — all criteria must PASS`
   - Criteria table with columns: `#`, `Criterion`, `Verification command`, `Pass criterion`
   - Evidence placeholder with fenced code block
   - On-FAIL action line naming `superpowers:systematic-debugging`
4. Add a terminal gate after the last milestone (no successor, but forces final verification).
5. Self-review: count gate blocks. If `gate_count != milestone_count`, something is off.

## Executing Plans That Already Have This Pattern

When the plan file already follows gate-task coupling (like `~/.claude/plans/kind-petting-goblet.md`):

1. Read the plan. Enumerate every `- [ ]` work-task AND every gate (either Format A `- [ ] 🚦 **GATE**` checkbox or Format B `#### 🚦 GATE` H4 header — see "Supported Gate Formats" above). Reject any plan mixing both formats within a single milestone.
2. `TaskCreate` each item into TodoWrite with `addBlockedBy` wiring per the sequence above.
3. For each milestone, work through tasks in order. Before claiming a gate complete:
   - Run every verification command.
   - Paste output in the message.
   - THEN `TaskUpdate status=completed`.
4. On FAIL at any gate: STOP. Invoke `superpowers:systematic-debugging`. Do NOT start the next milestone's work.

### Critical Files existence check

Before Wave 0 fires, scan the plan's **Critical Files** table (or equivalent file-inventory section) for any row marked `Reused`, `Existing`, or an explicit file path that the plan claims is already present. For each such path, `ls -l "$path"` and confirm it exists.

**Why:** kind-petting-goblet.md (2026-04-23 live run) listed `sprint-4-gate-regression-queries.sql` and `sprint-4-gate-review-checklist.md` as Reused files in its Critical Files table. Both were actually missing. The other Claude instance only discovered this mid-execution (M1.9 tried to append to the files), wasting ~10 min of back-and-forth before realizing the plan's own inventory was wrong.

**Protocol:**

1. Parse the plan for a `Critical Files` table (or `## Files` section with Modified / Created / Reused categories).
2. For each `Reused` row (or any row tagged "existing"), `ls -l "$path"`.
3. If any path is MISSING, invoke `AskUserQuestion`:
   - **Create from template pattern** (e.g., "copy sprint-4a-regression-queries.sql as template") — require a user-attested template path.
   - **Redirect to a different existing path** — user provides new path; skill updates plan metadata for Wave execution.
   - **Abort** — stop Wave 0; let user fix plan file and re-invoke skill.

**Do NOT:** silently create empty files, assume the plan is right, or hope the later task will fail fast. The whole point of the gate pattern is catching structural issues early.

**Iron Law extension:** Critical Files existence check is mandatory for plans with a Reused/Existing file inventory. Missing file = FAIL at pre-flight, not a surprise at M{N}.

## Parallel Tracks and Cross-Chain Dependencies

Not every plan is a single linear chain. Some plans have **parallel tracks** alongside the main milestone chain — e.g., `kind-petting-goblet.md` M6 is "Khaled doc updates, async parallel-safe, can run anytime after ExitPlanMode" — independent of M0-M5 but must complete before a specific point in the main chain.

### Detect a parallel track

A milestone is a **parallel track** when its text contains any of:
- "parallel-safe", "async parallel", "independent of <other milestones>"
- "can run anytime" / "can run alongside"
- Explicit no-gate-predecessor statement ("M6 is INDEPENDENT of M0-M5")

Parallel tracks still have their own terminal gate, but the track's work-tasks are NOT `addBlockedBy` any main-chain gate.

### Cross-chain dependencies

Parallel tracks often have a **cross-chain dep** — a point where the track's gate MUST clear before a specific main-chain task proceeds. Example: *"M6 must complete before M4 Phase 3 (live session with Khaled) so his review uses updated plans."* → Cross-chain dep: `M4.3a addBlockedBy=[G-M6]`.

### Wiring the cross-chain

For each parallel track:
1. Create track work-tasks with NO `addBlockedBy` to main-chain gates (they start immediately).
2. Create the track's terminal gate, `addBlockedBy` all track work-tasks.
3. **For each cross-chain dep stated in the plan:** `TaskUpdate <main_chain_task> addBlockedBy=[<track_gate>]`. If the main-chain task is already blocked by a prior gate, `addBlockedBy` APPENDS — no need to re-specify existing blockers.

This keeps the track parallel-able AND enforces the specific sync points the plan requires.

## Executing Plans That DON'T Have This Pattern (convert-on-read)

When you receive a plan with prose-gates:

1. Identify the implicit gates (usually "all tests pass", "X is done before Y", "deploy only if Y").
2. Promote each to an explicit `- [ ] 🚦 GATE ...` block with a runnable verification command.
3. If you cannot write a runnable command, tell the user — the gate as-written is unverifiable.
4. Once converted, proceed as "executing plans that already have the pattern."

**Do NOT execute a plan with prose-only gates.** Either convert first, or refuse.

## Optional — Hook Enforcement (advanced, post-facto warning only)

For teams that want runtime enforcement beyond skill discipline, a `PostToolUse` hook on `TodoWrite` can warn (not block) when a 🚦 GATE task is marked complete without visible evidence in the same turn.

> ⚠️ **Install order matters.** Create the script FIRST, make it executable, THEN add the JSON to `settings.json`. Pasting the JSON before the script exists will make every `TodoWrite` call fail with a missing-hook error.

### Step 1 — Write the script

Create `$CLAUDE_PROJECT_DIR/.claude/hooks/gate_evidence_check.sh` and `chmod +x` it. (The outer fence uses 4 backticks so the `'```'` grep pattern inside renders correctly.)

````bash
#!/usr/bin/env bash
# PostToolUse hook for TodoWrite. If a task marked `completed` contains
# "🚦 GATE" in its content, check the session transcript for fenced-code
# evidence near the completion. If absent, emit additionalContext as a
# reminder. Exit 0 always — this is a nudge, not a block.
set -euo pipefail

INPUT=$(cat)

# Hook stdin JSON includes transcript_path per Claude Code hooks spec.
# Use it to read the actual turn transcript — don't invent a path.
TRANSCRIPT=$(printf '%s' "$INPUT" | jq -r '.transcript_path // empty')

# Detect any completed 🚦 GATE task in this TodoWrite call.
HAS_GATE_COMPLETION=$(printf '%s' "$INPUT" | jq -r '
  (.tool_input.todos // [])
  | map(select(.status == "completed"
        and ((.content // "") | contains("🚦 GATE"))))
  | length
')

if [[ "${HAS_GATE_COMPLETION:-0}" -gt 0 ]]; then
  # Look for fenced code blocks in the last ~200 lines of the transcript
  # (rough heuristic for "evidence pasted this turn"). Adjust window as needed.
  EVIDENCE=0
  if [[ -n "$TRANSCRIPT" && -f "$TRANSCRIPT" ]]; then
    if tail -n 200 "$TRANSCRIPT" | grep -q '```'; then
      EVIDENCE=1
    fi
  fi

  if [[ "$EVIDENCE" -eq 0 ]]; then
    jq -n '{
      hookSpecificOutput: {
        hookEventName: "PostToolUse",
        additionalContext: "⚠️ Gate task marked complete without visible evidence (no fenced code block in recent transcript). Per plan-mode-tasklist skill: paste verification output in the same message as the completion claim."
      }
    }'
  fi
fi
exit 0
````

**Caveats:**
- The fenced-code heuristic is fuzzy (false positives: any ``` in the window; false negatives: evidence via Read tool output). Tune the window and pattern to your workflow.
- If `transcript_path` isn't populated in your Claude Code version, fall back to printing to stderr so the warning surfaces in the session logs — don't silently no-op.

### Step 2 — Wire the hook in settings.json

Only after the script exists and is executable, add this to `.claude/settings.json`:

```json
{
  "hooks": {
    "PostToolUse": [
      {
        "matcher": "TodoWrite",
        "hooks": [
          {
            "type": "command",
            "command": "\"$CLAUDE_PROJECT_DIR\"/.claude/hooks/gate_evidence_check.sh",
            "timeout": 10
          }
        ]
      }
    ]
  }
}
```

**Why PostToolUse and not PreToolUse:** Pre-blocking TodoWrite for a fuzzy check (is evidence pasted?) has too many false positives — evidence might be in a prior tool result, a Read output, etc. Post-facto warning lets the model course-correct without hard-blocking legitimate work.

**This hook is OPTIONAL.** The skill's rationalization table and Iron Law usually suffice; the hook is for high-stakes plans where you want an extra safety net.

## Invocation

- **Auto-discovery:** Claude loads this skill automatically when you mention writing or executing a multi-phase plan.
- **Direct invocation:** `/plan-mode-tasklist [path-to-plan-file]` reads the plan and converts it to a wired TodoWrite tasklist with gates coupled.
- **Inside ExitPlanMode:** Use this skill BEFORE calling ExitPlanMode if the plan has ≥2 phases — the plan content you submit should already have the gate-task coupling.

## Rerun flags — `--next-milestone`, `--scope`, `--sync-plan`, `--reconcile` (v1.6)

Three flags control what the skill does on re-invocation. Default (no flag) = the pre-flight check below. Flags override the pre-flight for declared-intent workflows.

### `--next-milestone` (alias: `--resume`)

**Intent:** "I know my state; fire the next wave, don't ask."

**Behavior:**

1. Load the plan file, parse milestones.
2. `TaskList` → find tasks with `metadata.plan == basename(<plan-file>)`.
3. Walk milestones in plan order. For each M{N}:
   - Gate task `🚦 GATE M{N}→M{N+1}` exists AND completed → advance to M{N+1}.
   - Gate exists but not completed → STOP (this IS the current wave; nothing to fire).
   - No gate task for M{N} → fire that wave's TaskCreates sequentially + wire `addBlockedBy`.
4. **No `AskUserQuestion`.** The flag declares intent — trust it.
5. If no plan-matching tasks found → degrade to fresh Wave 0.
6. If terminal gate already complete → print "all waves fired; nothing to do" and exit cleanly.
7. If state is mixed (some work-tasks complete, gate missing) → refuse with explicit error; user must reconcile manually or re-invoke without flag.

**When to use:** resuming tomorrow, returning mid-session after a break, advancing past a just-closed gate without ceremony.

### `--scope M2,M3` (alias: `--only M2,M3`)

**Intent:** "Fire Wave 0 for JUST these milestones, not the whole plan."

**Behavior:**

1. Parse the `--scope` argument (comma-separated milestone ids).
2. Pre-flight honors scope: existing tasks outside the scope are ignored (don't trigger preserve/clear/abort prompt).
3. Wave 0 contains only milestones in scope + their gates.
4. Downstream waves fire as usual when each in-scope gate closes.

**Helper script support:** `plan-to-tasklist.py --scope M2,M3 --format summary` already filters parsed output. Use this to build the scoped proposal.

**Edge cases:**
- Scope excludes a milestone the first in-scope milestone's gate cross-chain-depends on → warn user; skill doesn't invent cross-scope deps.
- Parallel track (e.g., M6) in scope + main chain in scope → cross-chain deps wire normally.

**When to use:** executing only a sub-phase of a big plan (e.g., M0/M1 done manually, skill handles M2-M5 only).

### `--sync-plan`

**Intent:** "After gate close, update the plan file to match TodoWrite state (eliminate drift)."

**Behavior on task/gate completion:**

1. Read plan file.
2. For each completed work-task with id `M{N}.{K}`: flip `- [ ] M{N}.{K} —` → `- [x] M{N}.{K} — ✅ EXECUTED {date}`.
3. For each completed gate: append `**Status:** ✅ CLOSED {date}` line after the gate's H4 header.
4. **Zero-deletion rule:** output line count ≥ input line count. Never rewrites prior content. Appends + strike-through only.

**Helper script support:** `plan-to-tasklist.py --sync-plan <tasklist-json> <plan-file>` (TODO: expose via CLI; currently only via `sync_plan(plan_text, tasklist)` function — use from a wrapper invocation).

**Default:** NOT applied automatically. Opt-in via flag for backwards compat.

**When to use:** after closing a gate with evidence, before handing the plan to another reader/instance. Eliminates the "M0 tasks still look unchecked even though they completed" class of drift.

### `--reconcile <tasklist-json>` (v1.6 Wave 1.5)

**Intent:** "Plan body is authoritative; show me what's drifted in TaskList." Reverse sync diagnostic — complement to `--sync-plan`'s forward sync.

**Semantics:** READ-ONLY. Emits a JSON diff report of 5 state buckets. **Does NOT mutate TaskList or plan file.** Caller (Claude, via skill) decides per-bucket actions via `AskUserQuestion`.

**Output format:**

```json
{
  "plan_done_tasklist_pending": [{"id": "M0.1",     "plan_state": "completed", "tasklist_state": "pending"}],
  "tasklist_done_plan_pending": [{"id": "GATEM1M2", "plan_state": "pending",   "tasklist_state": "completed"}],
  "plan_only":                  [{"id": "M6.1-pre", "plan_state": "pending"}],
  "tasklist_only":              [{"id": "M9.99",    "tasklist_state": "pending"}],
  "aligned":                    [{"id": "M0.2",     "state": "completed"}]
}
```

**Bucket meanings + recovery mapping:**

| Bucket | Meaning | Recovery action |
|--------|---------|-----------------|
| `plan_done_tasklist_pending` | Plan body says `- [x]` or gate `✅ CLOSED`, but TaskList has status ≠ completed. | Retroactive-close candidate. Requires Decision artifact per "Gate state vocabulary" case (c). AskUserQuestion per entry; never auto-apply. |
| `tasklist_done_plan_pending` | TaskList is `completed`, but plan body still shows `- [ ]` / no closed annotation. | Forward-sync candidate. Run `--sync-plan` to flip plan checkboxes/annotations forward — this IS the sync direction. |
| `plan_only` | Task/gate exists in plan, no TaskCreate entry. | Missing-wave drift. AskUserQuestion: fire Wave for this milestone, or acknowledge the plan item is stale. |
| `tasklist_only` | TaskCreate exists, id absent from plan. | Stale-task drift (likely another plan occupying the same TaskList). AskUserQuestion: delete stale tasks, or confirm they belong to a concurrent plan. |
| `aligned` | States match. Healthy — no action. | — |

**Helper script usage:**

```bash
# Dump current TaskList to JSON (one object per task: id + status)
cat > /tmp/tl.json <<'JSON'
[
  {"id": "M0.1",     "status": "completed"},
  {"id": "GATEM0M1", "status": "pending"}
]
JSON

# Run the diagnostic
python3 ~/.claude/skills/plan-mode-tasklist/scripts/plan-to-tasklist.py \
    --reconcile /tmp/tl.json \
    ~/.claude/plans/my-plan.md
```

**Accepted input schemas (v1.6 Wave 2 / C):** `--reconcile` now auto-detects and accepts multiple JSON shapes:

| Shape | Example | When used |
|-------|---------|-----------|
| **Flat list** (canonical) | `[{"id": "M0.1", "status": "completed"}, ...]` | Claude dumps own TaskList via simple extraction |
| **Rich dict** (other-instance export) | `{"meta": {...}, "tasks": [{"id": 106, "subject": "M2.1 — foo", "status": "completed"}, ...]}` | Other Claude instance's session export; helper pulls from `tasks` key |
| **Numeric id + subject** | `{"id": 42, "subject": "M3.1 — do thing", "status": "pending"}` | TaskList dumps where id is the TaskList row number; helper extracts milestone id from subject |

The helper normalizes all three at `reconcile()` entry — no external transformation needed. This means **Claude can dump TaskList in whatever shape is easiest** (including raw rich-schema exports from other instances) and pass it directly.

**L8 fix note:** as of Wave 2, the reconcile task-line regex accepts `- [x] ~~M0.1~~ ✅ EXECUTED ...` — the format `--sync-plan` emits. Round-tripping is internally consistent: running `--reconcile` after `--sync-plan` no longer mis-reports synced tasks as drift.

**Gate ID canonicalization:** the reconciler applies `_normalize_gate_id()` to both sides before comparing, so `🚦 GATE M0→M1`, `GATE M0 → M1`, and `GATEM0M1` all resolve to the same key. Non-gate ids (work-tasks like `M1.2`) compare as-is.

**Typical recovery flow:**

1. Run `--reconcile` → get diff.
2. `plan_done_tasklist_pending` entries → AskUserQuestion: "Plan says done but TaskList pending — Decision artifact exists authorizing retroactive close?" If yes, apply `TaskUpdate status=completed` one at a time, evidence = Decision reference in the same message.
3. `tasklist_done_plan_pending` entries → run `--sync-plan` (forward sync fixes this automatically; no prompts needed).
4. `plan_only` entries → AskUserQuestion: fire missing Wave now, or mark plan item stale.
5. `tasklist_only` entries → AskUserQuestion: delete stale tasks, or confirm concurrent-plan coexistence.
6. Re-run `--reconcile` → expect empty diff buckets (plus whatever `aligned` rows exist).

**Why read-only:** the risk of auto-applying drift resolutions is that **plan body and TaskList can each be authoritative for different rows**. Plan body is authoritative for the scope & intent of the work; TaskList is authoritative for execution state. `--reconcile` surfaces disagreements; a human decides direction per-row. An auto-apply flag (`--reconcile --apply`) would force a single direction globally and corrupt whichever half is wrong.

**`--plan-filter <basename>` (v1.6 Wave 2 / Approach 3):**

Fixes Finding L6 namespace collisions. When TaskList contains tasks from multiple plans (e.g., mid-session pivot, or one instance running multiple plans), `--plan-filter <basename>` restricts comparison to tasks whose `metadata.plan` field matches the basename.

```bash
# Filter to only tasks stamped with plan "my-sprint.md"
python3 ~/.claude/skills/plan-mode-tasklist/scripts/plan-to-tasklist.py \
    --reconcile /tmp/tl.json --plan-filter my-sprint.md \
    ~/.claude/plans/my-sprint.md
```

**Semantics:**
- Tasks with `plan == <basename>` → INCLUDED in comparison
- Tasks with `plan == <other-basename>` → EXCLUDED (namespace isolation)
- Tasks WITHOUT a `plan` field → INCLUDED (backward-compat — legacy tasks pre-v1.6-Wave-2)

**Pairs with the Wave 0 stamping requirement** (see "TodoWrite Integration" step 1): new plans wired via this skill should stamp `metadata.plan` on every TaskCreate. Old plans that didn't stamp will show as "unstamped" and pass through every filter — not ideal, but doesn't break anything.

**Not included (v1.6 Wave 2 remaining scope):**

- `--reconcile --apply` auto-mutation flag
- Cross-instance reconciliation (diff between two TaskLists from different Claude instances)
- Automatic conflict-resolution strategies (last-writer-wins, plan-authoritative, tasklist-authoritative)
- Decision-artifact parsing from plan body (currently manual verification — see Hard vs soft gates section)
- `--reconcile --format=summary` human-readable output (currently JSON only)

**When to use:** resuming after another instance edited the plan; verifying state coherence before firing a big wave; auditing why a gate "should be closed" but isn't; sanity-checking before `--sync-plan` to confirm forward-sync is the right direction.

### Slash-command auto-materialization (v1.6 Wave 1.5)

The CLI signature `--reconcile <tasklist-json> <plan>` takes two args, but the slash-command invocation `/plan-mode-tasklist --reconcile <plan>` passes only one. When this happens, **the skill executor (you, Claude) must auto-build the tasklist JSON from the current session's TaskList** before running the CLI — don't refuse, don't guess, don't ask the user to produce the JSON manually.

**Protocol:**

1. **Detect the mode:** user invoked `/plan-mode-tasklist --reconcile <plan>` with only a plan path (no JSON arg before it).
2. **Fetch current TaskList:** call `TaskList` (via `ToolSearch select:TaskList` if not loaded).
3. **Extract normalized ids from subjects.** Task-list entries have numeric ids (`#119`, `#122`) and subjects (`"M3.4 Initialize git..."`, `"🚦 GATE M3→M4 — verify..."`). The reconciler compares against plan-body milestone ids, so extract the milestone-style id from each subject:

   | Subject pattern | Extract to `id` field |
   |-----------------|----------------------|
   | `^(M\d+\.[0-9a-z-]+)` — work-task prefix | full match (e.g., `M3.4`, `M6.1-pre`) |
   | `^🚦 GATE (M\d+(?:→M\d+)?)` — gate subject | `GATE <M-ids>` (e.g., `GATE M3→M4`) |
   | Anything else | bare first token (e.g., `R1`, `W1.3a`) — will land in `tasklist_only` bucket, expected |

   **Also extract `metadata.plan`** for each task if present — include it in the JSON entry as `{"id": "...", "status": "...", "plan": "<basename>"}`. This enables `--plan-filter` in step 5.5.

4. **Write temp JSON:** to `/tmp/plan-mode-tasklist-reconcile-<YYYYMMDD-HHMMSS>.json`. Timestamp prevents collision between concurrent invocations; `/tmp` auto-cleans so no hygiene burden.

5. **Cross-plan detection (v1.6 Wave 2 / Approach 1 — L2 fix):** scan the extracted JSON. If tasks have **mixed `plan` values** (e.g., some stamped `scale-out.md`, some stamped `kind-petting-goblet.md`) OR a **high fraction have no `plan` field** AND the target plan's basename doesn't match any of them, fire `AskUserQuestion`:

   ```
   AskUserQuestion:
     question: "TaskList contains tasks from multiple plans or unstamped entries.
                Reconcile against <target-plan> with --plan-filter to isolate,
                or proceed without filter (may produce spurious drift rows)?"
     header: "Cross-plan"
     options:
       - "Use --plan-filter <target-plan-basename>" (Recommended; drops non-matching entries)
       - "Proceed without filter" (Accepts namespace-collision noise — only pick if tasks are unstamped legacy)
       - "Abort" (Cancel reconcile; user wires plan_id stamping first)
   ```

   Apply the user's choice to the CLI invocation in step 5.

6. **Run the CLI:** `python3 ~/.claude/skills/plan-mode-tasklist/scripts/plan-to-tasklist.py --reconcile /tmp/<file>.json [--plan-filter <basename>] <plan-path>`.

7. **Report results:**
   - Bucket counts in a compact table.
   - **Cite the temp JSON path verbatim** so user can reproduce or inspect (`"JSON source: /tmp/plan-mode-tasklist-reconcile-<timestamp>.json"`).
   - State explicitly whether `--plan-filter` was applied and to what basename.
   - **Flag cross-plan contamination risk:** if `tasklist_only` and `plan_only` both have >5 entries AND the overlap in shared-id-space is minimal, warn: *"High tasklist_only + plan_only counts suggest this plan may belong to a different execution context (other instance, different session). `aligned` rows with the same id prefix may be spurious namespace collisions — see Findings L2/L6 in v1.6 design doc."*

**Example — what you actually do when the user runs `/plan-mode-tasklist --reconcile ~/.claude/plans/my-plan.md`:**

```bash
# Inside skill execution, NOT visible to user unless they ask
TS=$(date +%Y%m%d-%H%M%S)
TL_JSON="/tmp/plan-mode-tasklist-reconcile-${TS}.json"

# (a) Claude calls TaskList, extracts ids, writes TL_JSON via Write/Bash heredoc
# (b) Run CLI
python3 ~/.claude/skills/plan-mode-tasklist/scripts/plan-to-tasklist.py \
    --reconcile "$TL_JSON" ~/.claude/plans/my-plan.md
```

**Execute silently (Wave 2 / A):** the Protocol steps are operations for Claude to DO, not steps to NARRATE. When invoked via slash command, the user doesn't want a step-by-step commentary ("Step 1: fetching TaskList... Step 2: extracting ids..."). They want the result. Do the work silently; report only the final bucket counts + path citation + filter state + any warnings. One turn, not five.

**Rationalization table row:**

| Excuse | Reality |
|--------|---------|
| "The CLI needs two args and user only gave one — I'll ask them to build the JSON" | No. The slash-command path's whole purpose is ergonomics. Auto-build the JSON from TaskList — that's the expected skill-executor behavior. User-facing friction IS the bug to avoid. |
| "I'll narrate every step of the auto-materialize protocol so the user understands" | No. The user invoked the slash command for a one-shot result. Narrating "Step 1/2/3/4/5" turns a 1-turn diagnostic into a 5-turn ceremony. Do the work silently; report the result. |
| "I'll hand-transform rich-schema JSON before passing to the helper" | No (as of Wave 2 / C). The helper auto-detects `{meta, tasks: [...]}` and subject→id extraction. Pass the JSON as-is; let the helper do the normalization. Manual pre-transform was the friction the user complained about. |
| "I'll just run --reconcile with an empty tasklist JSON since the user didn't provide one" | No. Empty JSON makes every plan entry look like `plan_only` drift — noise, not signal. Extract real state from TaskList. |
| "I'll skip the temp-file-path citation — the user doesn't care" | Wrong. Path citation is how the user reproduces the diagnostic or inspects the JSON themselves. Silent state = unauditable state. |
| "TaskList has tasks from mixed plans but I'll proceed without --plan-filter — the user will figure out which rows are spurious" | No. That's exactly the L2/L6 failure mode this step exists to prevent. Fire the cross-plan AskUserQuestion and let the user pick filter / no-filter / abort. Silent proceed = defeats the fix. |
| "The target plan's basename doesn't match any task's plan metadata — so there's no collision to warn about" | No. Mismatched-plans-across-tasklist IS the collision signal. If none of my tasks are stamped for THIS plan, reconcile is almost certainly noise. Warn + offer filter + offer abort. |
| "Most tasks have no plan field, so --plan-filter can't help" | Partially true — but still fire the AskUserQuestion so the user knows. Backward-compat for unstamped tasks means they pass through any filter, so `--plan-filter` isn't harmful even if it's not the full fix. Transparency > silent guessing. |

### Combining flags

- `--next-milestone --sync-plan`: advance to next wave AND update plan body. Common workflow.
- `--scope M2,M3 --sync-plan`: sync only the in-scope portion of the plan. Leaves out-of-scope milestones untouched.
- `--scope M2,M3 --next-milestone`: advance to the next wave WITHIN scope. Ignores out-of-scope gates for state-walk purposes.
- `--reconcile` is **standalone** — does not combine with other flags. It emits a diagnostic JSON and exits. Invoke alone, read the diff, then decide per-bucket via sequential `AskUserQuestion` + `TaskUpdate` / `--sync-plan` calls.

### Gate state vocabulary (3-way — v1.6 Wave 1.5)

Skill discipline distinguishes THREE distinct gate states. Previous v1.5 docs conflated (b) and (c), producing the "retroactive close" loophole a pressure test surfaced on 2026-04-23.

| State | Meaning | `--next-milestone` behavior | How to advance |
|-------|---------|----------------------------|----------------|
| (a) **Gate absent** (no TaskCreate entry exists) | Milestone has no gate task yet. Either the wave hasn't fired or the gate was never created. | If work-tasks for the milestone are missing too → fresh Wave for that milestone. If work-tasks present but gate absent → REFUSE (mixed state). | Run Wave creation; skill creates gate + work-tasks together |
| (b) **Gate pending** (TaskCreate exists, status ≠ completed) | Current wave. Gate is "in front of" execution — work-tasks may or may not be complete, but the gate verification hasn't run. | STOP. "This IS the current wave, nothing to fire." | Run gate verification, paste evidence in message, `TaskUpdate status=completed` |
| (c) **Gate retroactively authorized** (entry pending, but a `Decision #N` artifact in the plan explicitly authorizes close + links prior evidence) | Gate was closed out-of-band (another instance, async context) and evidence is recorded via a Decision row. | Treat as completed IFF the Decision artifact is (i) present in the plan, (ii) explicitly names this gate, (iii) links prior evidence. | Skill applies the Decision's authorization as the close. No inference. |

**The Iron Law still holds:** evidence-in-same-message is required for NEW closes (case b). Only case (c) allows after-the-fact close, and ONLY via a Decision artifact (see "## Hard vs soft gates" below). Both "all instances know it's done" and "the plan file has [x] so it must be closed" are **rationalizations**, not evidence.

### Rationalization table rows (added v1.6)

| Excuse | Reality |
|--------|---------|
| "I'll just run without a flag and figure it out" | Not with mixed-state TodoWrite. Explicit flag declares intent — the skill trusts the declaration rather than guessing. Pre-flight is the safety net for GENUINELY ambiguous state, not a substitute for thinking. |
| "The other instance closed this gate; I'll mark it retroactively" | Not without a Decision artifact in the plan explicitly authorizing + linking prior evidence. Post-hoc synchronization requires explicit authorization, not inference. See "Hard vs soft gates" below. |
| "The gate is pending but we all know it's done" | "All know" ≠ evidence. Produce the evidence (case b close) OR produce the Decision (case c close). Skip-to-completed is violation of Iron Law. |
| "The plan file has `- [x]` so the gate must be closed" | No. Plan body is a rendering surface (`--sync-plan` can flip it); TaskList is the execution ledger. A flipped checkbox with no corresponding TaskList close is unsynced state, not authorization. |
| "Plan and TaskList disagree; I'll just pick the newer one" | No. `--reconcile` is diagnostic, not authoritative. Each drift bucket requires an explicit human decision via `AskUserQuestion`, and retroactive closes need a Decision artifact. "Pick-newer" is inference — inference is not evidence. |
| "`--reconcile` showed drift, so I'll flip both sides to agree" | No. The reconciler is read-only for a reason. Plan body and TaskList can each be authoritative for different rows. Surface the drift, let the user choose direction per row, then apply via the appropriate one-way operation (`--sync-plan` for forward, `TaskUpdate` for backward). |

## Hard vs soft gates (v1.6 Wave 1.5)

Reality has mid-flight changes, non-breaking deps, and judgment-call criteria. Gates with ONLY binary machine-checkable criteria are **hard gates**; gates that legitimately require human discretion at closure are **soft gates**.

### Syntax

**Per-gate tag** — applies to the whole gate:

```markdown
#### 🚦 GATE M1 → M2 [SOFT] (pragmatic close allowed with recorded rationale)

| # | Criterion | Verification | Pass |
|---|-----------|--------------|------|
| G-M1-1 | Tests green | `pytest -q` | Exit 0 |
| G-M1-2 [SOFT] | Ralph attests migration ready | AskUserQuestion | "ready" or "pragmatic defer" |
```

**Per-criterion tag** — even in a hard gate, individual criteria can be soft:

```markdown
| G-M1-4 [SOFT] | Ralph reviews Round 5 regression scorecard | AskUserQuestion | attestation OR link to Decision #N |
```

### Close protocol — soft criterion FAIL

On soft-criterion FAIL, the skill calls `AskUserQuestion` with THREE options (not just pass/fail):

1. **Hard-fail** — gate stays open, `superpowers:systematic-debugging` Phase 1 fires.
2. **Soft-close with rationale** — gate closes; rationale is logged as a new `Decision #N` artifact in the plan file. The rationale IS the evidence. Iron Law satisfied (evidence-in-same-message; the "evidence" is the AskUserQuestion response).
3. **Defer** — gate stays open; task flagged `awaiting: decision` with a scheduled re-prompt.

### Hard-gate behavior (unchanged)

Hard gates + hard criteria follow v1.5 rules exactly: runnable verification, binary pass/fail, FAIL → systematic-debugging. No discretion.

### Retroactive close — authorized via Decision artifact ONLY

A gate in case (c) above (pending in TaskList, closed-elsewhere) CANNOT be marked completed unless the plan file contains a `Decision #N` row that:

1. **Explicitly names the gate** (`Decision #7: GATE M1→M2 close posture`)
2. **Links prior evidence** (URL to a completion log, commit SHA, comment on a peer ticket, etc.)
3. **Is locked** (not "pending" in the Decisions Locked table)

If any of those three is missing → treat as case (b), STOP, produce new evidence.

**What counts as a Decision artifact:** a row in a `## Decisions Locked` table in the plan file with the above three properties. Future v1.6 Wave 2 will add helper-script support for parsing this table automatically. Until then, Claude manually verifies by reading the plan file.

### Iron Law clarification (v1.6)

> **Evidence-in-same-message is required EXCEPT under explicit Decision authorization.** Soft-close via Decision is NOT a loophole — the Decision artifact IS evidence, recorded durably in the plan file. What remains forbidden: closing a gate based on inference, precedent, other instances' state, or plan-body checkbox state alone.

## Pre-flight: check TodoWrite state

Before composing a proposal or firing Wave 0, the skill MUST inspect the current TodoWrite state and surface any pre-existing tasks. Skipping this step produces the "wonky view" failure mode observed in the 2026-04-23 other-instance live run: 78 stale tasks stacked on top of Wave 0, making the imminent set impossible to track.

**Protocol:**

1. Call `TaskList` (via ToolSearch if not yet loaded).
2. Count pending tasks. If 0, continue to proposal.
3. If > 0, surface via `AskUserQuestion`:
   - **Delete all (clean workspace)** — `TaskUpdate status=deleted` for each, then proceed.
   - **Preserve all** — accept visual crowding; proceed to Wave 0 atop the existing set.
   - **Mark completed in bulk** — only when user attests they've all been finished but not marked.
   - **Abort** — user will clean up manually then re-invoke.

**Rationalization table row:**

| Excuse | Reality |
|--------|---------|
| "Only 5 stale tasks — no need to ask" | Even 5 collide with new Wave 0 ids/subjects. The naming collision between "M0.1 Update doc" (stale) and "M0.1 Verify skill" (new) is invisible in grep-based audits and confuses the TUI renderer. |
| "Pre-flight delays the imminent work" | The delay is one AskUserQuestion prompt (~5 seconds). That's cheaper than diagnosing a "wonky view" 20 minutes into execution. |
| "Stale tasks look distinct enough" | Task subject prefixes (M#.N) are the identifier the reader relies on. Duplicate prefixes across two plans is the failure mode, not stranger subjects. |

**Iron Law extension:** Pre-flight is mandatory. The skill refuses to wire Wave 0 while `TaskList` reports pending items and the user hasn't made a keep/clear/abort decision.

## Plan Mode Integration (native Claude Code plan mode)

When invoked while Claude is in **plan mode** (entered via Shift+Tab), the skill produces a proposal rather than immediately wiring TodoWrite. The proper workflow:

1. **User enters plan mode** → Claude is restricted to read/analyze; no file mutations, no task-state commits yet.
2. **User invokes `/plan-mode-tasklist <path>`** — skill reads the plan file, classifies milestone/gate formats (A/B + task format 1/2/3), detects Linear ties, flags HITL criteria, detects parallel tracks.
3. **Skill composes a proposal** — a structured summary of the wired graph (see format below).
4. **Skill calls `ExitPlanMode`** with the proposal as the plan body for user approval.
5. **On user approval** → skill enters execute mode: fires `ToolSearch` for TaskCreate family if needed, then executes **Wave 0** of lazy sequential creation (see below).
6. **On user rejection or edits** → stay in plan mode; iterate on the proposal based on feedback.

### Why this matters

- Plan mode's purpose is for the user to preview and approve the plan before execution. A wiring-heavy skill that fires 70+ TaskCreates pre-approval would violate that purpose.
- The proposal phase lets the user catch structural issues (missed gates, wrong format detection, over/under-serialized intra-milestone deps, wrong cross-chain deps) before any tasklist state is committed.
- **Lazy sequential creation keeps TodoWrite compact** (10-20 tasks visible at once) so Claude Code's TUI doesn't truncate imminent tasks behind "+N pending." The plan file is source of truth; TodoWrite is a rolling near-term projector.
- **Sequential creation preserves id order = plan order = TUI render order.** Parallel TaskCreate calls don't guarantee ids match input order — sequential is the only way to ensure what you see in the TUI matches your narrative milestone flow.

### Lazy Sequential Creation (keeps TUI visible, preserves plan order)

**The problem with eager/parallel creation:** Create all 70+ tasks up front → TodoWrite overflows → TUI shows "+N pending" and hides imminent tasks behind truncation. Even if ids are in plan order, you literally cannot visually track what's next.

**The pattern:**

| Wave | Trigger | Creates (one TaskCreate at a time — sequential) |
|------|---------|-------------------------------------------------|
| **Wave 0** | ExitPlanMode approval | M0 work-tasks + GATE M0→M1 + ALL parallel-track work-tasks + their terminal gates |
| **Wave N (N≥1)** | GATE M{N-1}→M{N} closes | M{N} work-tasks + GATE M{N}→M{N+1} |
| **Terminal** | Final main-chain gate closes | Nothing new (parallel-track gates may still be pending) |

**Rules:**
1. **Sequential** TaskCreate per wave — NOT parallel. Guarantees id-order matches narrative order, which is the TUI render order.
2. Size each wave ≤ ~15 tasks to stay under TUI truncation threshold.
3. Immediately after each wave's creates, wire dependencies: `addBlocks` on the entering gate (so it blocks the new milestone's tasks en masse) + `addBlockedBy` on the first cross-chain target task if any.
4. **Cross-chain deps pointing at not-yet-created tasks** — store in the blocking gate's `metadata.pending_blocks: ["M4.3a", ...]`. When the target task is later created in Wave N, read that metadata and wire the edge.
5. **Completed tasks** — keep in completed status (don't delete) for audit trail. TUI typically renders completed separately from pending, so they don't crowd the imminent set.

**Example — Wave 0 for kind-petting-goblet.md** (M0 + parallel M6, ~15 tasks):

```
# Sequential creation — ids assigned in order, TUI renders in this order
TaskCreate "M0.1 Update ..."                → id 1
TaskCreate "M0.2 Update ..."                → id 2
TaskCreate "M0.3 Commit ..."                → id 3
TaskCreate "🚦 GATE M0→M1 — verify ..."    → id 4
TaskCreate "M6.1-pre Schema-drift verify"   → id 5
TaskCreate "M6.2 Edit be-plan Migration..." → id 6
# ... M6.3 through M6.10 ...
TaskCreate "🚦 GATE M6 — terminal"         → id 15

# Wire dependencies (parallel OK here — TaskUpdate on distinct ids)
TaskUpdate id=4  addBlockedBy=[1,2,3]       # GATE M0→M1 blocked by M0 work
TaskUpdate id=15 addBlockedBy=[5,6,7,...,14] # GATE M6 blocked by all M6 work
```

**Wave 1 (triggered when GATE M0→M1 closes):**
```
TaskCreate "M1.1 ..."                       → id 16
TaskCreate "M1.2 ..."                       → id 17
# ... M1.3 through M1.10 ...
TaskCreate "🚦 GATE M1→M2"                  → id 26

TaskUpdate id=26 addBlockedBy=[16,17,...,25]
TaskUpdate id=4  addBlocks=[16,17,...,25]   # M0 gate blocks ALL M1 tasks (high-strength)
```

TUI now shows id 16-26 (M1 work + gate) with M0 completed and M6 parallel tasks still visible. No truncation because total pending ≤ 20.

### Proposal format (what to put in ExitPlanMode's `plan` argument)

```
# Plan Mode Tasklist Proposal — <plan file name>

## Structure
- Milestones: N (M0, M1, …, M{N})
- Gates: N (transitions + terminal)
- Work-tasks: N total
- Parallel tracks: <count + ids> (e.g., M6 — parallel-safe)

## Format detection
- Gate format: A / B / mixed (reject if mixed per-milestone)
- Work-task format: 1 / 2 / 3 (unified regex catches all three)

## HITL
- Tasks requiring human attestation: N (actors: <ralph, khaled, …>)
- Gate criteria requiring AskUserQuestion: N

## External ties
- Linear tickets referenced: <RES-####, GOC-####, …>
- Tracking docs to update on gate close: <paths>

## Cross-chain dependencies
- G-M6 → M4.3a (Khaled doc alignment gates live-session kickoff)

## Available-now after approval
- Main chain: <first milestone's tasks>
- Parallel tracks: <all their tasks>

## Wave 0 task table

Include an explicit per-task rendering with a **Blocks →** column so the user can see downstream dependency edges at a glance. This is the only view where the structural coupling is visible before execution.

| Order | Subject | HITL? | Blocks → | Notes |
|-------|---------|-------|----------|-------|
| 1 | M0.1 <subject> | — | G-M0→M1 | Claude-executable |
| 2 | M0.2 <subject> | — | G-M0→M1 | Claude-executable |
| 3 | M0.3 <subject> | — | G-M0→M1 | Claude-executable |
| 4 | 🚦 GATE M0→M1 | 1 HITL (G-M0-3) | M1 tasks (Wave 1) | Split-verify at close |
| 5 | M6.1-pre <subject> | — | M6.4 | Intra-milestone data dep |
| … | … | … | … | … |

Rules for the `Blocks →` column:
- Work-task rows: list the gate(s) this task blocks (usually the immediately-next gate).
- Gate rows: list milestones or cohorts blocked downstream ("M1 tasks (Wave 1)").
- Intra-milestone data deps (e.g., M6.4 blocked by M6.1-pre): show the target id.
- Cross-chain deps (e.g., G-M6 → M4.3a): show target id even if target not yet created ("M4.3a (via pending_blocks)").

The Blocks column is human-readable; the real enforcement comes from `addBlockedBy`/`addBlocks` wiring applied post-TaskCreate.

## On approval I will
1. Load TaskCreate/TaskUpdate/TaskList via ToolSearch if needed
2. Execute Wave 0: SEQUENTIAL TaskCreate for M0 + GATE M0→M1 + parallel-track tasks + their terminal gates (~10-15 tasks, ~15 sec)
3. Wire dependencies via addBlocks on entering gates + addBlockedBy for cross-chain deps
4. Verify graph via TaskList — confirm only Wave 0 tasks present, imminent set visible
5. Pause for you to choose the first task. Wave 1 (M1 tasks + GATE M1→M2) fires when you close GATE M0→M1
6. Each subsequent gate closure triggers the next wave — TodoWrite stays compact (≤ ~20 tasks visible), TUI never truncates imminent work
```

### Helper script

For large plans, shell out to `scripts/plan-to-tasklist.py` (bundled with this skill) to auto-parse milestones/gates/tasks and output JSON. Then compose the proposal from the JSON rather than re-parsing the plan in prompts. See `scripts/plan-to-tasklist.py --help`.

## Real-World Reference

Pattern demonstrated in `~/.claude/plans/kind-petting-goblet.md` — Sprint 4 Phase 3 E2E plan (plan mid-execution as of 2026-04-23):
- 6 milestones (M0 through M5)
- 5 gate tables between milestones + 1 terminal gate (G-M0-1..4, G-M1-1..6, G-M2-1..8, G-M3-1..7, G-M4-1..6, G-M5-1..5)
- Each gate has a table with 4-8 criteria, each criterion with a runnable verification command and exact pass criterion
- FAIL action at each gate explicitly names `superpowers:systematic-debugging`
- Linear tickets (RES-1286, RES-1297, RES-1298, RES-1300, RES-XXXX) referenced in milestone scope — candidates for the external-tie protocol when those gates close

## The Bottom Line

Gates are tasks. Tasks live in TodoWrite. TodoWrite + `addBlockedBy` makes the next milestone structurally unreachable until the gate closes. Evidence-in-same-message (from `verification-before-completion`) keeps closure honest. FAIL → `systematic-debugging` keeps broken states from being papered over.

Skipping a gate is not a shortcut. It's a bug you're choosing to ship.
