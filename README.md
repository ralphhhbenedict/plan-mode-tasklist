# plan-mode-tasklist

**Gate-coupled multi-phase plan execution for Claude Code.** Turn milestone plans into TodoWrite tasklists where gates are first-class tasks with structural `addBlockedBy` coupling, evidence-in-same-message enforcement, and HITL routing via `AskUserQuestion`.

## Why

Multi-phase plans fail when gate checks live in prose between milestones. The executor skims past paragraphs and jumps to the next milestone's work-tasks because prose doesn't look like a task. This skill encodes the pattern that makes gates **unskippable**: each gate becomes a checkbox physically coupled to the next milestone's first task, with runnable verification commands embedded and evidence required to close it.

**Core principle:** *A gate is not documentation — it IS a task. If TodoWrite doesn't show it, it doesn't exist.*

## Features (v1.6)

- **Format A/B gate parsing** — checkbox (`- [ ] 🚦 **GATE M1 → M2**`) and H4 header (`#### 🚦 GATE M1 → M2`) both supported
- **Lazy sequential Wave creation** — TUI-compact; keeps imminent tasks visible without truncation
- **Rerun flags** — `--next-milestone`, `--scope`, `--sync-plan`, `--reconcile`
- **Namespace isolation** — `--plan-filter <basename>` for multi-plan sessions (v1.6 Wave 2)
- **Rich-schema auto-detect** — consumes `{meta, tasks: [...]}` exports from other Claude instances directly
- **Soft vs hard gates** — `[SOFT]` tag enables judgment-call closure via `AskUserQuestion` + Decision artifact
- **HITL routing** — detects named actors, attestation language, UI actions; routes to `AskUserQuestion` / `ScheduleWakeup` / `PushNotification`
- **External-system side-effects** — Linear ticket comments on gate close (MANDATORY when tied), tracking doc updates

## Install

Three paths, in order of preference:

### Option 1 — Claude Code plugin install (recommended)

```bash
# From within Claude Code
/plugin install github:ralphhhbenedict/plan-mode-tasklist
```

This clones the plugin into Claude Code's plugin cache and wires it into your skills namespace. Invokes as `/plan-mode-tasklist` or via the `Skill` tool.

### Option 2 — Clone + symlink (for development / hackability)

```bash
# Clone
git clone https://github.com/ralphhhbenedict/plan-mode-tasklist.git ~/Repo/claude-plugins/plan-mode-tasklist

# Symlink into your personal skills dir
ln -s ~/Repo/claude-plugins/plan-mode-tasklist/skills/plan-mode-tasklist ~/.claude/skills/plan-mode-tasklist

# Verify
ls -la ~/.claude/skills/plan-mode-tasklist/SKILL.md
```

Use this if you want to modify the skill in place — edits propagate to Claude Code immediately on next session load.

### Option 3 — Manual copy (no symlink, no auto-updates)

```bash
git clone https://github.com/ralphhhbenedict/plan-mode-tasklist.git /tmp/plan-mode-tasklist
cp -r /tmp/plan-mode-tasklist/skills/plan-mode-tasklist ~/.claude/skills/plan-mode-tasklist
```

Simplest — no symlinks, no plugin manager. You'll need to re-copy to update.

### Verify install

```
# In Claude Code, run:
/plan-mode-tasklist --help
```

Or inspect the helper script directly:

```bash
python3 ~/.claude/skills/plan-mode-tasklist/scripts/plan-to-tasklist.py --help
```

Either should respond with usage text.

## Quick start

### Write a plan

```markdown
# My Feature Plan

### M0 — Setup

- [ ] M0.1 — Install deps: `npm install`
- [ ] M0.2 — Run baseline tests: `npm test`

- [ ] 🚦 **GATE M0 → M1** — all criteria must PASS

  | # | Criterion | Verification command | Pass criterion |
  |---|-----------|---------------------|----------------|
  | G-M0-1 | Deps installed | `test -f node_modules/.package-lock.json` | exit 0 |
  | G-M0-2 | Baseline tests pass | `npm test 2>&1 \| tail -5` | "0 failing" |

### M1 — Implement feature

- [ ] M1.1 — Write failing test
- [ ] M1.2 — Implement
- [ ] M1.3 — Verify test passes
```

### Execute

```
/plan-mode-tasklist path/to/plan.md
```

The skill reads the plan, creates TodoWrite entries for every work-task AND every gate, wires `addBlockedBy` so milestone N+1 tasks can't start until GATE M{N}→M{N+1} closes. You execute tasks; when you hit a gate, you run its verification commands, paste output in the same message as `TaskUpdate status=completed`, and proceed.

### Later — resume, scope, or diagnose

```
# Continue where you left off
/plan-mode-tasklist --next-milestone path/to/plan.md

# Execute only M2 and M3
/plan-mode-tasklist --scope M2,M3 path/to/plan.md

# After closing a gate, sync plan body to match TaskList state
python3 ~/.claude/skills/plan-mode-tasklist/scripts/plan-to-tasklist.py \
    --sync-plan tasklist.json path/to/plan.md > path/to/plan.md.synced

# Diagnose drift between TaskList and plan body
/plan-mode-tasklist --reconcile path/to/plan.md
```

## Structure

```
plan-mode-tasklist/
├── .claude-plugin/
│   └── plugin.json              # Plugin manifest
├── skills/
│   └── plan-mode-tasklist/
│       ├── SKILL.md             # Full skill spec (the authoritative reference)
│       └── scripts/
│           ├── plan-to-tasklist.py         # Helper script (parse, sync, reconcile)
│           ├── test_rerun_flags.py         # 34 tests covering scope/sync/reconcile/plan-filter
│           └── test_plan_to_tasklist.py    # Base parser tests
├── hooks/                       # (reserved for gate_evidence_check.sh — optional runtime warning)
├── LICENSE                      # MIT
└── README.md
```

## Testing

```bash
cd ~/.claude/skills/plan-mode-tasklist
python3 -m pytest scripts/ -q
# 34 passed in ~0.2s
```

## Related

- [`superpowers:writing-plans`](https://github.com/obra/superpowers) — authoring methodology (what-you-should-write into a plan)
- [`superpowers:verification-before-completion`](https://github.com/obra/superpowers) — evidence-in-same-message discipline this skill enforces
- [`superpowers:systematic-debugging`](https://github.com/obra/superpowers) — the FAIL action gates invoke on verification failure
- `sprint-document-generator` (personal skill) — authors plans from the template this skill executes

## License

MIT — see [LICENSE](./LICENSE).

## Author

Ralph Bautista ([@ralphhhbenedict](https://github.com/ralphhhbenedict))

Built iteratively via live skill-authoring with Claude Code. v1.6 (Wave 1 + 1.5 + 2) shipped 2026-04-24.
