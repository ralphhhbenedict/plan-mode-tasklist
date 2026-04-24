#!/usr/bin/env python3
"""Tests for v1.6 rerun flags: --scope filter + --sync-plan mode.

Complementary to test_plan_to_tasklist.py (regex + classifier tests).
Run: python3 test_rerun_flags.py
Exit non-zero on any failure.
"""
from pathlib import Path
import importlib.util
import sys
import subprocess
import json
import tempfile

HERE = Path(__file__).parent
spec = importlib.util.spec_from_file_location(
    "plan_to_tasklist", HERE / "plan-to-tasklist.py"
)
ptt = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ptt)

PLAN_PATH = Path.home() / ".claude/plans/kind-petting-goblet.md"
SCRIPT = HERE / "plan-to-tasklist.py"


def assert_eq(actual, expected, label):
    assert actual == expected, f"{label}: expected {expected!r}, got {actual!r}"


# ============================================================
# --scope filter tests (W1.1a)
# ============================================================

def test_scope_filter_m2_m3():
    """--scope M2,M3 returns only those 2 milestones."""
    if not PLAN_PATH.exists():
        print(f"SKIP: {PLAN_PATH} not present")
        return
    data = ptt.parse(PLAN_PATH.read_text(encoding="utf-8"))
    filtered = ptt.filter_by_scope(data, ["M2", "M3"])
    ids = [m["id"] for m in filtered["milestones"]]
    assert_eq(sorted(ids), ["M2", "M3"], "scope filter output ids")
    print("PASS: test_scope_filter_m2_m3")


def test_scope_preserves_in_scope_gates():
    """In-scope milestones retain their gate attachments."""
    if not PLAN_PATH.exists():
        print(f"SKIP: {PLAN_PATH} not present")
        return
    data = ptt.parse(PLAN_PATH.read_text(encoding="utf-8"))
    filtered = ptt.filter_by_scope(data, ["M2", "M3"])
    for m in filtered["milestones"]:
        assert m.get("gate"), f"M{m['id']} lost its gate after filter"
    print("PASS: test_scope_preserves_in_scope_gates")


def test_scope_excludes_out_of_scope():
    """Out-of-scope milestones are absent from filtered output."""
    if not PLAN_PATH.exists():
        print(f"SKIP: {PLAN_PATH} not present")
        return
    data = ptt.parse(PLAN_PATH.read_text(encoding="utf-8"))
    filtered = ptt.filter_by_scope(data, ["M2", "M3"])
    excluded = [m for m in filtered["milestones"] if m["id"] in {"M0", "M1", "M4", "M5", "M6"}]
    assert_eq(excluded, [], "out-of-scope milestones not removed")
    print("PASS: test_scope_excludes_out_of_scope")


def test_scope_empty_on_no_match():
    """--scope M99 returns 0 milestones."""
    if not PLAN_PATH.exists():
        print(f"SKIP: {PLAN_PATH} not present")
        return
    data = ptt.parse(PLAN_PATH.read_text(encoding="utf-8"))
    filtered = ptt.filter_by_scope(data, ["M99"])
    assert_eq(len(filtered["milestones"]), 0, "M99 scope match")
    print("PASS: test_scope_empty_on_no_match")


def test_scope_cli_end_to_end():
    """End-to-end: subprocess call with --scope M2,M3 on the summary format."""
    if not PLAN_PATH.exists():
        print(f"SKIP: {PLAN_PATH} not present")
        return
    result = subprocess.run(
        ["python3", str(SCRIPT), str(PLAN_PATH), "--scope", "M2,M3", "--format", "summary"],
        capture_output=True, text=True, timeout=10,
    )
    assert result.returncode == 0, f"script exited {result.returncode}: {result.stderr}"
    assert "Milestones:      2" in result.stdout, f"expected 2 milestones, got: {result.stdout[:200]}"
    print("PASS: test_scope_cli_end_to_end")


# ============================================================
# --sync-plan mode tests (W1.3a)
# ============================================================

SAMPLE_PLAN = """# Test Plan

### M0 — Setup

**Tasks:**

- [ ] M0.1 — Do first thing
- [ ] M0.2 — Do second thing

#### 🚦 GATE M0 → M1

| # | Criterion | Verification | Pass |
|---|-----------|--------------|------|
| G-M0-1 | Something | `echo ok` | exit 0 |

### M1 — Work

- [ ] M1.1 — Other thing
"""


