"""Public entry point: parse a PDF / DOCX resume into a `ParsedResume`."""
from __future__ import annotations

from pathlib import Path

from ..models.schemas import ParsedResume
from ..preprocessing.text_cleaner import normalize_text
from ..skill_extraction.skill_extractor import SkillExtractor, default_extractor
from .docx_parser import extract_docx_text
from .errors import ResumeParseError
from .pdf_parser import extract_pdf_text
from .section_extractor import (
    extract_certifications,
    extract_education,
    extract_experience_months,
    extract_projects,
    split_sections,
    stated_years,
)

SUPPORTED_EXTENSIONS = {".pdf", ".docx"}


def parse_text(text: str, extractor: SkillExtractor | None = None, source_type: str | None = None) -> ParsedResume:
    """Parse already-extracted resume text (also used for candidate profiles)."""
    extractor = extractor or default_extractor()
    text = normalize_text(text)
    parsed = ParsedResume(text=text, source_type=source_type)
    parsed.sections = split_sections(text)
    sections = parsed.sections

    if len(sections) <= 1:
        parsed.warnings.append("No section headings (Education, Skills, Experience…) were recognised; section-level analysis is limited.")
    parsed.skills = extractor.extract(sections or {"text": text})
    if not parsed.skills:
        parsed.warnings.append("No known skills were detected in the resume text.")

    # education
    if "education" in sections:
        parsed.education = extract_education(sections["education"])
    if not parsed.education:
        parsed.education = extract_education(text) if "education" not in sections else []
        if not parsed.education:
            parsed.warnings.append("Education details could not be reliably extracted.")

    # experience
    exp_text = sections.get("experience", "")
    if exp_text:
        months, n = extract_experience_months(exp_text)
        parsed.experience_months, parsed.experience_entries = months, n
        if months is None:
            years = stated_years(sections.get("summary", "") + "\n" + exp_text)
            if years is not None:
                parsed.experience_months = int(years * 12)
                parsed.warnings.append("Experience duration was taken from a stated figure, not from dated entries.")
            else:
                parsed.warnings.append("A work-experience section exists but no dated entries could be read.")
    else:
        years = stated_years(sections.get("summary", ""))
        if years is not None:
            parsed.experience_months = int(years * 12)
            parsed.warnings.append("Experience duration was taken from a stated figure, not from dated entries.")
        elif "projects" not in sections:
            parsed.warnings.append("No work-experience or project section was found.")

    parsed.projects = extract_projects(sections.get("projects", ""))
    parsed.certifications = extract_certifications(sections.get("certifications", ""))
    return parsed


def parse_resume(path: str | Path, extractor: SkillExtractor | None = None) -> ParsedResume:
    """Extract text from a PDF/DOCX file and parse it. Raises ResumeParseError for unreadable files."""
    path = Path(path)
    if not path.is_file():
        raise ResumeParseError(f"Resume file not found: {path.name}")
    ext = path.suffix.lower()
    if ext == ".pdf":
        text, pages, warnings = extract_pdf_text(path)
        stype, page_count = "pdf", pages
    elif ext == ".docx":
        text, warnings = extract_docx_text(path)
        stype, page_count = "docx", None
    else:
        raise ResumeParseError(f"Unsupported resume type '{ext}'. Use PDF or DOCX.")
    if len(text) < 30:
        raise ResumeParseError(warnings[0] if warnings else "Resume contains no readable text")
    parsed = parse_text(text, extractor, source_type=stype)
    parsed.page_count = page_count
    parsed.warnings = [*warnings, *parsed.warnings]
    return parsed
