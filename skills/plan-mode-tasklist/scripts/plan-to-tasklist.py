#!/usr/bin/env python3
"""
plan-to-tasklist.py — parse a plan-mode-tasklist-compatible markdown plan
into a JSON structure (or summary) that Claude can consume to wire
TodoWrite entries efficiently.

Usage:
    python3 plan-to-tasklist.py <plan-file.md> [--format json|summary]
    python3 plan-to-tasklist.py ~/.claude/plans/kind-petting-goblet.md
    python3 plan-to-tasklist.py <plan-file.md> --format json > /tmp/plan.json

Recognizes:
    - Milestones: `### M\\d+` H3 headers (M0, M1, …)
    - Gates (Format A): `- [ ] 🚦 **GATE M{N}→M{N+1}**` checkbox
    - Gates (Format B): `#### 🚦 GATE M{N} → M{N+1}` H4 header with criteria table
    - Work-tasks (Format 1/2): `- [ ] M#.N — <desc>` checkbox
    - Work-tasks (Format 3): `**M#.N — <desc>**` bold-prefix header
    - Linear ticket refs: \\b(RES|GOC)-\\d+\\b
    - HITL markers: Ralph, Khaled, manually, confirm, screenshot, clicks, etc.
    - Parallel tracks: "parallel-safe", "independent of M\\d", "async parallel"

Output:
    - `summary` (default): human-readable multi-line breakdown
    - `json`: structured data for programmatic consumption (Claude reads, emits TaskCreates)
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ACTOR_MARKERS = ["Ralph", "Khaled", "the user", "operator", "reviewer", "stakeholder"]
ACTION_MARKERS = [
    "manually", "attest", "screenshot", "sign-off", "approves", "approve",
    "clicks", "click", "signs in", "sign in", "uploads", "upload",
    "merges", "merge", "pastes", "paste", "via UI", "via Clerk",
]
HITL_MARKERS = ACTOR_MARKERS + ACTION_MARKERS  # Kept for any external consumers

# Compiled detectors (used by is_hitl):
_ACTION_RE = re.compile(
    r"\b(manually|attest(?:s|ing|ed)?|screenshot|sign-?off|"
    r"approves?|approved|clicks?|signs?\s+in|uploads?|merges?|pastes?|"
    r"via\s+UI|via\s+Clerk|"
    r"Discord\s+ping|pings?\s+(?:Khaled|Ralph|@\w+)|"
    r"confirms?\s+manually|confirms?\s+via\s+screenshot)\b",
    re.IGNORECASE,
)
_ACTOR_SUBJECT_RE = re.compile(
    r"^\s*(?:optional\s+|ask\s+|\[hitl\]\s+)?"
    r"(Ralph|Khaled|the\s+user|operator|reviewer|stakeholder)\b",
    re.IGNORECASE,
)
_CLAUDE_ANNOTATION_RE = re.compile(r"\(\s*claude\s*\)", re.IGNORECASE)

TASK_RE = re.compile(r"^(?:- \[ \]|\*\*)(M\d+\.[0-9a-z-]+(?: pre-\w+)?)\s*[—:-]\s*(.+?)(?:\*\*)?$")
CHECKBOX_TASK_RE = re.compile(r"^- \[ \] (M\d+\.[0-9a-z-]+(?: pre-\w+)?)\s*[—:-]\s*(.+)$")
BOLD_TASK_RE = re.compile(
    r"^\*\*"
    r"(M\d+\.[0-9a-z-]+(?: pre-\w+)?)"
    r"(?:\s*\([^)]*\))?"            # optional parenthetical annotation, e.g. "(Claude)"
    r"\s*[—:-]\s*"
    r"(.+?)"
    r"\*\*\s*$"
)

MILESTONE_RE = re.compile(r"^### (M\d+)\s+[—-]\s+(.+?)(?:\s+\(.*\))?\s*$")
GATE_B_RE = re.compile(r"^#### 🚦 GATE\s+(M\d+\s*[→-]*\s*(?:M\d+|terminal|complete|[^(]*))\s*\(?(.*)\)?\s*$")
GATE_A_RE = re.compile(r"^- \[ \] 🚦 \*\*GATE\s+(M\d+\s*[→-]+\s*M\d+)\*\*")
CRITERIA_ROW_RE = re.compile(
    r"^\|\s*(G-\w+-\d+)\s*"
    r"\|\s*((?:[^|\\]|\\.)+?)\s*"
    r"\|\s*((?:[^|\\]|\\.)+?)\s*"
    r"\|\s*((?:[^|\\]|\\.)+?)\s*"
    r"\|\s*$"
)
PARALLEL_RE = re.compile(r"parallel[- ]safe|independent of M\d|async parallel|can run anytime", re.I)
TICKET_RE = re.compile(r"\b(RES|GOC)-\d+\b")


def is_hitl(text: str) -> bool:
    """Return True if `text` describes a human-in-the-loop task.

    Rules (tightened 2026-04-23, M1.3):
    1. `(Claude)` parenthetical annotation is an explicit agent-assignment marker
       and forces non-HITL regardless of other content.
    2. Any ACTION marker (unambiguous UI / manual verbs like "manually",
       "clicks", "pastes", "screenshot", "via UI") anywhere in text → HITL.
    3. An ACTOR marker (Ralph, Khaled, etc.) triggers HITL *only* when it
       appears at the start of the subject — i.e., grammatical-subject position.
       Mere mention elsewhere is NOT HITL (former bug: "Cherry-pick commits
       Ralph fixed last week" was flagged HITL).
    """
    if _CLAUDE_ANNOTATION_RE.search(text):
        return False
    if _ACTION_RE.search(text):
        return True
    if _ACTOR_SUBJECT_RE.match(text):
        return True
    return False


def detect_actor(text: str) -> str | None:
    for name in ("Ralph", "Khaled"):
        if name in text:
            return name.lower()
    if "the user" in text.lower():
        return "user"
    if "operator" in text.lower():
        return "operator"
    return None


def extract_tickets(text: str) -> list[str]:
    return sorted({m.group(0) for m in TICKET_RE.finditer(text)})


def _truncate(s: str, limit: int = 70) -> str:
    return s if len(s) <= limit else s[: limit - 1].rstrip() + "…"


def parse(content: str) -> dict:
    lines = content.splitlines()
    milestones: list[dict] = []
    current: dict | None = None

    i = 0
    while i < len(lines):
        line = lines[i]

        # Milestone boundary
        m = MILESTONE_RE.match(line)
        if m:
            if current:
                milestones.append(current)
            current = {
                "id": m.group(1),
                "name": m.group(2).strip(),
                "tasks": [],
                "gate": None,
                "parallel_track": False,
                "linear_tickets": [],
                "start_line": i + 1,
            }
            i += 1
            continue

        if current is None:
            i += 1
            continue

        # Parallel-track marker (anywhere in milestone text)
        if PARALLEL_RE.search(line):
            current["parallel_track"] = True

        # Format B gate (H4 header + criteria table)
        g = GATE_B_RE.match(line)
        if g:
            criteria: list[dict] = []
            j = i + 1
            gate_block_text = line
            while j < len(lines):
                cl = lines[j]
                if MILESTONE_RE.match(cl) or cl.startswith("#### "):
                    break
                gate_block_text += "\n" + cl
                tr = CRITERIA_ROW_RE.match(cl)
                if tr:
                    row_text = f"{tr.group(2)} {tr.group(3)} {tr.group(4)}"
                    criteria.append({
                        "id": tr.group(1).strip(),
                        "description": tr.group(2).strip(),
                        "verification": tr.group(3).strip(),
                        "pass_criterion": tr.group(4).strip(),
                        "hitl": is_hitl(row_text),
                        "actor": detect_actor(row_text),
                    })
                j += 1
            current["gate"] = {
                "id": f"G-{current['id']}",
                "format": "B",
                "transition": g.group(1).strip(),
                "criteria": criteria,
                "linear_tickets": extract_tickets(gate_block_text),
                "has_hitl": any(c["hitl"] for c in criteria),
            }
            i = j
            continue

        # Format A gate (checkbox)
        ga = GATE_A_RE.match(line)
        if ga:
            current["gate"] = {
                "id": f"G-{current['id']}",
                "format": "A",
                "transition": ga.group(1).strip(),
                "criteria": [],  # would parse indented table; skip for now
                "linear_tickets": extract_tickets(line),
                "has_hitl": False,
            }
            i += 1
            continue

        # Work-task — checkbox format (Format 1 or 2)
        cb = CHECKBOX_TASK_RE.match(line)
        if cb:
            tid, tdesc = cb.group(1).strip(), cb.group(2).strip()
            current["tasks"].append({
                "id": tid,
                "subject": _truncate(tdesc),
                "description": tdesc,
                "format": "checkbox",
                "hitl": is_hitl(tdesc),
                "actor": detect_actor(tdesc),
                "linear_tickets": extract_tickets(tdesc),
            })
            i += 1
            continue

        # Work-task — bold-prefix format (Format 3)
        bp = BOLD_TASK_RE.match(line)
        if bp:
            tid, tsubj = bp.group(1).strip(), bp.group(2).strip()
            # Body = subsequent lines until next task/milestone/gate boundary
            body_lines: list[str] = []
            j = i + 1
            while j < len(lines):
                nxt = lines[j]
                if (BOLD_TASK_RE.match(nxt) or CHECKBOX_TASK_RE.match(nxt)
                        or MILESTONE_RE.match(nxt) or nxt.startswith("#### ")):
                    break
                body_lines.append(nxt)
                j += 1
            body = "\n".join(body_lines).strip()
            tdesc_full = f"{tsubj}\n\n{body}" if body else tsubj
            current["tasks"].append({
                "id": tid,
                "subject": _truncate(tsubj),
                "description": tdesc_full,
                "format": "bold-prefix",
                "hitl": is_hitl(tsubj + " " + body),
                "actor": detect_actor(tsubj + " " + body),
                "linear_tickets": extract_tickets(tsubj + " " + body),
            })
            i = j
            continue

        i += 1

    if current:
        milestones.append(current)

    # Aggregate Linear tickets per milestone
    for ms in milestones:
        ticket_set: set[str] = set()
        for t in ms["tasks"]:
            ticket_set.update(t["linear_tickets"])
        if ms.get("gate"):
            ticket_set.update(ms["gate"].get("linear_tickets", []))
        ms["linear_tickets"] = sorted(ticket_set)

    return {"milestones": milestones}


_SYNC_TASK_LINE_RE = re.compile(
    r"^- \[ \] (M\d+\.[0-9a-z-]+(?: pre-\w+)?)\s*[—:\-]\s*(.+)$"
)
_SYNC_GATE_HEADER_RE = re.compile(r"^#### 🚦 GATE\b(.*)$")
_SYNC_GATE_CHECKBOX_RE = re.compile(
    r"^- \[ \] 🚦 \*\*GATE\b([^*]*)\*\*\s*(.*)$"
)


def _normalize_gate_id(s: str) -> str:
    """Canonicalize gate id/transition to a compact comparable form.

    Handles both transition gates (GATE M{N}→M{N+1}) and terminal gates (GATE M{N}).
    Truncates trailing annotation text (e.g., '— ✅ CLOSED <date>, commit <sha>') so
    Format B H4 headers with close-state metadata still normalize cleanly.

    Examples:
        'GATE M0→M1'                              → 'GATEM0M1'
        '🚦 GATE M0 → M1 (note)'                  → 'GATEM0M1'
        'GATE M0 — M1'                            → 'GATEM0M1'  (em-dash as arrow)
        'GATE M6'                                 → 'GATEM6'    (terminal gate)
        '#### 🚦 GATE M6 — Khaled (✅ CLOSED...)'  → 'GATEM6'    (Format B header w/ annotation)
    """
    # Strip structural punctuation + em-dash (U+2014) so em-dash-as-arrow works.
    stripped = re.sub(r"[\s→\-—()]", "", s)
    stripped = stripped.replace("🚦", "").upper()
    # Match transition gate (GATEM\d+M\d+) OR terminal gate (GATEM\d+).
    # re.search finds the first match, so trailing annotation text after the gate
    # id is truncated automatically.
    m = re.search(r"GATEM\d+(?:M\d+)?", stripped)
    return m.group(0) if m else stripped


def sync_plan(plan_text: str, tasklist: list[dict]) -> str:
    """Return new plan text with task/gate status synced from tasklist.

    Behaviors:
      - Completed work-tasks: flip `- [ ] M#.N — ...` → `- [x] M#.N — ... ✅ EXECUTED {date}`
        (plus optional evidence_summary suffix).
      - Completed gates: append `**Status:** ✅ CLOSED {date}` line after the H4 header.
      - Incomplete work-tasks: left as-is.
      - Unknown status values: treated as incomplete (no change).

    Zero-deletion guarantee: output line count >= input line count.
    """
    completed_task_ids = {
        t["id"]: t for t in tasklist if t.get("status") == "completed"
    }
    # Build a gate-id → task map keyed on the normalized id
    completed_gate_by_norm = {
        _normalize_gate_id(t["id"]): t
        for t in tasklist
        if t.get("status") == "completed" and "GATE" in t.get("id", "").upper()
    }

    # Detect original line ending so CRLF-authored (Windows) plans round-trip without
    # silent EOL conversion. Default to LF if the file uses no line endings at all.
    eol = "\r\n" if "\r\n" in plan_text else "\n"
    original_lines = plan_text.splitlines(keepends=False)
    out_lines: list[str] = []

    for line in original_lines:
        # Format A gate (checkbox `- [ ] 🚦 **GATE ...**`) — flip + annotate inline
        gcb = _SYNC_GATE_CHECKBOX_RE.match(line)
        if gcb:
            norm = _normalize_gate_id(line)
            gate_task = completed_gate_by_norm.get(norm)
            if gate_task:
                completed_at = gate_task.get("completed_at", "")
                evidence = gate_task.get("evidence_summary", "")
                evidence_suffix = f" — {evidence}" if evidence else ""
                flipped = line.replace("- [ ]", "- [x]", 1)
                out_lines.append(f"{flipped} ✅ CLOSED {completed_at}{evidence_suffix}")
                continue

        # Work-task checkbox flip (Format 1/2)
        m = _SYNC_TASK_LINE_RE.match(line)
        if m:
            task_id = m.group(1).strip()
            task = completed_task_ids.get(task_id)
            if task:
                completed_at = task.get("completed_at", "")
                evidence = task.get("evidence_summary", "")
                evidence_suffix = f" — {evidence}" if evidence else ""
                out_lines.append(
                    f"- [x] {task_id} — {m.group(2)} ✅ EXECUTED {completed_at}{evidence_suffix}"
                )
                continue

        # Format B gate header (H4 `#### 🚦 GATE ...`) — annotation below header
        gm = _SYNC_GATE_HEADER_RE.match(line)
        if gm:
            out_lines.append(line)
            norm = _normalize_gate_id(line)
            gate_task = completed_gate_by_norm.get(norm)
            if gate_task:
                out_lines.append(
                    f"**Status:** ✅ CLOSED {gate_task.get('completed_at', '')}"
                )
            continue

        out_lines.append(line)

    # Zero-deletion runtime guarantee (v1.6 W1-fix T2 #6).
    # The tests cover this, but asserting at runtime catches any future regression
    # that tests haven't yet been written for.
    assert len(out_lines) >= len(original_lines), (
        f"sync_plan violated zero-deletion rule: "
        f"{len(out_lines)} out_lines vs {len(original_lines)} original_lines"
    )

    result = eol.join(out_lines)
    # Preserve trailing newline if original had one (CRLF or LF)
    if plan_text.endswith("\r\n") or (plan_text.endswith("\n") and not plan_text.endswith("\r\n")):
        result += eol
    return result


_RECONCILE_TASK_LINE_RE = re.compile(
    # L8 fix: allow optional `~~id~~` strikethrough wrapping so reconcile can parse
    # --sync-plan's own output (which emits `- [x] ~~M0.1~~ ✅ EXECUTED date —`).
    # Trailing delimiter relaxed — the milestone-id match is the anchor; whatever
    # follows (em-dash, tilde-close, emoji, etc.) is not structurally required.
    r"^- \[([ x])\] (?:~~)?(M\d+\.[0-9a-z-]+(?: pre-\w+)?)(?:~~)?"
)
_RECONCILE_FORMAT_A_GATE_RE = re.compile(
    r"^- \[([ x])\] 🚦 \*\*GATE\b([^*]*)\*\*"
)
_RECONCILE_FORMAT_B_HEADER_RE = re.compile(r"^#### 🚦 GATE\b(.*)$")
_RECONCILE_FORMAT_B_CLOSED_RE = re.compile(
    r"(?:✅\s*CLOSED|\*\*Status:\*\*\s*✅)"
)


_SUBJECT_ID_RE = re.compile(r"^(M\d+\.[0-9a-z-]+(?: pre-\w+)?)")
_SUBJECT_GATE_RE = re.compile(
    r"^(?:🚦\s*)?GATE\s*(M\d+(?:\s*[→-]\s*M\d+)?)"
)


def _normalize_tasklist_input(tasklist):
    """C (Wave 2 / rich-schema auto-detect): accept multiple input shapes and
    normalize to a flat list of {id, status, plan?} dicts with milestone-style ids.

    Accepts:
      - Flat list: `[{id, status, plan?}, ...]` (canonical)
      - Rich dict: `{meta, tasks: [...], ...}` — extracts from `tasks` key
      - Numeric-id tasks with subjects: `{id: 106, subject: "M2.1 — foo", status}`
        → extracts "M2.1" from subject and uses it as the comparison id.

    The `subject → id` extraction lets the skill consume other Claude instances'
    TaskList exports directly, without manual transformation.
    """
    # Accept rich schema: {meta, tasks: [...]} → use the tasks list
    if isinstance(tasklist, dict):
        tasklist = tasklist.get("tasks", [])

    normalized = []
    for t in tasklist:
        if not isinstance(t, dict):
            continue
        tid = t.get("id")
        # If id is numeric or not milestone-shaped, try extracting from subject.
        needs_extraction = (
            isinstance(tid, int)
            or (isinstance(tid, str) and not _SUBJECT_ID_RE.match(tid) and "GATE" not in tid.upper())
            or tid is None
        )
        if needs_extraction:
            subj = t.get("subject", "") or ""
            m = _SUBJECT_ID_RE.match(subj)
            if m:
                t = {**t, "id": m.group(1)}
            else:
                m = _SUBJECT_GATE_RE.match(subj)
                if m:
                    t = {**t, "id": f"GATE {m.group(1)}"}
                else:
                    # Extraction failed — task will land in tasklist_only.
                    # Coerce id to string so downstream `.upper()` calls don't crash
                    # on numeric TaskList row-number ids.
                    t = {**t, "id": str(t.get("id", subj[:30] or "unknown"))}
        normalized.append(t)
    return normalized


def reconcile(plan_text: str, tasklist, plan_filter: str | None = None) -> dict:
    """Detect drift between plan-body state and tasklist state (reverse sync).

    Read-only: returns a diff report, never mutates.

    Parses the plan for completion signals:
      * `- [x] M#.N` work-task → plan says completed
      * `- [ ] M#.N` work-task → plan says pending
      * `- [x] 🚦 **GATE ...**` (Format A, flipped) → plan says gate closed
      * `- [ ] 🚦 **GATE ...**` (Format A, unflipped) → plan says gate pending
      * `#### 🚦 GATE ...` + adjacent `**Status:** ✅ CLOSED` line → Format B closed
      * `#### 🚦 GATE ...` without adjacent close annotation → Format B pending

    `plan_filter` (v1.6 Wave 2 / Approach 3): if provided, filter tasklist entries
    to only those whose `plan` metadata matches (basename string comparison).
    Entries without a `plan` field are kept (backward-compat: absent = any-plan).
    This isolates the comparison from cross-plan namespace collisions (Finding L6).

    Returns five buckets:
      - plan_done_tasklist_pending: plan `[x]` but tasklist status ≠ completed
      - tasklist_done_plan_pending: tasklist completed but plan `[ ]`
      - plan_only: task id in plan, missing from tasklist
      - tasklist_only: task id in tasklist, missing from plan
      - aligned: states match
    """
    # C: normalize input shape FIRST (handles rich {meta, tasks} dict + subject→id extraction).
    tasklist = _normalize_tasklist_input(tasklist)

    if plan_filter is not None:
        # Keep entries whose plan matches OR whose plan is absent (legacy/unstamped).
        tasklist = [
            t for t in tasklist
            if t.get("plan") is None or t.get("plan") == plan_filter
        ]

    plan_state: dict[str, str] = {}
    lines = plan_text.splitlines()
    for i, line in enumerate(lines):
        m = _RECONCILE_TASK_LINE_RE.match(line)
        if m:
            plan_state[m.group(2)] = "completed" if m.group(1) == "x" else "pending"
            continue
        ga = _RECONCILE_FORMAT_A_GATE_RE.match(line)
        if ga:
            norm_id = _normalize_gate_id(line)
            plan_state[norm_id] = "completed" if ga.group(1) == "x" else "pending"
            continue
        gb = _RECONCILE_FORMAT_B_HEADER_RE.match(line)
        if gb:
            norm_id = _normalize_gate_id(line)
            is_closed = False
            for j in range(i + 1, min(i + 4, len(lines))):
                if _RECONCILE_FORMAT_B_CLOSED_RE.search(lines[j]):
                    is_closed = True
                    break
            plan_state[norm_id] = "completed" if is_closed else "pending"
            continue

    tasklist_state: dict[str, str] = {}
    for t in tasklist:
        tid = t["id"]
        key = _normalize_gate_id(tid) if "GATE" in tid.upper() else tid
        tasklist_state[key] = t.get("status", "pending")

    result = {
        "plan_done_tasklist_pending": [],
        "tasklist_done_plan_pending": [],
        "plan_only": [],
        "tasklist_only": [],
        "aligned": [],
    }
    for key in set(plan_state) | set(tasklist_state):
        p = plan_state.get(key)
        t = tasklist_state.get(key)
        if p is not None and t is None:
            result["plan_only"].append({"id": key, "plan_state": p})
        elif t is not None and p is None:
            result["tasklist_only"].append({"id": key, "tasklist_state": t})
        elif p == "completed" and t != "completed":
            result["plan_done_tasklist_pending"].append(
                {"id": key, "plan_state": p, "tasklist_state": t}
            )
        elif t == "completed" and p != "completed":
            result["tasklist_done_plan_pending"].append(
                {"id": key, "plan_state": p, "tasklist_state": t}
            )
        else:
            result["aligned"].append({"id": key, "state": p})
    return result


def filter_by_scope(data: dict, scope: list[str]) -> dict:
    """Filter parsed plan data to only milestones whose id is in `scope`.

    Gates stay attached to their milestones (they live inside each milestone dict).
    Cross-chain deps referencing out-of-scope milestones are NOT auto-pruned —
    the caller must decide whether to warn or strip those edges.
    """
    scope_set = set(scope)
    return {
        "milestones": [m for m in data["milestones"] if m["id"] in scope_set]
    }


def summarize(data: dict) -> str:
    ms_list = data["milestones"]
    total_tasks = sum(len(m["tasks"]) for m in ms_list)
    total_gates = sum(1 for m in ms_list if m.get("gate"))
    total_hitl_tasks = sum(1 for m in ms_list for t in m["tasks"] if t["hitl"])
    total_hitl_criteria = sum(
        len([c for c in (m.get("gate") or {}).get("criteria", []) if c["hitl"]])
        for m in ms_list
    )
    all_tickets: set[str] = set()
    for m in ms_list:
        all_tickets.update(m["linear_tickets"])
    parallel_tracks = [m["id"] for m in ms_list if m.get("parallel_track")]

    lines = [
        f"Milestones:      {len(ms_list)}",
        f"Gates:           {total_gates}",
        f"Work-tasks:      {total_tasks}",
        f"HITL tasks:      {total_hitl_tasks}",
        f"HITL gate rows:  {total_hitl_criteria}",
        f"Parallel tracks: {parallel_tracks or 'none'}",
        f"Linear tickets:  {sorted(all_tickets) or 'none'}",
        "",
        "Per-milestone breakdown:",
    ]
    for m in ms_list:
        gate = m.get("gate") or {}
        gate_str = (
            f" | gate {gate.get('id','?')} format={gate.get('format','?')} "
            f"({len(gate.get('criteria', []))} criteria"
            f"{', HITL' if gate.get('has_hitl') else ''})"
            if gate else " | NO GATE"
        )
        pt = " [PARALLEL]" if m.get("parallel_track") else ""
        hitl_count = sum(1 for t in m["tasks"] if t["hitl"])
        hitl_str = f", {hitl_count} HITL" if hitl_count else ""
        lines.append(f"  {m['id']}{pt} — {m['name']} — {len(m['tasks'])} tasks{hitl_str}{gate_str}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("plan_file", help="Path to the markdown plan file")
    ap.add_argument("--format", choices=("json", "summary"), default="summary",
                    help="Output format (default: summary)")
    ap.add_argument("--scope", default=None,
                    help="Comma-separated milestone ids to keep (e.g., M2,M3). "
                         "Filters parse output before formatting.")
    ap.add_argument("--sync-plan", dest="sync_plan", default=None,
                    help="Path to tasklist JSON. Emits NEW plan text with [x] flips + "
                         "gate annotations for completed tasks. Zero-deletion rule enforced.")
    ap.add_argument("--reconcile", dest="reconcile", default=None,
                    help="Path to tasklist JSON. Emits JSON drift report of 5 state buckets "
                         "(plan_done_tasklist_pending, tasklist_done_plan_pending, "
                         "plan_only, tasklist_only, aligned). READ-ONLY diagnostic; "
                         "standalone flag — does not combine with --scope or --sync-plan.")
    ap.add_argument("--plan-filter", dest="plan_filter", default=None,
                    help="Basename filter for --reconcile. Excludes tasklist entries "
                         "whose metadata.plan is set to a different value. Entries without "
                         "a plan field are kept (backward-compat). Fixes L6 namespace "
                         "collisions when TaskList contains tasks from multiple plans.")
    args = ap.parse_args(argv)

    plan_path = Path(args.plan_file).expanduser().resolve()
    if not plan_path.exists():
        print(f"ERROR: plan file not found: {plan_path}", file=sys.stderr)
        return 1

    content = plan_path.read_text(encoding="utf-8")

    # --reconcile is standalone — refuse combinations explicitly rather than
    # silently ignore the other flag. Caller decides per-bucket what to do with
    # the diff output via AskUserQuestion, not via in-process combination.
    if args.reconcile and (args.scope or args.sync_plan):
        print(
            "ERROR: --reconcile is standalone and does not combine with --scope or "
            "--sync-plan. Run --reconcile alone to get the drift diff, then apply "
            "per-bucket actions via separate TaskUpdate / --sync-plan invocations.",
            file=sys.stderr,
        )
        return 2

    if args.reconcile:
        tasklist_path = Path(args.reconcile).expanduser().resolve()
        if not tasklist_path.exists():
            print(f"ERROR: tasklist JSON not found: {tasklist_path}", file=sys.stderr)
            return 1
        tasklist = json.loads(tasklist_path.read_text(encoding="utf-8"))
        diff = reconcile(content, tasklist, plan_filter=args.plan_filter)
        print(json.dumps(diff, indent=2, default=str))
        return 0

    # --sync-plan short-circuits: emit mutated plan text, skip parse+format path.
    # Combining with --scope is ambiguous (scope could filter the tasklist OR the
    # output lines) and currently unsupported — refuse explicitly rather than
    # silently apply one interpretation.
    if args.sync_plan and args.scope:
        print(
            "ERROR: --scope + --sync-plan are not yet supported together in v1.6 Wave 1. "
            "Run --sync-plan alone for now (filter the tasklist JSON yourself to only "
            "in-scope milestone ids). Support for combined flags is v1.6 Wave 2 scope.",
            file=sys.stderr,
        )
        return 2

    if args.sync_plan:
        tasklist_path = Path(args.sync_plan).expanduser().resolve()
        if not tasklist_path.exists():
            print(f"ERROR: tasklist JSON not found: {tasklist_path}", file=sys.stderr)
            return 1
        tasklist = json.loads(tasklist_path.read_text(encoding="utf-8"))
        print(sync_plan(content, tasklist), end="")
        return 0

    data = parse(content)

    if args.scope:
        scope = [s.strip() for s in args.scope.split(",") if s.strip()]
        data = filter_by_scope(data, scope)

    if args.format == "json":
        print(json.dumps(data, indent=2, default=str))
    else:
        print(summarize(data))
    return 0


if __name__ == "__main__":
    sys.exit(main())