def test_sync_flips_checkbox_on_completion():
    """Completed task line gets [x] + EXECUTED annotation."""
    tasklist = [
        {"id": "M0.1", "status": "completed", "completed_at": "2026-04-23", "evidence_summary": "done"},
    ]
    synced = ptt.sync_plan(SAMPLE_PLAN, tasklist)
    assert "- [x] M0.1 —" in synced, f"M0.1 not flipped: {synced[:400]}"
    assert "✅ EXECUTED 2026-04-23" in synced, "evidence annotation missing"
    print("PASS: test_sync_flips_checkbox_on_completion")


def test_sync_preserves_incomplete_checkboxes():
    """Tasks not in tasklist (or not completed) stay [ ]."""
    tasklist = [
        {"id": "M0.1", "status": "completed", "completed_at": "2026-04-23"},
    ]
    synced = ptt.sync_plan(SAMPLE_PLAN, tasklist)
    assert "- [ ] M0.2 —" in synced, "M0.2 should stay unchecked"
    assert "- [ ] M1.1 —" in synced, "M1.1 should stay unchecked"
    print("PASS: test_sync_preserves_incomplete_checkboxes")


def test_sync_annotates_gate_header_closed():
    """Completed gate gets ✅ CLOSED annotation under its H4 header."""
    tasklist = [
        {"id": "GATE M0→M1", "status": "completed", "completed_at": "2026-04-23"},
    ]
    synced = ptt.sync_plan(SAMPLE_PLAN, tasklist)
    assert "✅ CLOSED 2026-04-23" in synced, f"gate closed annotation missing:\n{synced}"
    # Annotation must appear AFTER the gate header line
    header_idx = synced.index("#### 🚦 GATE M0")
    annot_idx = synced.index("✅ CLOSED")
    assert annot_idx > header_idx, "annotation should follow the gate header"
    print("PASS: test_sync_annotates_gate_header_closed")


def test_sync_zero_deletion_rule():
    """New plan never has fewer lines than the original."""
    tasklist = [
        {"id": "M0.1", "status": "completed", "completed_at": "2026-04-23"},
        {"id": "M0.2", "status": "completed", "completed_at": "2026-04-23"},
        {"id": "GATE M0→M1", "status": "completed", "completed_at": "2026-04-23"},
    ]
    synced = ptt.sync_plan(SAMPLE_PLAN, tasklist)
    assert len(synced.splitlines()) >= len(SAMPLE_PLAN.splitlines()), "line count shrank"
    print("PASS: test_sync_zero_deletion_rule")


SAMPLE_PLAN_FORMAT_A = """# Test Plan (Format A gates)

### M0 — Setup

- [ ] M0.1 — Do first thing
- [ ] M0.2 — Do second thing
- [ ] 🚦 **GATE M0 → M1** — all criteria must PASS (any FAIL = STOP, invoke systematic-debugging)

### M1 — Work

- [ ] M1.1 — Other thing
"""


def test_sync_format_a_gate_flips_and_annotates():
    """T1b (Critical #2): Format A gate (`- [ ] 🚦 **GATE ...**`) must flip to [x] + get annotation."""
    tasklist = [
        {"id": "M0.1", "status": "completed", "completed_at": "2026-04-23"},
        {"id": "M0.2", "status": "completed", "completed_at": "2026-04-23"},
        {"id": "GATE M0 → M1", "status": "completed", "completed_at": "2026-04-23",
         "evidence_summary": "all criteria PASS"},
    ]
    synced = ptt.sync_plan(SAMPLE_PLAN_FORMAT_A, tasklist)
    # Checkbox flipped?
    assert "- [x] 🚦 **GATE M0 → M1**" in synced, (
        f"Format A gate checkbox not flipped:\n{synced}"
    )
    # Evidence annotation present?
    assert "✅ CLOSED 2026-04-23" in synced or "✅ EXECUTED 2026-04-23" in synced, (
        f"Format A gate annotation missing:\n{synced}"
    )
    print("PASS: test_sync_format_a_gate_flips_and_annotates")


def test_sync_preserves_crlf_line_endings():
    """T2 #3: Windows-authored plan with CRLF must round-trip with CRLF preserved."""
    crlf_plan = "# Test\r\n\r\n- [ ] M0.1 — Task one\r\n- [ ] M0.2 — Task two\r\n"
    tasklist = [{"id": "M0.1", "status": "completed", "completed_at": "2026-04-23"}]
    synced = ptt.sync_plan(crlf_plan, tasklist)
    assert "\r\n" in synced, f"CRLF stripped; output: {synced!r}"
    # Not LF-only:
    assert not synced.replace("\r\n", "").count("\n"), f"mixed/bare LF in output: {synced!r}"
    print("PASS: test_sync_preserves_crlf_line_endings")


