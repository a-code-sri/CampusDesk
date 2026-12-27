# CampusDesk MCP

> **Local-first student readiness, clash triage, and pre-submission verification—without paid servers or auto-submit risk.**

CampusDesk MCP is a **$0, local-first (`stdio`) Model Context Protocol (MCP) server** that plugs directly into **Claude Desktop** (or Claude Code). It helps undergraduate and final-year students audit submission packets against rubrics, detect effort-weighted schedule clashes across exams/labs/internships, and export `.ics` or Markdown/CSV readiness summaries—while keeping execution 100% local and strictly **read-only / human-in-the-loop**.

---

## Core Features

### 2-Week MVP
* **Pre-Submission Rubric & Filename Guard:** Checks draft file names, attachment presence, and required sections before manual upload.
* **Opportunity-Cost Clash Radar:** Scores overlapping exams, labs, and internship deadlines using effort weights, proximity, and travel buffers.
* **Guided Starter Fixture Mode:** Includes deterministic mock JSON/CSV fixtures so first-time users can test the workflow offline with zero credential setup.
* **Persistent Read-Only Badge & Exports:** Displays a `[Read-Only / Manual Turn-In]` status bar and exports `.ics` calendar invites plus Markdown/CSV readiness summaries.

### Planned (Post-MVP)
* Live read-only Google Classroom OAuth integration
* Result-shock CGPA & eligibility cutoff recalculator
* Syllabus-to-resume internship skill-gap matcher & read-only internship scout (public job APIs/RSS/local fixtures—no scraping or logins)

---

## Architecture Overview

```text
Claude Desktop (Frontend / UI)
        │  (stdio: stdout = MCP JSON-RPC only, stderr = logs)
        ▼
MCP stdio Gateway (server.py)          [Phase 4]
        │
        ▼
LangGraph StateGraph & Triage (graph/) [Phase 1]
   ├── Tools & Guardrails (tools/)     [Phase 2]
   └── SQLite Local DB (db/)           [Phase 3]
```

* **Zero Paid Cloud Hosting:** Everything runs locally on the student's machine.
* **Deterministic Workflow:** LangGraph enforces a predictable multi-step pipeline (`check_rubric` → `load_schedule` → `score_and_export` → `save_snapshot`) instead of relying on an LLM to guess tool order.
* **Human-in-the-Loop Safety:** Never touches external Turn-In buttons, never scrapes credentials, and never stores portal passwords.

---

## Project Structure

```text
campusdesk-mcp/
├── pyproject.toml                  # Project metadata & pytest configuration
├── requirements.txt                # Python dependencies
├── README.md                       # You are here
├── ROLES.md                        # Team ownership, contracts & build phases
├── config/
│   └── claude_desktop_config.json  # Ready-to-copy Claude Desktop MCP config
├── data/
│   ├── campusdesk.db               # Local SQLite database (auto-created, gitignored)
│   ├── exports/                    # Generated .ics & Markdown/CSV summaries
│   └── fixtures/                   # Deterministic sample data for offline demos
├── src/
│   └── campusdesk/
│       ├── graph/                  # Phase 1: LangGraph StateGraph & Triage
│       ├── tools/                  # Phase 2: Rubric guard, clash engine & exporters
│       ├── db/                     # Phase 3: SQLite schema & repository
│       ├── frontend/               # Read-only badge & Markdown output formatters
│       └── server.py               # Phase 4: FastMCP stdio entrypoint
└── tests/
    └── test_graph_flow.py          # Pytest verification suite
```

---

## Quick Start

### 1. Prerequisites
* Python `3.10+`
* `git`

### 2. Clone & Install
```bash
git clone <your-repo-url>
cd campusdesk-mcp
python -m venv .venv
# Windows (PowerShell):
.venv\Scripts\Activate.ps1
# macOS / Linux:
source .venv/bin/activate

pip install -r requirements.txt
```

### 3. Run Tests
`pyproject.toml` is pre-configured with `pythonpath = ["src"]`, so simply run:
```bash
pytest
```

---

## Development Roadmap

| Phase | Module | Focus |
| :--- | :--- | :--- |
| **Phase 1** | `src/campusdesk/graph/` | LangGraph `StateGraph`, triage routing, and deterministic stub pipeline |
| **Phase 2** | `src/campusdesk/tools/` | Rubric/filename validator, clash scoring engine, and `.ics`/summary exporters |
| **Phase 3** | `src/campusdesk/db/` | SQLite schema, automatic fixture seeding, and snapshot persistence |
| **Phase 4** | `src/campusdesk/server.py` | FastMCP `stdio` gateway & Claude Desktop integration |

See **`ROLES.md`** for exact interface contracts and handoff guidelines.

---

## Contributing & Rules
* **No `print()` statements** anywhere inside `src/campusdesk/`. `stdout` is strictly reserved for MCP protocol frames; route all logs to `sys.stderr` via Python's `logging` module.
* Work on a dedicated feature branch per phase and open a Pull Request to `main` after `pytest` passes.

---

## Team
* **Abiram Krishna Nair** (`24CSB1A02`)
* **Aditya Madhu** (`24CSB1A03`)
* **Aditya Shrivastava** (`24CSB1A04`)
* **Balla Sandeep Sankar** (`24CSB1A05`)