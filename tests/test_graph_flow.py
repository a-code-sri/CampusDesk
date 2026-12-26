from campusdesk.graph.builder import get_graph_mermaid, run_triage

def test_audit_pass_flow():
    result = run_triage(
        {
            "mode": "audit",
            "draft_path": "24CSB1A05_Lab4.pdf",
            "rubric_id": "CS301_LAB4",
            "days_ahead": 14,
            "export_format": "markdown",
        }
    )
    assert result["read_only_badge"] == "[Read-Only / Manual Turn-In]"
    assert result["rubric_result"]["status"] == "pass"
    assert result["needs_fix"] is False
    assert len(result["ranked_clashes"]) >= 1
    assert "ics_path" in result["export_paths"]
    assert result["snapshot_id"] == 1


def test_audit_fix_needed_flow():
    result = run_triage(
        {
            "mode": "audit",
            "draft_path": "final_v2_fixed.pdf",
            "rubric_id": "CS301_LAB4",
        }
    )
    assert result["rubric_result"]["status"] == "fail"
    assert result["needs_fix"] is True
    assert len(result["rubric_result"]["missing_items"]) > 0
    assert result["snapshot_id"] == 1


def test_clash_only_flow():
    result = run_triage({"mode": "clash_only", "days_ahead": 7, "export_format": "csv"})
    assert "rubric_result" not in result
    assert len(result["schedule_rows"]) >= 1
    assert result["export_paths"]["summary_path"].endswith(".csv")


def test_optional_cgpa_and_skill_flows():
    cgpa_res = run_triage({"mode": "cgpa", "cgpa_input": {"target": 8.5}})
    assert cgpa_res["optional_result"]["flow"] == "cgpa"

    skill_res = run_triage({"mode": "skill_match", "role_input": {"role": "Backend Intern"}})
    assert skill_res["optional_result"]["flow"] == "skill_match"

def test_resolved_items_diff_and_trace():
    result = run_triage(
        {
            "mode": "audit",
            "draft_path": "24CSB1A05_Lab4.pdf",
            "rubric_id": "CS301_LAB4",
            "previous_snapshot": {
                "missing_items": ["Missing section: References", "Filename does not match required pattern"]
            },
        }
    )
    assert set(result["resolved_items"]) == {
        "Missing section: References",
        "Filename does not match required pattern",
    }
    assert len(result["execution_trace"]) == 4
    assert result["duration_ms"] >= 0


def test_graph_mermaid_export():
    diagram = get_graph_mermaid()
    assert "check_rubric" in diagram
    assert "save_snapshot" in diagram