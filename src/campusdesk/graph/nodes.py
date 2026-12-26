import logging
import sys
from typing import Any

from .state import CampusDeskState

logger = logging.getLogger("campusdesk.graph")
if not logger.handlers:
    handler = logging.StreamHandler(sys.stderr)
    handler.setFormatter(logging.Formatter("[%(levelname)s] %(name)s: %(message)s"))
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)

READ_ONLY_BADGE = "[Read-Only / Manual Turn-In]"


# ---------------------------------------------------------------------------
# Phase 2 & Phase 3 Dependency Adapters (with deterministic offline stubs)
# When Phases 2 & 3 finish their modules, these imports automatically take over.
# ---------------------------------------------------------------------------
def _get_rubric_by_id(rubric_id: str) -> dict[str, Any] | None:
    try:
        from campusdesk.db.repository import get_rubric_by_id
        return get_rubric_by_id(rubric_id)
    except ImportError:
        logger.debug("DB module not yet implemented; using stub rubric for %s", rubric_id)
        return {
            "id": rubric_id,
            "course": "CS301",
            "filename_regex": r"^[0-9A-Za-z]+_Lab[0-9]+\.pdf$",
            "required_sections": ["Abstract", "Methodology", "Results", "References"],
        }


def _load_exams_and_deadlines(days_ahead: int = 14) -> list[dict[str, Any]]:
    try:
        from campusdesk.db.repository import load_exams_and_deadlines
        return load_exams_and_deadlines(days_ahead=days_ahead)
    except ImportError:
        logger.debug("DB module not yet implemented; using stub schedule rows")
        return [
            {
                "id": "dl-1",
                "title": "OS Lab 4 Report",
                "category": "lab",
                "due_at": "2026-12-28T23:59:00",
                "effort_hours": 6.0,
                "buffer_mins": 30,
            },
            {
                "id": "dl-2",
                "title": "Algorithms Quiz 2",
                "category": "exam",
                "due_at": "2026-12-29T10:00:00",
                "effort_hours": 3.0,
                "buffer_mins": 45,
            },
        ]


def _save_audit_snapshot(snapshot: dict[str, Any]) -> int:
    try:
        from campusdesk.db.repository import save_audit_snapshot
        return save_audit_snapshot(snapshot)
    except ImportError:
        logger.debug("DB module not yet implemented; returning stub snapshot id=1")
        return 1


def _check_rubric_and_filename(draft_path: str, rubric: dict[str, Any]) -> dict[str, Any]:
    try:
        from campusdesk.tools.rubric_guard import check_rubric_and_filename
        return check_rubric_and_filename(draft_path, rubric)
    except ImportError:
        logger.debug("Tools module not yet implemented; using stub rubric check")
        # Simple deterministic check so both pass & fail paths can be tested cleanly
        if "bad" in draft_path.lower() or "final_v2" in draft_path.lower():
            return {
                "status": "fail",
                "missing_items": ["Filename does not match required pattern", "Missing section: References"],
                "notes": ["Rename file to <RollNo>_Lab<Num>.pdf and add References section."],
            }
        return {
            "status": "pass",
            "missing_items": [],
            "notes": ["Filename and required sections verified against stub rubric."],
        }


