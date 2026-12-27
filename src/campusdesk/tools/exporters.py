"""Write the .ics calendar and Markdown/CSV readiness summary to disk (local only)."""
import csv
import hashlib
import io
import logging
import os
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from icalendar import Calendar, Event

from .clash_engine import Deadline, parse_deadlines

logger = logging.getLogger("campusdesk.tools.exporters")

# Anchored to the project root: Claude Desktop starts servers from an arbitrary directory.
DEFAULT_EXPORTS_DIR = Path(__file__).resolve().parents[3] / "data" / "exports"
READ_ONLY_BADGE = "[Read-Only / Manual Turn-In]"


def _exports_dir() -> Path:
    directory = Path(os.environ.get("CAMPUSDESK_EXPORTS_DIR") or DEFAULT_EXPORTS_DIR)
    directory.mkdir(parents=True, exist_ok=True)
    return directory.resolve()


def _write_atomic(path: Path, data: bytes) -> None:
    """Replace `path` in one step so a failed run never leaves a half-written file."""
    handle, temp_name = tempfile.mkstemp(dir=path.parent, suffix=".tmp")
    try:
        with os.fdopen(handle, "wb") as temp:
            temp.write(data)
        os.replace(temp_name, path)
    finally:
        if os.path.exists(temp_name):
            os.unlink(temp_name)


def _build_ics(deadlines: list[Deadline]) -> bytes:
    calendar = Calendar()
    calendar.add("prodid", "-//CampusDesk//Deadlines//EN")
    calendar.add("version", "2.0")
    stamp = datetime.now(timezone.utc)
    for item in deadlines:
        uid = item.id or hashlib.sha256(
            f"{item.title}|{item.due.isoformat()}".encode()
        ).hexdigest()[:16]
        event = Event()
        event.add("uid", f"{uid}@campusdesk.local")
        event.add("dtstamp", stamp)
        # Naive times are "floating": calendar apps show them in the student's local time.
        event.add("dtstart", item.due - timedelta(minutes=item.buffer_mins or 30))
        event.add("dtend", item.due)
        event.add("summary", f"Due: {item.title}")
        event.add("description", f"Category: {item.category}. "
                                 f"Estimated effort: {item.effort_hours:g}h. {READ_ONLY_BADGE}")
        calendar.add_component(event)
    return calendar.to_ical()


def _cell(value: Any) -> str:
    """Make a value safe for one Markdown table cell or list line."""
    return " ".join(str(value).split()).replace("|", "\\|")


def _build_markdown(report: dict, deadlines: list[Deadline], skipped: list[str]) -> str:
    lines = [f"# {READ_ONLY_BADGE}", "", "## CampusDesk Readiness Summary", ""]

    result = report.get("rubric_result")
    if result:
        status = str(result.get("status", "unknown")).upper()
        lines += ["### Submission check", ""]
        if report.get("draft_path"):
            lines.append(f"- Draft: {_cell(Path(report['draft_path']).name)}")
        if report.get("rubric_id"):
            lines.append(f"- Rubric: {_cell(report['rubric_id'])}")
        lines += [f"- Status: **{status}**", ""]
        if result.get("missing_items"):
            lines += ["**To fix:**", ""]
            lines += [f"- [ ] {_cell(item)}" for item in result["missing_items"]]
            lines.append("")
        if result.get("notes"):
            lines += ["**Notes:**", ""]
            lines += [f"- {_cell(note)}" for note in result["notes"]]
            lines.append("")
        if report.get("resolved_items"):
            lines += ["**Resolved since last check:**", ""]
            lines += [f"- [x] {_cell(item)}" for item in report["resolved_items"]]
            lines.append("")

    lines += ["### Clash radar", ""]
    clashes = report.get("ranked_clashes") or []
    if clashes:
        lines += ["| Rank | Item | Overlaps with | Score | Why |", "|---|---|---|---|---|"]
        lines += [
            f"| {rank} | {_cell(c['title'])} | {_cell(c['overlap_with'])} "
            f"| {c['score']} | {_cell(c['reason'])} |"
            for rank, c in enumerate(clashes, start=1)
        ]
    else:
        lines.append("No overlapping preparation windows found.")
    lines += ["", "### Deadlines", ""]
    if deadlines:
        lines += [f"- {d.due:%a %d %b %Y, %H:%M}: {_cell(d.title)} ({_cell(d.category)}, "
                  f"{d.effort_hours:g}h)" for d in deadlines]
    else:
        lines.append("No deadlines loaded.")
    if skipped:
        lines += ["", "**Not included (invalid date or data), check these yourself:**", ""]
        lines += [f"- {_cell(title)}" for title in skipped]
    return "\n".join(lines) + "\n"


def _safe_csv(value: Any) -> Any:
    """Stop spreadsheet apps from running a text value as a formula."""
    if isinstance(value, str) and value.startswith(("=", "+", "-", "@", "\t", "\r")):
        return "'" + value
    return value


def _build_csv(report: dict, deadlines: list[Deadline], skipped: list[str]) -> str:
    buffer = io.StringIO()
    writer = csv.writer(buffer)

    def row(*values: Any) -> None:
        writer.writerow([_safe_csv(v) for v in values])

    row("record_type", "title", "overlap_with", "score", "due_at", "detail")
    row("notice", READ_ONLY_BADGE, "", "", "", "")
    result = report.get("rubric_result")
    if result:
        row("check", Path(report.get("draft_path") or "").name, "", "", "",
            result.get("status", "unknown"))
        for item in result.get("missing_items", []):
            row("missing", item, "", "", "", "")
        for note in result.get("notes", []):
            row("note", "", "", "", "", note)
        for item in report.get("resolved_items", []):
            row("resolved", item, "", "", "", "")
    for clash in report.get("ranked_clashes") or []:
        row("clash", clash["title"], clash["overlap_with"], clash["score"], "", clash["reason"])
    for item in deadlines:
        row("deadline", item.title, "", "", item.due.isoformat(),
            f"{item.category}, {item.effort_hours:g}h")
    for title in skipped:
        row("skipped", title, "", "", "", "invalid date or data")
    return buffer.getvalue()


def export_ics_and_summary(report: dict, fmt: str = "markdown") -> dict[str, str]:
    """Write both export files and return {"ics_path", "summary_path"} (absolute paths).

    Files have fixed names, so each run overwrites the previous export.
    """
    fmt = (fmt or "markdown").strip().lower()
    if fmt not in ("markdown", "md", "csv"):
        raise ValueError(f"Unsupported export format '{fmt}'. Use 'markdown' or 'csv'.")

    deadlines, skipped = parse_deadlines(report.get("schedule_rows") or [])
    directory = _exports_dir()

    ics_path = directory / "campusdesk_schedule.ics"
    _write_atomic(ics_path, _build_ics(deadlines))

    if fmt == "csv":
        summary_path = directory / "readiness_summary.csv"
        # BOM so Excel reads non-ASCII text correctly.
        data = _build_csv(report, deadlines, skipped).encode("utf-8-sig")
    else:
        summary_path = directory / "readiness_summary.md"
        data = _build_markdown(report, deadlines, skipped).encode("utf-8")
    _write_atomic(summary_path, data)

    logger.info("Exports written to %s", directory)
    return {"ics_path": str(ics_path), "summary_path": str(summary_path)}
