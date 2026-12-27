import csv
from pathlib import Path

import pytest
from icalendar import Calendar

from campusdesk.tools.exporters import export_ics_and_summary

REPORT = {
    "schedule_rows": [
        {"id": "dl-1", "title": "=OS | Lab", "category": "lab",
         "due_at": "2026-12-28T23:59:00", "effort_hours": 6, "buffer_mins": 30},
        {"id": "dl-2", "title": "Broken", "due_at": "soon"},
    ],
    "rubric_result": None,
    "ranked_clashes": [],
}


def test_ics_is_valid_and_markdown_escapes(exports_dir):
    paths = export_ics_and_summary(REPORT)
    assert Path(paths["ics_path"]).parent == exports_dir.resolve()
    events = Calendar.from_ical(Path(paths["ics_path"]).read_bytes()).walk("VEVENT")
    assert len(events) == 1
    assert events[0].decoded("dtend").hour == 23
    text = Path(paths["summary_path"]).read_text(encoding="utf-8")
    assert "[Read-Only / Manual Turn-In]" in text
    assert "=OS \\| Lab" in text
    assert "Broken" in text


def test_csv_blocks_formulas():
    paths = export_ics_and_summary(REPORT, fmt="csv")
    with open(paths["summary_path"], newline="", encoding="utf-8-sig") as handle:
        rows = list(csv.reader(handle))
    assert ["deadline", "'=OS | Lab"] == next(r for r in rows if r[0] == "deadline")[:2]


def test_unknown_format_is_rejected():
    with pytest.raises(ValueError):
        export_ics_and_summary(REPORT, fmt="pdf")