def _score_clashes(schedule_rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    try:
        from campusdesk.tools.clash_engine import score_clashes
        return score_clashes(schedule_rows)
    except ImportError:
        logger.debug("Tools module not yet implemented; using stub clash scorer")
        if len(schedule_rows) < 2:
            return []
        return [
            {
                "title": schedule_rows[0]["title"],
                "score": 8.5,
                "overlap_with": schedule_rows[1]["title"],
                "reason": "High combined effort (9.0h) within 12 hours of next evaluation.",
            }
        ]


def _export_ics_and_summary(report: dict[str, Any], fmt: str = "markdown") -> dict[str, str]:
    try:
        from campusdesk.tools.exporters import export_ics_and_summary
        return export_ics_and_summary(report, fmt=fmt)
    except ImportError:
        logger.debug("Tools module not yet implemented; using stub export paths")
        ext = "csv" if fmt == "csv" else "md"
        return {
            "ics_path": "data/exports/campusdesk_schedule.ics",
            "summary_path": f"data/exports/readiness_summary.{ext}",
        }


# LangGraph Node Functions
def check_rubric_and_filename_node(state: CampusDeskState) -> dict[str, Any]:
    """Node 1: Load rubric and validate the student's draft filename & sections."""
    rubric_id = state.get("rubric_id", "")
    draft_path = state.get("draft_path", "")

    rubric = _get_rubric_by_id(rubric_id)
    if rubric is None:
        return {
            "rubric": None,
            "rubric_result": {
                "status": "fail",
                "missing_items": [f"Rubric '{rubric_id}' not found."],
                "notes": ["Check your rubric_id or load sample fixtures."],
            },
            "needs_fix": True,
            "read_only_badge": READ_ONLY_BADGE,
        }

    result = _check_rubric_and_filename(draft_path, rubric)
    needs_fix = result.get("status") != "pass"

    return {
        "rubric": rubric,
        "rubric_result": result,
        "needs_fix": needs_fix,
        "read_only_badge": READ_ONLY_BADGE,
    }


def load_exams_and_deadlines_node(state: CampusDeskState) -> dict[str, Any]:
    """Node 2: Load upcoming exams, labs, and deadlines from local SQLite (or stub)."""
    days_ahead = state.get("days_ahead", 14)
    rows = _load_exams_and_deadlines(days_ahead=days_ahead)
    return {
        "schedule_rows": rows,
        "read_only_badge": READ_ONLY_BADGE,
    }


def score_clashes_and_export_node(state: CampusDeskState) -> dict[str, Any]:
    """Node 3: Score effort-weighted clashes and generate .ics + summary exports."""
    schedule_rows = state.get("schedule_rows", [])
    fmt = state.get("export_format", "markdown")

    ranked_clashes = _score_clashes(schedule_rows)
    report_preview = {
        "rubric_result": state.get("rubric_result"),
        "ranked_clashes": ranked_clashes,
        "read_only_badge": READ_ONLY_BADGE,
    }
    export_paths = _export_ics_and_summary(report_preview, fmt=fmt)

    return {
        "ranked_clashes": ranked_clashes,
        "export_paths": export_paths,
        "read_only_badge": READ_ONLY_BADGE,
    }


def save_audit_snapshot_node(state: CampusDeskState) -> dict[str, Any]:
    """Node 4: Persist the audit outcome locally so students can fix & re-verify."""
    rubric_result = state.get("rubric_result", {})
    ranked_clashes = state.get("ranked_clashes", [])
    top_clash_score = max((c.get("score", 0.0) for c in ranked_clashes), default=0.0)

    snapshot = {
        "rubric_id": state.get("rubric_id", ""),
        "draft_name": state.get("draft_path", ""),
        "status": rubric_result.get("status", "unknown"),
        "missing_items": rubric_result.get("missing_items", []),
        "clash_score": top_clash_score,
    }
    snapshot_id = _save_audit_snapshot(snapshot)
    return {
        "snapshot_id": snapshot_id,
        "read_only_badge": READ_ONLY_BADGE,
    }


def simulate_cgpa_impact_node(state: CampusDeskState) -> dict[str, Any]:
    """Optional Post-MVP Node: What-if CGPA scenario recalculator."""
    cgpa_input = state.get("cgpa_input", {})
    return {
        "optional_result": {
            "flow": "cgpa",
            "status": "stub",
            "message": "CGPA scenario engine scheduled for Post-MVP.",
            "received": cgpa_input,
        },
        "read_only_badge": READ_ONLY_BADGE,
    }


def match_role_skill_gap_node(state: CampusDeskState) -> dict[str, Any]:
    """Optional Post-MVP Node: Syllabus-to-resume internship skill-gap matcher."""
    role_input = state.get("role_input", {})
    return {
        "optional_result": {
            "flow": "skill_match",
            "status": "stub",
            "message": "Role skill-gap matcher scheduled for Post-MVP.",
            "received": role_input,
        },
        "read_only_badge": READ_ONLY_BADGE,
    }