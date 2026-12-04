import pytest

from ai_engine import ResumeParseError, parse_resume


def test_pdf_extraction_and_sections(files):
    p = parse_resume(files["backend_pdf"])
    assert p.source_type == "pdf" and p.page_count == 1
    assert {"experience", "education", "skills", "projects"} <= set(p.sections)
    assert "FastAPI" in p.text


def test_docx_extraction_matches_pdf(files):
    a, b = parse_resume(files["backend_pdf"]), parse_resume(files["backend_docx"])
    assert set(a.skill_names) == set(b.skill_names)
    assert b.source_type == "docx"


def test_education_experience_projects(files):
    p = parse_resume(files["backend_docx"])
    assert p.education[0]["degree"] == "B.Tech" and p.education[0]["year"] == 2020
    assert "computer science" in p.education[0]["fields"]
    assert 38 <= p.experience_months <= 42          # Jan 2021-Dec 2023 (36) + Jun-Aug 2020 (3)
    assert p.projects == ["Inventory API", "Log Analyzer"]
    assert any("AWS" in c for c in p.certifications)


def test_contact_block_not_treated_as_skills(files):
    p = parse_resume(files["backend_pdf"])
    assert "contact" in p.sections and "aarav" in p.sections["contact"].lower()


def test_missing_info_is_null_not_invented(files):
    p = parse_resume(files["fresher_docx"])
    assert p.experience_months is None            # no dated work experience
    assert len(p.projects) == 2


def test_corrupted_and_empty_files(tmp_path):
    bad_pdf = tmp_path / "x.pdf"; bad_pdf.write_bytes(b"not a pdf at all")
    with pytest.raises(ResumeParseError):
        parse_resume(bad_pdf)
    bad_docx = tmp_path / "x.docx"; bad_docx.write_bytes(b"PK garbage")
    with pytest.raises(ResumeParseError):
        parse_resume(bad_docx)
    empty = tmp_path / "e.docx"
    import docx; docx.Document().save(str(empty))
    with pytest.raises(ResumeParseError):
        parse_resume(empty)
    with pytest.raises(ResumeParseError):
        parse_resume(tmp_path / "missing.pdf")
    txt = tmp_path / "a.txt"; txt.write_text("hello world " * 20)
    with pytest.raises(ResumeParseError):
        parse_resume(txt)


def test_blank_scanned_pdf_reports_no_text(tmp_path):
    from reportlab.pdfgen import canvas
    f = tmp_path / "blank.pdf"; c = canvas.Canvas(str(f)); c.showPage(); c.save()
    with pytest.raises(ResumeParseError, match="(?i)text"):
        parse_resume(f)
