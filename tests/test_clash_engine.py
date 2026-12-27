from datetime import datetime

from campusdesk.tools.clash_engine import score_clashes

NOW = datetime(2026, 12, 27, 12, 0)


def item(title, due_at, effort=6.0, category="lab", buffer=30):
    return {"title": title, "due_at": due_at, "effort_hours": effort,
            "category": category, "buffer_mins": buffer}


def test_overlap_returns_contract_keys():
    clashes = score_clashes(
        [item("Quiz", "2026-12-29T10:00:00", 3, "exam", 45),
         item("Lab", "2026-12-28T23:59:00")], now=NOW)
    assert len(clashes) == 1
    assert set(clashes[0]) == {"title", "score", "overlap_with", "reason"}
    assert (clashes[0]["title"], clashes[0]["overlap_with"]) == ("Lab", "Quiz")


def test_far_apart_and_single_items_do_not_clash():
    assert score_clashes([item("A", "2026-12-28T12:00:00"),
                          item("B", "2027-01-10T12:00:00")], now=NOW) == []
    assert score_clashes([item("A", "2026-12-28T12:00:00")], now=NOW) == []
    assert score_clashes([], now=NOW) == []


def test_travel_buffer_can_create_a_clash():
    first = item("A", "2026-12-29T10:00:00", 1, buffer=0)
    # B's 4h window starts at 11:00, one hour after A is due.
    second = item("B", "2026-12-29T15:00:00", 1, buffer=0)
    assert score_clashes([first, second], now=NOW) == []
    second["buffer_mins"] = 90
    assert len(score_clashes([first, second], now=NOW)) == 1


def test_ranking_uses_category_weight_and_proximity():
    clashes = score_clashes([
        item("Lab A", "2026-12-28T12:00:00"), item("Lab B", "2026-12-28T18:00:00"),
        item("Exam A", "2026-12-31T12:00:00", category="exam"),
        item("Exam B", "2026-12-31T18:00:00", category="exam"),
        item("Late A", "2027-01-20T12:00:00"), item("Late B", "2027-01-20T18:00:00"),
    ], now=NOW)
    assert [c["title"] for c in clashes] == ["Exam A", "Lab A", "Late A"]
    scores = [c["score"] for c in clashes]
    assert scores == sorted(scores, reverse=True)


def test_bad_rows_are_skipped_and_formats_accepted():
    clashes = score_clashes([
        {"title": "No date"}, item("Junk", "next Friday"),
        item("Date only", "2026-12-29"), item("Zulu", "2026-12-29T18:00:00Z", effort="x"),
        item("Other", "2026-12-29T20:00:00+05:30"),
    ], now=NOW)
    titles = {c["title"] for c in clashes} | {c["overlap_with"] for c in clashes}
    assert titles and titles <= {"Date only", "Zulu", "Other"}