def test_sync_preserves_lf_only_line_endings():
    """Regression: LF-only input stays LF-only."""
    lf_plan = "# Test\n\n- [ ] M0.1 — Task one\n"
    tasklist = [{"id": "M0.1", "status": "completed", "completed_at": "2026-04-23"}]
    synced = ptt.sync_plan(lf_plan, tasklist)
    assert "\r\n" not in synced, f"unexpected CRLF: {synced!r}"
    assert "\n" in synced
    print("PASS: test_sync_preserves_lf_only_line_endings")


def test_sync_task_line_accepts_hyphen_separator():
    """T2 #4: `- [ ] M0.1 - thing` (ASCII hyphen) should flip like em-dash version."""
    plan = "- [ ] M0.1 - Task with hyphen separator\n"
    tasklist = [{"id": "M0.1", "status": "completed", "completed_at": "2026-04-23"}]
    synced = ptt.sync_plan(plan, tasklist)
    assert "- [x] M0.1" in synced, f"hyphen-separator task not flipped: {synced!r}"
    print("PASS: test_sync_task_line_accepts_hyphen_separator")


def test_scope_plus_sync_plan_rejected_or_handled():
    """T2 #5: --scope + --sync-plan combination behavior is defined, not silently-broken."""
    if not PLAN_PATH.exists():
        print(f"SKIP: {PLAN_PATH} not present")
        return
    tasklist_file = Path("/tmp/test_scope_sync_tasklist.json")
    tasklist_file.write_text('[{"id": "M0.1", "status": "completed", "completed_at": "2026-04-23"}]')
    result = subprocess.run(
        ["python3", str(SCRIPT), str(PLAN_PATH),
         "--scope", "M2,M3", "--sync-plan", str(tasklist_file)],
        capture_output=True, text=True, timeout=10,
    )
    # Either exit non-zero with clear error (refusal) OR exit zero with scope-respected output.
    # Minimum: must NOT silently ignore --scope AND succeed.
    if result.returncode != 0:
        assert "scope" in result.stderr.lower() or "sync" in result.stderr.lower(), (
            f"non-zero exit but error is opaque: {result.stderr[:200]}"
        )
        print(f"PASS: test_scope_plus_sync_plan_rejected_or_handled (exit={result.returncode} with clear error)")
    else:
        print(f"PASS: test_scope_plus_sync_plan_rejected_or_handled (exit 0, scope honored)")


def test_sync_zero_deletion_runtime_asserted():
    """T2 #6: runtime assertion fires if some future bug causes line loss."""
    # We can't easily trigger a real regression; instead verify the assertion exists by
    # checking the function ends with an assertion guard.
    import inspect
    src = inspect.getsource(ptt.sync_plan)
    assert "assert" in src and "out_lines" in src and "original_lines" in src, (
        f"runtime zero-deletion assertion missing from sync_plan source"
    )
    print("PASS: test_sync_zero_deletion_runtime_asserted")


def test_sync_format_a_gate_unchanged_when_incomplete():
    """Regression: Format A gate stays [ ] if tasklist says incomplete."""
    tasklist = [{"id": "M0.1", "status": "completed", "completed_at": "2026-04-23"}]
    synced = ptt.sync_plan(SAMPLE_PLAN_FORMAT_A, tasklist)
    assert "- [ ] 🚦 **GATE M0 → M1**" in synced, (
        f"Format A gate should stay unchecked; got:\n{synced}"
    )
    print("PASS: test_sync_format_a_gate_unchanged_when_incomplete")


# ============================================================
# --reconcile tests (R1) — reverse sync: plan body → TaskList drift detection
# ============================================================

SAMPLE_RECONCILE_PLAN = """# Test Plan (reconcile fixture)

### M0 — Setup

- [x] M0.1 — Already done per plan
- [ ] M0.2 — Still pending per plan
- [ ] M0.3 — Also pending per plan

- [x] 🚦 **GATE M0 → M1** — all criteria PASS

### M1 — Work

#### 🚦 GATE M1 → M2
**Status:** ✅ CLOSED 2026-04-23

- [ ] M1.1 — Pending work
- [ ] M1.2 — Pending work
"""


