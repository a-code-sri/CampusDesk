import pytest


@pytest.fixture(autouse=True)
def exports_dir(tmp_path, monkeypatch):
    """Keep test exports out of the real data/exports folder."""
    directory = tmp_path / "exports"
    monkeypatch.setenv("CAMPUSDESK_EXPORTS_DIR", str(directory))
    return directory


def _pdf_bytes(lines: list[str]) -> bytes:
    """Build a tiny one-page PDF with one text line per entry (ASCII only)."""
    text = b"".join(
        b"(" + line.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)").encode()
        + b") Tj T* "
        for line in lines
    )
    stream = b"BT /F1 12 Tf 14 TL 72 720 Td " + text + b"ET"
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R "
        b"/Resources << /Font << /F1 5 0 R >> >> >>",
        b"<< /Length %d >>\nstream\n%s\nendstream" % (len(stream), stream),
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    out = bytearray(b"%PDF-1.4\n")
    offsets = []
    for number, body in enumerate(objects, start=1):
        offsets.append(len(out))
        out += b"%d 0 obj\n%s\nendobj\n" % (number, body)
    xref = len(out)
    out += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objects) + 1)
    out += b"".join(b"%010d 00000 n \n" % offset for offset in offsets)
    out += b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (
        len(objects) + 1, xref)
    return bytes(out)


@pytest.fixture
def make_pdf(tmp_path):
    def build(name: str, lines: list[str]) -> str:
        path = tmp_path / name
        path.write_bytes(_pdf_bytes(lines))
        return str(path)
    return build


@pytest.fixture
def good_draft(make_pdf):
    return make_pdf("24CSB1A05_Lab4.pdf", [
        "1. Abstract", "Summary of the lab.",
        "2. Methodology", "What we did.",
        "3. Results", "What we saw.",
        "References", "[1] A book.",
    ])
