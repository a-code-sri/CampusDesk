from .state import CampusDeskState


def route_entry_mode(state: CampusDeskState) -> str:
    """Route incoming triage request to the appropriate subgraph path."""
    mode = state.get("mode", "audit")
    if mode == "clash_only":
        return "load_schedule"
    if mode == "cgpa":
        return "cgpa_node"
    if mode == "skill_match":
        return "skill_match_node"
    return "check_rubric"


def route_after_export(state: CampusDeskState) -> str:
    """Persist audit snapshots only when a rubric audit was performed."""
    if state.get("mode", "audit") == "audit":
        return "save_snapshot"
    return "end"