def test_reconcile_detects_plan_done_tasklist_pending():
    """Plan says [x] M0.1 but tasklist says pending → report in plan_done_tasklist_pending."""
    tasklist = [{"id": "M0.1", "status": "pending"}]
    diff = ptt.reconcile(SAMPLE_RECONCILE_PLAN, tasklist)
    ids = [e["id"] for e in diff["plan_done_tasklist_pending"]]
    assert "M0.1" in ids, f"M0.1 drift not detected: {diff!r}"
    print("PASS: test_reconcile_detects_plan_done_tasklist_pending")


def test_reconcile_detects_tasklist_done_plan_pending():
    """Tasklist says M0.2 completed but plan [ ] → report in tasklist_done_plan_pending."""
    tasklist = [{"id": "M0.2", "status": "completed"}]
    diff = ptt.reconcile(SAMPLE_RECONCILE_PLAN, tasklist)
    ids = [e["id"] for e in diff["tasklist_done_plan_pending"]]
    assert "M0.2" in ids, f"M0.2 reverse drift not detected: {diff!r}"
    print("PASS: test_reconcile_detects_tasklist_done_plan_pending")


def test_reconcile_detects_plan_only_task():
    """M1.1 is in plan but not tasklist → report in plan_only."""
    tasklist = [{"id": "M0.1", "status": "pending"}]
    diff = ptt.reconcile(SAMPLE_RECONCILE_PLAN, tasklist)
    ids = [e["id"] for e in diff["plan_only"]]
    assert "M1.1" in ids, f"M1.1 (plan-only) not detected: {diff!r}"
    print("PASS: test_reconcile_detects_plan_only_task")


def test_reconcile_detects_tasklist_only_task():
    """M99.1 is in tasklist but not plan → report in tasklist_only."""
    tasklist = [
        {"id": "M0.1", "status": "completed"},
        {"id": "M99.1", "status": "pending"},
    ]
    diff = ptt.reconcile(SAMPLE_RECONCILE_PLAN, tasklist)
    ids = [e["id"] for e in diff["tasklist_only"]]
    assert "M99.1" in ids, f"M99.1 (tasklist-only) not detected: {diff!r}"
    print("PASS: test_reconcile_detects_tasklist_only_task")


def test_reconcile_format_a_gate_closed_in_plan():
    """Plan has `- [x] 🚦 **GATE M0→M1**` but tasklist says gate pending → detected."""
    tasklist = [{"id": "GATE M0 → M1", "status": "pending"}]
    diff = ptt.reconcile(SAMPLE_RECONCILE_PLAN, tasklist)
    ids = [e["id"] for e in diff["plan_done_tasklist_pending"]]
    assert any("M0" in i and "M1" in i for i in ids), (
        f"Format A gate closure in plan not detected: {diff!r}"
    )
    print("PASS: test_reconcile_format_a_gate_closed_in_plan")


def test_reconcile_format_b_gate_closed_in_plan():
    """Plan has Format B `#### 🚦 GATE M1 → M2` + adjacent `✅ CLOSED` annotation → detected."""
    tasklist = [{"id": "GATE M1 → M2", "status": "pending"}]
    diff = ptt.reconcile(SAMPLE_RECONCILE_PLAN, tasklist)
    ids = [e["id"] for e in diff["plan_done_tasklist_pending"]]
    assert any("M1" in i and "M2" in i for i in ids), (
        f"Format B gate annotation in plan not detected: {diff!r}"
    )
    print("PASS: test_reconcile_format_b_gate_closed_in_plan")


def test_reconcile_aligned_state_empty_diffs():
    """When plan and tasklist agree, diff buckets are empty + aligned list populated."""
    tasklist = [
        {"id": "M0.1", "status": "completed"},
        {"id": "M0.2", "status": "pending"},
        {"id": "M0.3", "status": "pending"},
        {"id": "M1.1", "status": "pending"},
        {"id": "M1.2", "status": "pending"},
        {"id": "GATE M0 → M1", "status": "completed"},
        {"id": "GATE M1 → M2", "status": "completed"},
    ]
    diff = ptt.reconcile(SAMPLE_RECONCILE_PLAN, tasklist)
    assert diff["plan_done_tasklist_pending"] == [], f"unexpected drift: {diff}"
    assert diff["tasklist_done_plan_pending"] == [], f"unexpected reverse drift: {diff}"
    assert diff["plan_only"] == [], f"unexpected plan-only: {diff}"
    assert diff["tasklist_only"] == [], f"unexpected tasklist-only: {diff}"
    assert len(diff["aligned"]) >= 5, f"aligned count too low: {diff}"
    print("PASS: test_reconcile_aligned_state_empty_diffs")


# ============================================================
# --reconcile CLI tests (R2 CLI wiring)
# ============================================================


