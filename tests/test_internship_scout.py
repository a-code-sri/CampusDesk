from campusdesk.tools.internship_scout import find_matching_internships

LISTINGS = [
    {
        "title": "Backend Intern",
        "company": "Acme",
        "location": "Remote",
        "url": "https://example.com/1",
        "required_skills": ["Python", "SQL", "Docker"],
    },
    {
        "title": "Data Intern",
        "company": "Beta",
        "location": "Hyderabad",
        "url": "https://example.com/2",
        "required_skills": ["Python", "Pandas", "SQL", "Spark"],
    },
]


def test_ranks_by_skill_match_and_reports_gaps():
    profile = {"skills": ["python", "sql", "Docker"]}
    results = find_matching_internships(profile, listings=LISTINGS)
    assert len(results) == 2
    assert results[0]["company"] == "Acme"
    assert results[0]["score"] == 100.0
    assert results[0]["missing_skills"] == []
    assert results[1]["company"] == "Beta"
    assert results[1]["score"] == 50.0
    assert results[1]["missing_skills"] == ["Pandas", "Spark"]


def test_filters_by_role_and_location():
    profile = {"skills": ["Python"], "role": "data", "location": "hyderabad"}
    results = find_matching_internships(profile, listings=LISTINGS)
    assert [r["company"] for r in results] == ["Beta"]


def test_handles_empty_and_malformed_listings():
    assert find_matching_internships({"skills": ["Python"]}, listings=[]) == []
    results = find_matching_internships(
        {"skills": ["Python"]},
        listings=["not-a-dict", {"title": "No Skills Listed"}],
    )
    assert len(results) == 1
    assert results[0]["score"] == 0.0