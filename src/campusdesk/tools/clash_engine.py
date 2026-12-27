"""Effort-weighted clash scoring between upcoming deadlines.

Each item gets a preparation window that ends at its deadline. The window is the
calendar time needed to fit `effort_hours` at FOCUS_HOURS_PER_DAY, plus the travel
buffer. Two items clash when their windows overlap.

    score = weighted_effort * (0.5 + 0.5 * overlap_ratio) * urgency

    weighted_effort  sum of effort_hours * category weight
    overlap_ratio    overlap / shorter window (0 to 1)
    urgency          1 + 1 / (1 + days until the earlier deadline), so 1 to 2
"""
import logging
import math
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any

logger = logging.getLogger("campusdesk.tools.clash_engine")

FOCUS_HOURS_PER_DAY = 6.0
DEFAULT_EFFORT_HOURS = 1.0
CATEGORY_WEIGHTS = {"exam": 1.5, "internship": 1.3, "lab": 1.0}


@dataclass(frozen=True)
class Deadline:
    id: str
    title: str
    category: str
    due: datetime
    effort_hours: float
    buffer_mins: float

    @property
    def start(self) -> datetime:
        calendar_hours = self.effort_hours * 24.0 / FOCUS_HOURS_PER_DAY
        return self.due - timedelta(hours=calendar_hours, minutes=self.buffer_mins)


def _parse_due(value: Any) -> datetime:
    """Return a naive local datetime. A date without a time means end of that day."""
    if isinstance(value, datetime):
        due = value
    else:
        text = str(value).strip()
        if len(text) == 10:
            text += "T23:59:00"
        if text.endswith(("Z", "z")):
            text = text[:-1] + "+00:00"
        due = datetime.fromisoformat(text)
    if due.tzinfo is not None:
        due = due.astimezone().replace(tzinfo=None)
    return due


def _number(value: Any, default: float) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return default
    return number if math.isfinite(number) and number >= 0 else default


def parse_deadlines(rows: list[dict[str, Any]]) -> tuple[list[Deadline], list[str]]:
    """Normalise rows. Returns (deadlines sorted by due date, titles that were unusable)."""
    deadlines: list[Deadline] = []
    skipped: list[str] = []
    for row in rows:
        title = str(row.get("title") or "Untitled deadline")
        try:
            due = _parse_due(row["due_at"])
            deadline = Deadline(
                id=str(row.get("id") or ""),
                title=title,
                category=str(row.get("category") or "other").strip().lower(),
                due=due,
                effort_hours=_number(row.get("effort_hours"), DEFAULT_EFFORT_HOURS),
                buffer_mins=_number(row.get("buffer_mins"), 0.0),
            )
            deadline.start  # raises OverflowError for absurd values
        except (KeyError, ValueError, TypeError, OverflowError):
            logger.warning("Skipping '%s': missing or invalid due date/effort", title)
            skipped.append(title)
            continue
        deadlines.append(deadline)
    deadlines.sort(key=lambda d: (d.due, d.title))
    return deadlines, skipped


def score_clashes(
    schedule_rows: list[dict[str, Any]], *, now: datetime | None = None
) -> list[dict[str, Any]]:
    """Rank every pair of overlapping preparation windows, highest score first.

    `now` exists for deterministic tests; it only affects the urgency factor.
    """
    now = _parse_due(now) if now else datetime.now()
    deadlines, _ = parse_deadlines(schedule_rows)
    clashes = []

    for index, first in enumerate(deadlines):
        for second in deadlines[index + 1:]:
            shorter = min(first.due - first.start, second.due - second.start)
            overlap = min(first.due, second.due) - max(first.start, second.start)
            if shorter <= timedelta(0) or overlap <= timedelta(0):
                continue

            days_left = (first.due - now).total_seconds() / 86400.0
            urgency = 1.0 + 1.0 / (1.0 + max(days_left, 0.0))
            weighted = sum(
                d.effort_hours * CATEGORY_WEIGHTS.get(d.category, 1.0) for d in (first, second)
            )
            ratio = min(overlap / shorter, 1.0)
            score = round(weighted * (0.5 + 0.5 * ratio) * urgency, 2)

            gap_hours = (second.due - first.due).total_seconds() / 3600.0
            timing = "already past due" if days_left < 0 else f"due in {days_left:.1f} days"
            reason = (
                f"Preparation windows overlap by {overlap.total_seconds() / 3600.0:.1f}h; "
                f"{first.effort_hours + second.effort_hours:.1f}h combined effort; "
                f"deadlines {gap_hours:.1f}h apart; '{first.title}' is {timing}."
            )
            clashes.append({
                "title": first.title,
                "score": score,
                "overlap_with": second.title,
                "reason": reason,
            })

    clashes.sort(key=lambda c: (-c["score"], c["title"], c["overlap_with"]))
    return clashes