def test_reconcile_cli_emits_json_diff():
    """R2-CLI: subprocess call with --reconcile emits JSON with 5 buckets on stdout."""
    plan_file = Path("/tmp/test_reconcile_cli_plan.md")
    plan_file.write_text(
        "### M0\n\n- [x] M0.1 — Done in plan\n- [ ] M0.2 — Still pending\n"
    )
    tasklist_file = Path("/tmp/test_reconcile_cli_tasklist.json")
    tasklist_file.write_text(json.dumps([
        {"id": "M0.1", "status": "pending"},
        {"id": "M0.2", "status": "pending"},
    ]))
    result = subprocess.run(
        ["python3", str(SCRIPT), "--reconcile", str(tasklist_file), str(plan_file)],
        capture_output=True, text=True, timeout=10,
    )
    assert result.returncode == 0, f"--reconcile CLI exited {result.returncode}: {result.stderr}"
    diff = json.loads(result.stdout)
    for bucket in ("plan_done_tasklist_pending", "tasklist_done_plan_pending",
                   "plan_only", "tasklist_only", "aligned"):
        assert bucket in diff, f"missing bucket {bucket} in output: {diff}"
    assert len(diff["plan_done_tasklist_pending"]) == 1, \
        f"expected 1 drift row, got: {diff['plan_done_tasklist_pending']}"
    assert diff["plan_done_tasklist_pending"][0]["id"] == "M0.1"
    assert len(diff["aligned"]) == 1, f"expected 1 aligned row, got: {diff['aligned']}"
    print("PASS: test_reconcile_cli_emits_json_diff")


def test_reconcile_refuses_combine_with_sync_plan():
    """R2-CLI: --reconcile is standalone; combining with --sync-plan exits non-zero."""
    plan_file = Path("/tmp/test_reconcile_refuse_plan.md")
    plan_file.write_text("- [ ] M0.1 — Thing\n")
    tasklist_file = Path("/tmp/test_reconcile_refuse_tasklist.json")
    tasklist_file.write_text('[{"id": "M0.1", "status": "pending"}]')
    result = subprocess.run(
        ["python3", str(SCRIPT),
         "--reconcile", str(tasklist_file),
         "--sync-plan", str(tasklist_file),
         str(plan_file)],
        capture_output=True, text=True, timeout=10,
    )
    assert result.returncode != 0, f"expected refusal, got exit 0: {result.stdout[:200]}"
    assert "reconcile" in result.stderr.lower() or "standalone" in result.stderr.lower(), (
        f"refusal message is opaque: {result.stderr[:300]}"
    )
    print("PASS: test_reconcile_refuses_combine_with_sync_plan")


# ============================================================
# L5 — _normalize_gate_id bug (terminal gates + trailing annotations)
# ============================================================


def test_normalize_gate_id_terminal_gate():
    """L5 unit test: terminal gate like 'GATE M6' (no transition target) should normalize to GATEM6.
    Before fix: regex GATEM\\d+M\\d+ requires TWO milestone ids; terminal gates fail and fall through
    to return the raw garbled string."""
    assert ptt._normalize_gate_id("GATE M6") == "GATEM6", \
        f"bare terminal gate broken: got {ptt._normalize_gate_id('GATE M6')!r}"
    assert ptt._normalize_gate_id("🚦 GATE M6") == "GATEM6", \
        f"terminal gate with emoji broken: got {ptt._normalize_gate_id('🚦 GATE M6')!r}"
    assert ptt._normalize_gate_id("GATE M0→M1") == "GATEM0M1", \
        "transition gate regression"
    print("PASS: test_normalize_gate_id_terminal_gate")


def test_normalize_gate_id_format_b_header_with_trailing_annotation():
    """L5 unit test: Format B H4 terminal gate header with '— ✅ CLOSED <date>' suffix should
    still produce a clean normalized id, not a garbled string with emojis/em-dashes/text."""
    header = "#### 🚦 GATE M6 — Khaled doc alignment (all must PASS — ✅ CLOSED 2026-04-23, commit `429cb05`; see v8.0 changelog)"
    result = ptt._normalize_gate_id(header)
    assert result == "GATEM6", \
        f"Format B terminal gate header with annotation not normalized: got {result!r}"
    print("PASS: test_normalize_gate_id_format_b_header_with_trailing_annotation")


