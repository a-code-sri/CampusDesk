"""Pre-submission checks: filename rule, file presence, and required sections.

Strictly read-only: the draft is opened for reading and nothing is uploaded.
File contents are only read for the document types in SUPPORTED_EXTENSIONS.
"""
import logging
import re
import zipfile
from pathlib import Path
from typing import Any
from xml.etree import ElementTree

logger = logging.getLogger("campusdesk.tools.rubric_guard")

SUPPORTED_EXTENSIONS = (".pdf", ".docx", ".txt", ".md")

# Keep these strings stable: Phase 1 compares them between runs to find resolved items.
FILENAME_ITEM = "Filename does not match required pattern"
FILE_ITEM = "Draft file could not be verified"
RULE_ITEM = "Rubric filename rule is invalid"
SECTION_ITEM = "Missing section: {}"

_WORD_NS = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
# "1.", "2.3", "1 ", "IV.", "A)" in front of a heading
_NUMBERING = re.compile(r"^(?:\d+(?:\.\d+)*[.)]?\s+|(?:[IVXL]+|[A-Z])[.)]\s+)")


class _UnreadableDraft(Exception):
    """The draft exists but its text cannot be extracted."""


def _read_pdf(path: Path) -> str:
    from pypdf import PdfReader

    reader = PdfReader(path)
    if reader.is_encrypted and not reader.decrypt(""):
        raise _UnreadableDraft("The PDF is password-protected. Export an unprotected copy.")
    return "\n".join(page.extract_text() or "" for page in reader.pages)


def _read_docx(path: Path) -> str:
    with zipfile.ZipFile(path) as archive:
        root = ElementTree.fromstring(archive.read("word/document.xml"))
    lines = []
    for paragraph in root.iter(f"{_WORD_NS}p"):
        parts = []
        for node in paragraph.iter():
            if node.tag == f"{_WORD_NS}t":
                parts.append(node.text or "")
            elif node.tag == f"{_WORD_NS}tab":
                parts.append(" ")
            elif node.tag == f"{_WORD_NS}br":
                parts.append("\n")
        lines.append("".join(parts))
    return "\n".join(lines)


def _extract_text(path: Path) -> str:
    suffix = path.suffix.lower()
    if suffix not in SUPPORTED_EXTENSIONS:
        raise _UnreadableDraft(
            f"Sections can only be checked in {', '.join(SUPPORTED_EXTENSIONS)} files."
        )
    try:
        if suffix == ".pdf":
            text = _read_pdf(path)
        elif suffix == ".docx":
            text = _read_docx(path)
        else:
            text = path.read_text(encoding="utf-8-sig", errors="replace")
    except (_UnreadableDraft, ImportError):
        raise
    except Exception as exc:  # parsers raise many types on damaged files
        logger.warning("Could not parse %s: %s", path.name, exc)
        raise _UnreadableDraft("The file appears damaged or is not a real "
                               f"{suffix} document. Export it again.") from exc
    if not text.strip():
        raise _UnreadableDraft(
            "No selectable text was found (a scanned or image-only file?). "
            "Export the document as a text-based file."
        )
    return text


def _has_heading(lines: list[str], section: str) -> bool:
    """True if a line is a heading for `section`; a mention inside a sentence is not."""
    wanted = " ".join(section.split()).casefold()
    escaped = re.escape(wanted)
    for raw in lines:
        line = " ".join(raw.replace("**", "").replace("__", "").split()).strip("#*_ ")
        line = _NUMBERING.sub("", line).strip("*_ ")
        if not line:
            continue
        folded = line.casefold()
        if folded.rstrip(":").rstrip() == wanted:
            # A lone lowercase word is usually wrapped body text, not a heading.
            if not line[0].islower():
                return True
            continue
        if line[0].islower():
            continue
        # Inline heading: "Abstract: ..." or "Abstract—..."
        if re.match(rf"{escaped}\s*(?::|—|–|\s-\s)", folded):
            return True
        # Combined heading: "Results and Discussion"
        if (re.match(rf"{escaped}\s*(?:and\b|&)", folded)
                and len(folded.split()) <= len(wanted.split()) + 3
                and not folded.endswith(".")):
            return True
    return False


def check_rubric_and_filename(draft_path: str, rubric: dict) -> dict[str, Any]:
    """Validate a draft against a rubric.

    Returns {"status", "missing_items", "notes", "fix_instructions"}.
    """
    missing: list[str] = []
    fixes: list[str] = []
    info: list[str] = []

    path = Path(draft_path).expanduser() if draft_path else None
    name = path.name if path else ""

    pattern = rubric.get("filename_regex")
    if pattern:
        try:
            if not re.fullmatch(pattern, name):
                missing.append(FILENAME_ITEM)
                fixes.append(f"Rename '{name or '(no file)'}' to match the pattern: {pattern}")
        except re.error as exc:
            missing.append(RULE_ITEM)
            fixes.append(f"Correct the rubric's filename_regex ({exc}).")

    sections = [s.strip() for s in rubric.get("required_sections") or [] if s and s.strip()]
    text = ""
    problem = ""
    try:
        if path is None:
            problem = "No draft file was given. Provide the path to your draft."
        elif not path.is_file():
            problem = f"No file found at '{draft_path}'. Check the path and try again."
        elif path.stat().st_size == 0:
            problem = f"'{name}' is empty (0 bytes). Save or export it again."
        elif sections:
            text = _extract_text(path)
    except _UnreadableDraft as exc:
        problem = str(exc)
    except OSError as exc:
        problem = f"The file could not be opened ({exc.strerror or exc})."

    if problem:
        missing.append(FILE_ITEM)
        fixes.append(problem)
        # Unverified sections stay listed so they are never reported as "resolved".
        missing.extend(SECTION_ITEM.format(s) for s in sections)
        if sections:
            info.append("Sections are listed as missing because the content could not be checked.")
    else:
        lines = text.splitlines()
        for section in sections:
            if not _has_heading(lines, section):
                missing.append(SECTION_ITEM.format(section))
                fixes.append(f"Add a '{section}' heading on its own line, with its content.")

    status = "fail" if missing else "pass"
    if status == "pass":
        info.append("Filename, file and required section headings passed. "
                    "Content quality is not assessed; submit manually.")

    return {
        "status": status,
        "missing_items": missing,
        "notes": fixes + info,
        "fix_instructions": fixes,
    }
