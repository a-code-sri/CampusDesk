# CampusDesk MCP — Team Roles & Build Roadmap

---

## 1. Complete Project Structure

```text
campusdesk-mcp/
├── pyproject.toml                  # Shared dependencies (mcp/fastmcp, langgraph, pydantic, icalendar)
├── README.md                       # Guided setup & first-time demo instructions
├── ROLES.md                        # This file — ownership, contracts & build phases
├── config/
│   ├── claude_desktop_config.json  # Ready-to-copy config for Claude Desktop
│   └── settings.py                 # Local paths (SQLite DB path, exports dir, fixtures dir)
├── data/
│   ├── campusdesk.db               # Local SQLite database (auto-created on first run)
│   ├── exports/                    # Generated .ics calendars & Markdown/CSV summaries
│   └── fixtures/                   # Deterministic sample data for offline demos
│       ├── sample_schedule.json
│       ├── sample_rubrics.json
│       ├── sample_grades.csv       # (Post-MVP)
│       └── sample_roles.json       # (Post-MVP)
        └──sample_internships.json # (Post-MVP)
├── src/
│   └── campusdesk/
│       ├── __init__.py
│       ├── graph/                  # [Phase 1] LangGraph StateGraph & Triage
│       │   ├── state.py
│       │   ├── nodes.py
│       │   ├── routing.py
│       │   └── builder.py
│       ├── tools/                  # [Phase 2] Agent Tools & Guardrails
│       │   ├── rubric_guard.py
│       │   ├── clash_engine.py
│       │   ├── exporters.py
│       │   ├── cgpa_calc.py        # (Post-MVP)
│       │   └── skill_matcher.py    # (Post-MVP)
            └── internship_scout.py   # (Post-MVP)
│       ├── db/                     # [Phase 3] SQLite Local DB Integration
│       │   ├── schema.py
│       │   ├── connection.py
│       │   └── repository.py
│       ├── frontend/               # Presentation Layer (Claude Desktop UI formatting)
│       │   ├── badges.py           # Persistent "[Read-Only / Manual Turn-In]" banner
│       │   └── formatters.py       # Markdown checklists & ranked conflict tables
│       └── server.py               # [Phase 4] MCP stdio Gateway (FastMCP)
└── tests/
    ├── test_graph_flow.py
    ├── test_rubric_guard.py
    ├── test_clash_engine.py
    └── test_db_repository.py
```

---

## 2. How the System Fits Together

1. **Claude Desktop (Frontend / Client):** The student interacts in plain English. No web app is needed.
2. **MCP Gateway (`server.py`):** Exposes tools over local `stdio` (`stdout` strictly reserved for MCP protocol frames; all logs go to `stderr`).
3. **LangGraph Triage Engine (`graph/`):** Runs a **deterministic `StateGraph`** pipeline—no fragile LLM guesswork. Coordinates checks, handles conditional routing (fix & re-check loop, optional CGPA/role flows), and returns one structured state object.
4. **Tools & Guardrails (`tools/`):** Pure Python validation and scoring logic (rubric/filename diff, effort-weighted clash radar, `.ics`/Markdown/CSV export).
5. **SQLite Local DB (`db/`):** Stores schedules, rubrics, and audit snapshots locally with deterministic JSON fixture fallback.

---

## 3. Build Phases & Role Responsibilities

### Phase 1: Agent Graph & Triage (`src/campusdesk/graph/`)
* **What to implement:**
  * `state.py`: Define `CampusDeskState` (TypedDict/Pydantic) holding inputs (draft path, rubric ID, mode), intermediate results (rubric checklist, schedule rows, ranked clashes, export paths), and status flags (`needs_fix`, `read_only_badge`).
  * `nodes.py`: Implement pure Python node functions that orchestrate:
    1. `check_rubric_and_filename`
    2. `load_exams_and_deadlines`
    3. `score_clashes_and_export`
    4. `save_audit_snapshot`
    5. Optional post-MVP nodes: `simulate_cgpa_impact`, `match_role_skill_gap`
  * `routing.py`: Conditional edge functions for:
    * Main audit + clash check flow
    * Human-in-the-loop fix/re-check loop
    * Optional flows (`cgpa` / `skill_match`)
  * `builder.py`: Compile the `StateGraph` and expose a single clean entry function: `run_triage(payload: dict) -> dict`.
* **How to test independently:** Use lightweight stub functions returning mock dicts matching the contracts in Section 4, verified via `tests/test_graph_flow.py`.
* **Deliverable:** Working compiled graph returning a complete deterministic report dict for both *fix-needed* and *ready* paths.

---