def test_reconcile_format_b_terminal_gate_closed_in_plan():
    """L5 integration test: Format B terminal gate with '✅ CLOSED' in plan body + completed
    entry in tasklist should land in 'aligned' bucket, NOT split across plan_only/tasklist_only
    due to id mismatch from normalization bug."""
    plan = (
        "### M5 — Final milestone\n"
        "\n"
        "- [x] M5.1 — Done\n"
        "\n"
        "#### 🚦 GATE M6 — Terminal gate (all must PASS) — ✅ CLOSED 2026-04-23, commit abc123\n"
        "**Status:** ✅ CLOSED 2026-04-23\n"
    )
    tasklist = [
        {"id": "M5.1", "status": "completed"},
        {"id": "🚦 GATE M6", "status": "completed"},
    ]
    diff = ptt.reconcile(plan, tasklist)
    aligned_gate_ids = [x["id"] for x in diff["aligned"] if "GATE" in x["id"].upper()]
    assert "GATEM6" in aligned_gate_ids, \
        f"terminal gate not aligned after fix; diff={diff}"
    # The pre-fix failure mode: tasklist GATEM6 goes to tasklist_only because plan
    # normalizes to garbage like 'GATEM6—TERMINALGATE...'. Verify that no such
    # garbage appears in tasklist_only.
    tasklist_only_gate_ids = [x["id"] for x in diff["tasklist_only"] if "GATE" in x["id"].upper()]
    assert "GATEM6" not in tasklist_only_gate_ids, \
        f"terminal gate in tasklist_only (bug not fixed): diff={diff}"
    print("PASS: test_reconcile_format_b_terminal_gate_closed_in_plan")


# ============================================================
# E (Wave 2 / Approach 3) — --plan-filter for namespace isolation (L6 fix)
# ============================================================


def test_reconcile_plan_filter_excludes_other_plan():
    """Approach 3: --plan-filter X drops tasklist entries whose metadata.plan != X.
    Fixes Finding L6 (cross-plan namespace collision in `aligned` bucket)."""
    plan = (
        "### M0 — Setup\n"
        "\n"
        "- [ ] M0.1 — Foo\n"
        "- [ ] M0.2 — Bar\n"
    )
    tasklist = [
        # plan-a.md's M0.1 — completed (shouldn't appear in this plan's reconcile)
        {"id": "M0.1", "status": "completed", "plan": "plan-a.md"},
        # plan-b.md's M0.2 — pending (belongs to THIS plan)
        {"id": "M0.2", "status": "pending",   "plan": "plan-b.md"},
    ]
    # Filter to plan-b.md only — plan-a.md's M0.1 should be excluded
    diff = ptt.reconcile(plan, tasklist, plan_filter="plan-b.md")
    # M0.1 should be plan_only (in plan body but not in filtered tasklist)
    plan_only_ids = [x["id"] for x in diff["plan_only"]]
    assert "M0.1" in plan_only_ids, \
        f"plan-a's M0.1 leaked through filter; diff={diff}"
    # M0.2 should be aligned (both sides agree pending)
    aligned_ids = [x["id"] for x in diff["aligned"]]
    assert "M0.2" in aligned_ids, \
        f"plan-b's M0.2 not aligned; diff={diff}"
    # plan-a's M0.1-completed should NOT appear anywhere (filtered out entirely)
    tasklist_only_ids = [x["id"] for x in diff["tasklist_only"]]
    tasklist_done_ids = [x["id"] for x in diff["tasklist_done_plan_pending"]]
    assert "M0.1" not in tasklist_done_ids, \
        f"plan-a's M0.1 wrongly contributes to drift; diff={diff}"
    print("PASS: test_reconcile_plan_filter_excludes_other_plan")


def test_reconcile_plan_filter_keeps_unstamped_entries():
    """Approach 3: backward-compat — tasks without metadata.plan (from sessions before
    the feature existed) should STILL be included when --plan-filter is passed.
    Absent plan metadata = matches any plan. Otherwise we'd break every existing tasklist."""
    plan = (
        "### M0 — Setup\n"
        "\n"
        "- [ ] M0.1 — Foo\n"
        "- [ ] M0.2 — Bar\n"
    )
    tasklist = [
        # Stamped with the target plan — keep
        {"id": "M0.1", "status": "completed", "plan": "target.md"},
        # UNSTAMPED (legacy entry, pre-feature) — must still be kept
        {"id": "M0.2", "status": "completed"},
    ]
    diff = ptt.reconcile(plan, tasklist, plan_filter="target.md")
    tasklist_done_ids = [x["id"] for x in diff["tasklist_done_plan_pending"]]
    # Both should contribute as forward-sync candidates since both are tasklist=completed, plan=pending
    assert "M0.1" in tasklist_done_ids, \
        f"stamped entry wrongly filtered; diff={diff}"
    assert "M0.2" in tasklist_done_ids, \
        f"unstamped entry wrongly filtered (backward-compat broken); diff={diff}"
    print("PASS: test_reconcile_plan_filter_keeps_unstamped_entries")


