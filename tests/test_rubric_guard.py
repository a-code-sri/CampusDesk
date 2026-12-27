import zipfile

import pytest

from campusdesk.tools.rubric_guard import check_rubric_and_filename

RUBRIC = {
    "id": "CS301_LAB4",
    "filename_regex": r"^[0-9A-Za-z]+_Lab[0-9]+\.pdf$",
    "required_sections": ["Abstract", "Methodology", "Results", "References"],
}
ALL_SECTIONS = [f"Missing section: {s}" for s in RUBRIC["required_sections"]]
TEXT_RUBRIC = {"required_sections": ["Abstract", "Results", "References"]}


def test_pass(good_draft):
    result = check_rubric_and_filename(good_draft, RUBRIC)
    assert result["status"] == "pass"
    assert result["missing_items"] == []
    assert result["fix_instructions"] == []


def test_bad_filename_and_missing_section(make_pdf):
    path = make_pdf("final_v2.pdf", ["Abstract", "Methodology", "Results"])
    result = check_rubric_and_filename(path, RUBRIC)
    assert result["status"] == "fail"
    assert result["missing_items"] == [
        "Filename does not match required pattern", "Missing section: References"]
    assert len(result["fix_instructions"]) == 2


@pytest.mark.parametrize("content", [None, b"", b"this is not a pdf"])
def test_missing_empty_or_damaged_file(tmp_path, content):
    path = tmp_path / "24CSB1A05_Lab4.pdf"
    if content is not None:
        path.write_bytes(content)
    result = check_rubric_and_filename(str(path), RUBRIC)
    assert result["status"] == "fail"
    assert result["missing_items"] == ["Draft file could not be verified", *ALL_SECTIONS]


def test_pdf_without_text(make_pdf):
    result = check_rubric_and_filename(make_pdf("A_Lab1.pdf", []), RUBRIC)
    assert "Draft file could not be verified" in result["missing_items"]


def test_empty_path_and_directory(tmp_path):
    for path in ("", str(tmp_path)):
        assert check_rubric_and_filename(path, RUBRIC)["status"] == "fail"


def test_mentions_and_contents_lines_are_not_headings(tmp_path):
    path = tmp_path / "draft.md"
    path.write_text(
        "See the abstract for details.\n"
        "Results ........ 4\n"
        "as listed in the\nreferences\n"
        "References are given in the appendix.\n"
    )
    result = check_rubric_and_filename(str(path), TEXT_RUBRIC)
    assert result["missing_items"] == [
        "Missing section: Abstract", "Missing section: Results", "Missing section: References"]


def test_common_heading_styles(tmp_path):
    path = tmp_path / "draft.md"
    path.write_text(
        "**Abstract**\u2014We study things.\n"
        "## IV. RESULTS AND DISCUSSION\n"
        "5) References:\n",
        encoding="utf-8",
    )
    assert check_rubric_and_filename(str(path), TEXT_RUBRIC)["status"] == "pass"


def test_docx(tmp_path):
    ns = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
    body = "".join(f"<w:p><w:r><w:t>{h}</w:t></w:r></w:p>"
                   for h in TEXT_RUBRIC["required_sections"])
    path = tmp_path / "draft.docx"
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("word/document.xml",
                         f'<w:document xmlns:w="{ns}"><w:body>{body}</w:body></w:document>')
    assert check_rubric_and_filename(str(path), TEXT_RUBRIC)["status"] == "pass"


def test_unsupported_type_is_not_read(tmp_path):
    path = tmp_path / ".env"
    path.write_text("Abstract\nResults\nReferences\n")
    result = check_rubric_and_filename(str(path), TEXT_RUBRIC)
    assert result["status"] == "fail"


def test_invalid_rubric_regex_does_not_crash(good_draft):
    result = check_rubric_and_filename(good_draft, {"filename_regex": "("})
    assert result["missing_items"] == ["Rubric filename rule is invalid"]
