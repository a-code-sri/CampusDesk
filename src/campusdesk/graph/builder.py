from typing import Any

from langgraph.graph import END, StateGraph

from .nodes import (
    READ_ONLY_BADGE,
    check_rubric_and_filename_node,
    load_exams_and_deadlines_node,
    match_role_skill_gap_node,
    save_audit_snapshot_node,
    score_clashes_and_export_node,
    simulate_cgpa_impact_node,
)
from .routing import route_after_export, route_entry_mode
from .state import CampusDeskState


def build_triage_graph():
    """Compile the deterministic CampusDesk StateGraph."""
    graph = StateGraph(CampusDeskState)

    # Register nodes
    graph.add_node("check_rubric", check_rubric_and_filename_node)
    graph.add_node("load_schedule", load_exams_and_deadlines_node)
    graph.add_node("score_and_export", score_clashes_and_export_node)
    graph.add_node("save_snapshot", save_audit_snapshot_node)
    graph.add_node("cgpa_node", simulate_cgpa_impact_node)
    graph.add_node("skill_match_node", match_role_skill_gap_node)

    # Entry conditional routing (triage)
    graph.set_conditional_entry_point(
        route_entry_mode,
        {
            "check_rubric": "check_rubric",
            "load_schedule": "load_schedule",
            "cgpa_node": "cgpa_node",
            "skill_match_node": "skill_match_node",
        },
    )

    # Main deterministic pipeline
    graph.add_edge("check_rubric", "load_schedule")
    graph.add_edge("load_schedule", "score_and_export")
    graph.add_conditional_edges(
        "score_and_export",
        route_after_export,
        {
            "save_snapshot": "save_snapshot",
            "end": END,
        },
    )
    graph.add_edge("save_snapshot", END)

    # Optional Post-MVP routes
    graph.add_edge("cgpa_node", END)
    graph.add_edge("skill_match_node", END)

    return graph.compile()


_COMPILED_GRAPH = build_triage_graph()


def run_triage(payload: dict[str, Any]) -> dict[str, Any]:
    """Single clean entrypoint called by the Phase 4 MCP Gateway (server.py)."""
    initial_state: CampusDeskState = {
        "mode": payload.get("mode", "audit"),
        "draft_path": payload.get("draft_path", ""),
        "rubric_id": payload.get("rubric_id", "default"),
        "days_ahead": payload.get("days_ahead", 14),
        "export_format": payload.get("export_format", "markdown"),
        "cgpa_input": payload.get("cgpa_input", {}),
        "role_input": payload.get("role_input", {}),
        "read_only_badge": READ_ONLY_BADGE,
        "errors": [],
    }
    return dict(_COMPILED_GRAPH.invoke(initial_state))