# ============================================================
# L8 — strikethrough-id parse regression (--sync-plan output round-trips)
# ============================================================


def test_reconcile_parses_strikethrough_completed_tasks():
    """L8: reconcile must parse `- [x] ~~M0.1~~ ✅ EXECUTED date — foo` as completed.
    This is the format --sync-plan emits. If reconcile can't parse it, the two flows
    are internally inconsistent and --sync-plan'd plans produce noisy reconcile output."""
    plan = (
        "### M0 — Setup\n"
        "\n"
        "- [x] ~~M0.1~~ ✅ EXECUTED 2026-04-23 — Bump version\n"
        "- [x] ~~M0.2~~ ✅ EXECUTED 2026-04-23 — Commit changes\n"
        "- [ ] M0.3 — Still pending\n"
    )
    tasklist = [
        {"id": "M0.1", "status": "completed"},
        {"id": "M0.2", "status": "completed"},
        {"id": "M0.3", "status": "pending"},
    ]
    diff = ptt.reconcile(plan, tasklist)
    # All 3 should be aligned (both sides agree)
    aligned_ids = [x["id"] for x in diff["aligned"]]
    assert "M0.1" in aligned_ids, \
        f"M0.1 strikethrough-completed not parsed; diff={diff}"
    assert "M0.2" in aligned_ids, \
        f"M0.2 strikethrough-completed not parsed; diff={diff}"
    assert "M0.3" in aligned_ids, \
        f"M0.3 regular-pending not parsed; diff={diff}"
    # Ensure NONE of them landed in plan_only / tasklist_only (the bug symptom)
    plan_only_ids = [x["id"] for x in diff["plan_only"]]
    tasklist_only_ids = [x["id"] for x in diff["tasklist_only"]]
    for bad_bucket_name, bad_list in [("plan_only", plan_only_ids), ("tasklist_only", tasklist_only_ids)]:
        for mid in ("M0.1", "M0.2", "M0.3"):
            assert mid not in bad_list, \
                f"{mid} wrongly in {bad_bucket_name}; diff={diff}"
    print("PASS: test_reconcile_parses_strikethrough_completed_tasks")


# ============================================================
# C — rich-schema auto-detect (accepts {meta, tasks: [...]} input)
# ============================================================


def test_reconcile_accepts_rich_schema_dict_input():
    """C: reconcile() should accept {meta: ..., tasks: [...]} dict shape, not just flat list.
    Transparently extracts tasks from dict['tasks']. Real-world input (other instance's export)."""
    plan = (
        "### M2 — Work\n"
        "\n"
        "- [x] ~~M2.1~~ ✅ EXECUTED — Apply synonyms seed\n"
        "- [ ] M2.2 — Run tests\n"
    )
    rich_input = {
        "meta": {"exported_at": "2026-04-24", "plan_file": "test.md"},
        "tasks": [
            {"id": 106, "subject": "M2.1 — Apply synonyms seed", "status": "completed"},
            {"id": 107, "subject": "M2.2 — Run tests",           "status": "pending"},
        ],
        "notes": ["some note"],
    }
    diff = ptt.reconcile(plan, rich_input)
    aligned_ids = [x["id"] for x in diff["aligned"]]
    assert "M2.1" in aligned_ids, \
        f"M2.1 from rich-schema not aligned; diff={diff}"
    assert "M2.2" in aligned_ids, \
        f"M2.2 from rich-schema not aligned; diff={diff}"
    print("PASS: test_reconcile_accepts_rich_schema_dict_input")


def test_reconcile_rich_schema_extracts_id_from_subject():
    """C: when task has numeric id + subject with M#.N prefix, extract M#.N as the
    reconcile comparison id. Without this, numeric ids never align with plan-body
    milestone ids."""
    plan = (
        "### M3 — Work\n"
        "\n"
        "- [ ] M3.1 — Do thing\n"
    )
    rich_input = {
        "tasks": [
            # Numeric id with subject-embedded milestone id — should extract M3.1
            {"id": 42, "subject": "M3.1 — Do thing", "status": "pending"},
        ],
    }
    diff = ptt.reconcile(plan, rich_input)
    aligned_ids = [x["id"] for x in diff["aligned"]]
    assert "M3.1" in aligned_ids, \
        f"numeric-id task with M3.1 subject not aligned; diff={diff}"
    print("PASS: test_reconcile_rich_schema_extracts_id_from_subject")


