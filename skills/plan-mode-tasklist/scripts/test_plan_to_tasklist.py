#!/usr/bin/env python3
"""Regex robustness tests for plan-to-tasklist.py.

Run: python3 test_plan_to_tasklist.py
Exits non-zero on any failure.
"""
from pathlib import Path
import importlib.util
import sys

HERE = Path(__file__).parent
spec = importlib.util.spec_from_file_location(
    "plan_to_tasklist", HERE / "plan-to-tasklist.py"
)
ptt = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ptt)


def assert_eq(actual, expected, label):
    assert actual == expected, f"{label}: expected {expected!r}, got {actual!r}"


def test_criteria_row_handles_escaped_pipe():
    """M1.1: row with `\\|` inside backtick command must parse as 4 cells, not 5+."""
    line = r'| G-M0-4 | Instance A + D anomaly flags resolved | `grep -c "Anomaly 1\|Anomaly 2" file.md` with negative-match | Anomaly sections removed |'
    m = ptt.CRITERIA_ROW_RE.match(line)
    assert m is not None, f"regex failed to match escaped-pipe row: {line!r}"
    assert_eq(m.group(1), "G-M0-4", "criterion id")
    # The grep command containing \| must stay intact in group 3
    g3 = m.group(3).strip()
    assert "Anomaly 1" in g3 and "Anomaly 2" in g3, (
        f"group(3) lost part of the escaped-pipe content: {g3!r}"
    )
    print("PASS: test_criteria_row_handles_escaped_pipe")


def test_criteria_row_plain_row_regression():
    """Ensure simple rows still parse after fix."""
    line = '| G-M1-1 | Tests pass | `pytest -q` | Exit 0 |'
    m = ptt.CRITERIA_ROW_RE.match(line)
    assert m is not None, f"regex failed on plain row: {line!r}"
    assert_eq(m.group(1), "G-M1-1", "criterion id")
    assert_eq(m.group(2).strip(), "Tests pass", "criterion description")
    assert_eq(m.group(3).strip(), "`pytest -q`", "verification")
    assert_eq(m.group(4).strip(), "Exit 0", "pass criterion")
    print("PASS: test_criteria_row_plain_row_regression")


def test_bold_task_handles_parenthetical_annotation():
    """M1.2: `**M6.1 pre-step (Claude) — text**` must parse despite `(Claude)` annotation."""
    line = "**M6.1 pre-step (Claude) — Schema-drift value verification**"
    m = ptt.BOLD_TASK_RE.match(line)
    assert m is not None, f"regex failed to match parenthetical-annotated bold task: {line!r}"
    assert m.group(1).startswith("M6.1"), f"id group: {m.group(1)!r}"
    assert "Schema-drift" in m.group(2), f"subject group: {m.group(2)!r}"
    print("PASS: test_bold_task_handles_parenthetical_annotation")


def test_bold_task_plain_regression():
    """Regression: simple bold task still parses."""
    line = "**M6.2 — Edit be-plan.md Migration 0039 (choiceMode → ENUM)**"
    m = ptt.BOLD_TASK_RE.match(line)
    assert m is not None
    assert m.group(1) == "M6.2"
    assert "Edit be-plan.md" in m.group(2)
    print("PASS: test_bold_task_plain_regression")


def test_hitl_claude_annotation_overrides():
    """M1.3: `(Claude)` parenthetical is an agent-assignment marker; never HITL."""
    assert not ptt.is_hitl("M6.1 pre-step (Claude) — Schema-drift verification"), (
        "(Claude) annotation should force non-HITL"
    )
    print("PASS: test_hitl_claude_annotation_overrides")


def test_hitl_actor_at_subject_start_is_hitl():
    """M1.3: actor at start of subject = genuine HITL assignment."""
    assert ptt.is_hitl("Ralph signs in via Clerk UI")
    assert ptt.is_hitl("Khaled merges PR 1")
    assert ptt.is_hitl("Ralph provides resume UUID")
    print("PASS: test_hitl_actor_at_subject_start_is_hitl")