### Phase 2: Agent Tools & Guardrails (`src/campusdesk/tools/`)
* **What to implement:**
  * `rubric_guard.py`: Validate filename regex rules, verify attachments exist and are non-empty, and diff required sections against the assignment prompt/rubric.
  * `clash_engine.py`: Calculate opportunity-cost clash scores across overlapping exams, labs, and internship deadlines using effort weights, proximity, and travel buffers. Return a ranked conflict list.
  * `exporters.py`: Generate downloadable `.ics` calendar files and clean Markdown/CSV readiness summaries in `data/exports/`.
  - *(Post-MVP)* `cgpa_calc.py`, `skill_matcher.py`, and `internship_scout.py` (read-only public job API/RSS/fixture fetcher—no HTML scraping or logins).
* **Guardrails to enforce:**
  * Never execute network submissions or touch external Turn-In buttons.
  * Never read or store portal passwords/credentials.
  * Return explicit `status` (`"pass"` / `"fail"`) and human-readable `fix_instructions`.
* **Deliverable:** Pure Python functions matching the exact contracts expected by Phase 1's `nodes.py`, verified by `tests/test_rubric_guard.py` and `tests/test_clash_engine.py`.

---

### Phase 3: Database Integration (`src/campusdesk/db/`)
* **What to implement:**
  * `schema.py`: SQLite `CREATE TABLE` definitions for:
    * `deadlines` (id, title, category, due_at, effort_hours, buffer_mins)
    * `rubrics` (id, course, filename_regex, required_sections_json)
    * `audit_snapshots` (id, rubric_id, draft_name, status, missing_items_json, clash_score, created_at)
  * `connection.py`: Connection helper creating `data/campusdesk.db` automatically and seeding it from `data/fixtures/` if empty 
  - *(Post-MVP)* `internships` cache table or JSON fixture loader for `sample_internships.json`.
  (**Guided Starter Mode**).
  * `repository.py`: Clean data-access functions (`load_exams_and_deadlines()`, `get_rubric_by_id()`, `save_audit_snapshot()`, `get_latest_snapshot()`).
* **Deliverable:** Zero-setup local SQLite layer that seamlessly replaces Phase 1's in-memory mock stubs, verified by `tests/test_db_repository.py`.

---

### Phase 4: MCP Integration & Client Formatting (`src/campusdesk/server.py` & `frontend/`)
* **What to implement:**
  * `frontend/badges.py`: Persistent header banner — `[Read-Only / Manual Turn-In]`.
  * `frontend/formatters.py`: Convert the structured dict returned by `run_triage()` into clean Markdown checklists, ranked clash tables, and clickable/local export file paths.
  * `server.py`: FastMCP `stdio` server exposing:
    * `audit_submission_packet(draft_path: str, rubric_id: str) -> str`
    * `compute_clash_radar(days_ahead: int = 7) -> str`
    * `export_readiness_summary(format: str = "markdown") -> str`
    * *(Optional/Post-MVP)* `simulate_cgpa_impact(...)`, `match_role_skill_gap(...)`
* **Critical Technical Rule:**
  * `stdout` is strictly reserved for MCP JSON-RPC protocol frames. **Never use `print()`** in any module—route all debug/info logging to `sys.stderr`.
  * *(Post-MVP)* Called by match_role_skill_gap_node (Phase 1) -> Implemented by Tools (Phase 2)
    *def find_matching_internships(profile: dict, listings: list[dict] | None = None) -> list[dict]: ...*
* **Deliverable:** Verified end-to-end Claude Desktop integration using `config/claude_desktop_config.json`.

---

## 4. Shared Interface Contracts (Do Not Break)

To prevent merge conflicts across phases, all modules must honor these signatures:

```python
# Called by Graph (Phase 1) -> Implemented by Tools (Phase 2)
def check_rubric_and_filename(draft_path: str, rubric: dict) -> dict:
    # Returns: {"status": "pass" | "fail", "missing_items": list[str], "notes": list[str]}
    ...

def score_clashes(schedule_rows: list[dict]) -> list[dict]:
    # Returns sorted list: [{"title": str, "score": float, "overlap_with": str, "reason": str}]
    ...

def export_ics_and_summary(report: dict, fmt: str = "markdown") -> dict:
    # Returns: {"ics_path": str, "summary_path": str}
    ...

# Called by Graph (Phase 1) -> Implemented by DB (Phase 3)
def load_exams_and_deadlines(days_ahead: int = 14) -> list[dict]: ...
def get_rubric_by_id(rubric_id: str) -> dict | None: ...
def save_audit_snapshot(snapshot: dict) -> int: ...

# Called by MCP Gateway (Phase 4) -> Implemented by Graph (Phase 1)
def run_triage(payload: dict) -> dict: ...
```

---

## 5. Git & Definition of Done

* Work on a feature branch named after your phase (e.g., `feat/graph-triage`, `feat/tools-guardrails`, `feat/sqlite-db`, `feat/mcp-gateway`).
* Do not push directly to `main`; open a PR after your module's `pytest` suite passes.
* **No `print()` statements anywhere** under `src/campusdesk/`—use Python's `logging` module configured to `sys.stderr`.