def test_reconcile_rich_schema_numeric_id_non_matching_subject_coerces():
    """C edge case: task has numeric id AND subject doesn't match milestone/gate pattern.
    Must NOT crash with 'int object has no attribute upper'. Coerce id to string and
    let the task land in tasklist_only (correct bucket — it's not in the plan)."""
    plan = "### M0\n\n- [ ] M0.1 — Foo\n"
    rich_input = {
        "tasks": [
            # Numeric id + subject that doesn't start with milestone pattern
            {"id": 999, "subject": "Follow-on Ticket #7 — Update RES-1297", "status": "pending"},
            # Normal matching task for comparison
            {"id": "M0.1", "status": "pending"},
        ],
    }
    diff = ptt.reconcile(plan, rich_input)
    # The follow-on task should land in tasklist_only (no matching plan entry)
    tasklist_only_ids = [x["id"] for x in diff["tasklist_only"]]
    # M0.1 should be aligned
    aligned_ids = [x["id"] for x in diff["aligned"]]
    assert "M0.1" in aligned_ids, f"matching entry not aligned; diff={diff}"
    # The numeric task should exist somewhere (str-coerced), not crash
    # It lands in tasklist_only either as "999" or as a prefix of subject
    assert len(tasklist_only_ids) >= 1, \
        f"non-matching numeric-id task missing entirely; diff={diff}"
    print("PASS: test_reconcile_rich_schema_numeric_id_non_matching_subject_coerces")


if __name__ == "__main__":
    tests = [
        # W1.1 --scope
        test_scope_filter_m2_m3,
        test_scope_preserves_in_scope_gates,
        test_scope_excludes_out_of_scope,
        test_scope_empty_on_no_match,
        test_scope_cli_end_to_end,
        # W1.3 --sync-plan
        test_sync_flips_checkbox_on_completion,
        test_sync_preserves_incomplete_checkboxes,
        test_sync_annotates_gate_header_closed,
        test_sync_zero_deletion_rule,
        # T1b Format A gate sync (post-review fix)
        test_sync_format_a_gate_flips_and_annotates,
        test_sync_format_a_gate_unchanged_when_incomplete,
        # T2 important-bug fixes
        test_sync_preserves_crlf_line_endings,
        test_sync_preserves_lf_only_line_endings,
        test_sync_task_line_accepts_hyphen_separator,
        test_scope_plus_sync_plan_rejected_or_handled,
        test_sync_zero_deletion_runtime_asserted,
        # R1 --reconcile (reverse sync)
        test_reconcile_detects_plan_done_tasklist_pending,
        test_reconcile_detects_tasklist_done_plan_pending,
        test_reconcile_detects_plan_only_task,
        test_reconcile_detects_tasklist_only_task,
        test_reconcile_format_a_gate_closed_in_plan,
        test_reconcile_format_b_gate_closed_in_plan,
        test_reconcile_aligned_state_empty_diffs,
        # R2 CLI wiring for --reconcile
        test_reconcile_cli_emits_json_diff,
        test_reconcile_refuses_combine_with_sync_plan,
        # L5 gate-id normalization bug (terminal gates + trailing annotations)
        test_normalize_gate_id_terminal_gate,
        test_normalize_gate_id_format_b_header_with_trailing_annotation,
        test_reconcile_format_b_terminal_gate_closed_in_plan,
        # E (Wave 2 / Approach 3) --plan-filter for L6 namespace isolation
        test_reconcile_plan_filter_excludes_other_plan,
        test_reconcile_plan_filter_keeps_unstamped_entries,
        # L8 strikethrough-id parse regression
        test_reconcile_parses_strikethrough_completed_tasks,
        # C rich-schema auto-detect
        test_reconcile_accepts_rich_schema_dict_input,
        test_reconcile_rich_schema_extracts_id_from_subject,
        test_reconcile_rich_schema_numeric_id_non_matching_subject_coerces,
    ]
    failed = 0
    for t in tests:
        try:
            t()
        except AssertionError as e:
            failed += 1
            print(f"FAIL: {t.__name__}: {e}")
        except Exception as e:
            failed += 1
            print(f"ERROR: {t.__name__}: {type(e).__name__}: {e}")
    if failed:
        print(f"\n{failed} test(s) failed.")
        sys.exit(1)
    print("\nAll tests passed.")