def test_hitl_actor_in_middle_is_not_hitl():
    """M1.3: actor mentioned in passing != HITL."""
    assert not ptt.is_hitl("Cherry-pick commits Ralph fixed yesterday"), (
        "Ralph in object position should not flag HITL"
    )
    assert not ptt.is_hitl("Update migration file; ref Khaled's earlier doc")
    print("PASS: test_hitl_actor_in_middle_is_not_hitl")


def test_hitl_discord_ping_flagged():
    """M1.3 under-detection guard: Discord/ping phrases must flag HITL."""
    assert ptt.is_hitl("Optional Discord ping to Khaled re: updated docs")
    assert ptt.is_hitl("ping Khaled in #sprint-4 channel")
    print("PASS: test_hitl_discord_ping_flagged")


def test_hitl_action_marker_still_triggers():
    """M1.3: unambiguous UI action markers still flag HITL anywhere in text."""
    assert ptt.is_hitl("Upload screenshot of deployment status")
    assert ptt.is_hitl("Paste the new UUID into env file")  # "pastes" form
    print("PASS: test_hitl_action_marker_still_triggers")


def test_kind_petting_goblet_hitl_count_target():
    """M1.3 integration: total HITL count should be ≤ 15 (was 22 pre-fix)."""
    plan_path = Path.home() / ".claude/plans/kind-petting-goblet.md"
    if not plan_path.exists():
        print(f"SKIP: {plan_path} not present")
        return
    data = ptt.parse(plan_path.read_text(encoding="utf-8"))
    hitl_count = sum(1 for m in data["milestones"] for t in m["tasks"] if t["hitl"])
    assert hitl_count <= 15, f"expected ≤15 HITL tasks, got {hitl_count}"
    print(f"PASS: test_kind_petting_goblet_hitl_count_target (count={hitl_count})")


def test_kind_petting_goblet_m6_task_count():
    """Integration: M6 should have 10 tasks."""
    plan_path = Path.home() / ".claude/plans/kind-petting-goblet.md"
    if not plan_path.exists():
        print(f"SKIP: {plan_path} not present")
        return
    data = ptt.parse(plan_path.read_text(encoding="utf-8"))
    m6 = next((ms for ms in data["milestones"] if ms["id"] == "M6"), None)
    assert m6 is not None, "M6 not parsed"
    assert len(m6["tasks"]) == 10, (
        f"expected 10 M6 tasks, got {len(m6['tasks'])}: {[t['id'] for t in m6['tasks']]}"
    )
    print(f"PASS: test_kind_petting_goblet_m6_task_count (10 tasks)")


def test_kind_petting_goblet_g_m0_4_detected():
    """Integration: parsing kind-petting-goblet.md should detect ≥ 4 G-M0 criteria."""
    plan_path = Path.home() / ".claude/plans/kind-petting-goblet.md"
    if not plan_path.exists():
        print(f"SKIP: {plan_path} not present")
        return
    data = ptt.parse(plan_path.read_text(encoding="utf-8"))
    m0 = next((ms for ms in data["milestones"] if ms["id"] == "M0"), None)
    assert m0 is not None, "M0 milestone not parsed"
    gate = m0.get("gate")
    assert gate is not None, "M0 gate not parsed"
    criteria = gate.get("criteria", [])
    assert len(criteria) >= 4, (
        f"expected ≥4 G-M0 criteria, got {len(criteria)}: {[c['id'] for c in criteria]}"
    )
    print(f"PASS: test_kind_petting_goblet_g_m0_4_detected (found {len(criteria)} criteria)")


if __name__ == "__main__":
    tests = [
        test_criteria_row_handles_escaped_pipe,
        test_criteria_row_plain_row_regression,
        test_bold_task_handles_parenthetical_annotation,
        test_bold_task_plain_regression,
        test_hitl_claude_annotation_overrides,
        test_hitl_actor_at_subject_start_is_hitl,
        test_hitl_actor_in_middle_is_not_hitl,
        test_hitl_action_marker_still_triggers,
        test_hitl_discord_ping_flagged,
        test_kind_petting_goblet_hitl_count_target,
        test_kind_petting_goblet_m6_task_count,
        test_kind_petting_goblet_g_m0_4_detected,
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
