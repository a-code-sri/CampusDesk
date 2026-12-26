from typing import Any, Literal, TypedDict


class CampusDeskState(TypedDict, total=False):
    # Inputs 
    mode: Literal["audit", "clash_only", "cgpa", "skill_match"]
    draft_path: str
    rubric_id: str
    days_ahead: int
    export_format: Literal["markdown", "csv"]
    cgpa_input: dict[str, Any]
    role_input: dict[str, Any]

    # Loaded Context
    rubric: dict[str, Any] | None
    schedule_rows: list[dict[str, Any]]
    previous_snapshot: dict[str, Any] | None

    # Intermediate Results
    rubric_result: dict[str, Any]
    resolved_items: list[str]
    ranked_clashes: list[dict[str, Any]]
    export_paths: dict[str, str]
    snapshot_id: int | None
    optional_result: dict[str, Any]

    # Control, Traceability & Guardrail Flags 
    needs_fix: bool
    read_only_badge: str
    execution_trace: list[str]
    duration_ms: float
    errors: list[str]