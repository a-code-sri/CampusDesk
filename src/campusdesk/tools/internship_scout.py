"""Read-only internship matcher: ranks public/fixture listings against a student profile.

Strictly local-first & read-only: never scrapes gated portals, stores credentials,
or submits applications.
"""
import json
import logging
from pathlib import Path
from typing import Any

logger = logging.getLogger("campusdesk.tools.internship_scout")

DEFAULT_FIXTURES_PATH = Path(__file__).resolve().parents[3] / "data" / "fixtures" / "sample_internships.json"


def _normalize_skills(raw: Any) -> set[str]:
    if not raw:
        return set()
    return {str(s).strip().casefold() for s in raw if str(s).strip()}


def _load_fixture_listings(path: Path = DEFAULT_FIXTURES_PATH) -> list[dict[str, Any]]:
    if not path.is_file():
        logger.warning("No internship fixture found at %s; returning empty list.", path)
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, list) else []
    except (OSError, json.JSONDecodeError) as exc:
        logger.warning("Could not load internship fixture %s: %s", path, exc)
        return []


def find_matching_internships(
    profile: dict[str, Any],
    listings: list[dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    """Rank internship opportunities against `profile['skills']` and optional filters.

    Returns a sorted list of dicts:
        {
            "title": str,
            "company": str,
            "location": str,
            "url": str,
            "score": float,          # 0.0 to 100.0
            "matched_skills": list[str],
            "missing_skills": list[str],
        }
    """
    user_skills = _normalize_skills(profile.get("skills"))
    role_filter = str(profile.get("role") or "").strip().casefold()
    location_filter = str(profile.get("location") or "").strip().casefold()

    source = listings if listings is not None else _load_fixture_listings()
    results: list[dict[str, Any]] = []

    for item in source:
        if not isinstance(item, dict):
            continue
        title = str(item.get("title") or "Untitled Internship").strip()
        company = str(item.get("company") or "Unknown").strip()
        location = str(item.get("location") or "Unspecified").strip()
        url = str(item.get("url") or "").strip()

        if role_filter and role_filter not in title.casefold():
            continue
        if location_filter and location_filter not in location.casefold():
            continue

        req_skills_raw = item.get("required_skills") or []
        req_map = {str(s).strip().casefold(): str(s).strip() for s in req_skills_raw if str(s).strip()}
        if not req_map:
            matched, missing, score = [], [], 0.0
        else:
            matched = sorted(label for key, label in req_map.items() if key in user_skills)
            missing = sorted(label for key, label in req_map.items() if key not in user_skills)
            score = round((len(matched) / len(req_map)) * 100.0, 1)

        results.append(
            {
                "title": title,
                "company": company,
                "location": location,
                "url": url,
                "score": score,
                "matched_skills": matched,
                "missing_skills": missing,
            }
        )

    results.sort(key=lambda r: (-r["score"], r["company"], r["title"]))
    return results