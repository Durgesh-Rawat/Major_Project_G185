"""Heading-based section splitting plus light-weight extraction of education / experience / projects."""
from __future__ import annotations

import re
from datetime import date

SECTION_ALIASES: dict[str, list[str]] = {
    "summary": ["summary", "professional summary", "career summary", "profile", "about me", "about", "objective", "career objective", "professional profile"],
    "education": ["education", "academic background", "academics", "educational qualification", "educational qualifications", "academic qualifications", "qualifications", "education and training"],
    "skills": ["skills", "technical skills", "key skills", "core competencies", "skills and tools", "skills & tools", "technologies", "tech stack", "technical proficiency", "areas of expertise", "tools and technologies", "skills summary"],
    "experience": ["experience", "work experience", "professional experience", "employment history", "work history", "internship", "internships", "internship experience", "industrial experience", "relevant experience", "career history"],
    "projects": ["projects", "academic projects", "personal projects", "key projects", "project experience", "selected projects", "technical projects", "major projects"],
    "certifications": ["certifications", "certificates", "licenses and certifications", "licenses & certifications", "courses", "courses and certifications", "training and certifications", "certification"],
    "other": ["achievements", "awards", "honors", "awards and achievements", "publications", "languages", "interests", "hobbies", "extracurricular activities", "extracurriculars", "positions of responsibility", "references", "declaration", "volunteering", "activities"],
}
_HEADING_LOOKUP = {alias: sec for sec, aliases in SECTION_ALIASES.items() for alias in aliases}
_CONTEXT_SECTIONS = {"summary", "experience", "projects", "certifications"}


def _heading_key(line: str) -> str | None:
    s = line.strip().strip(":-–—|_*#. ").lower()
    s = re.sub(r"\s+", " ", s)
    if not s or len(s) > 45:
        return None
    return _HEADING_LOOKUP.get(s)


def split_sections(text: str) -> dict[str, str]:
    """Split text into sections keyed by canonical name. Text before the first heading becomes 'contact'."""
    sections: dict[str, list[str]] = {}
    current = "contact"
    for line in text.split("\n"):
        key = _heading_key(line)
        if key:
            current = key
            sections.setdefault(current, [])
            continue
        sections.setdefault(current, []).append(line)
    out = {k: "\n".join(v).strip() for k, v in sections.items()}
    return {k: v for k, v in out.items() if v}


# ---------------------------------------------------------------- education
_DEGREES: list[tuple[str, int, str]] = [
    (r"\bph\.?\s?d\b|\bdoctorate\b|\bdoctor of philosophy\b", 4, "PhD"),
    (r"\bm\.?\s?tech\b|\bmaster(?:s)? of technology\b", 3, "M.Tech"),
    (r"\bm\.?\s?c\.?\s?a\b(?!\w)|\bmaster(?:s)? of computer applications?\b", 3, "MCA"),
    (r"\bm\.?\s?b\.?\s?a\b(?!\w)|\bmaster(?:s)? of business administration\b", 3, "MBA"),
    (r"\bm\.?\s?sc\b|\bmaster(?:s)? of science\b", 3, "M.Sc"),
    (r"\bm\.?\s?e\b\.?(?=\s*(?:in|\(|,|-|$))|\bmaster(?:s)? of engineering\b", 3, "M.E."),
    (r"\bmaster(?:s)?\b(?: of| in)\b", 3, "Master's"),
    (r"\bb\.?\s?tech\b|\bbachelor(?:s)? of technology\b", 2, "B.Tech"),
    (r"\bb\.?\s?e\b\.?(?=\s*(?:in|\(|,|-|$))|\bbachelor(?:s)? of engineering\b", 2, "B.E."),
    (r"\bb\.?\s?c\.?\s?a\b(?!\w)|\bbachelor(?:s)? of computer applications?\b", 2, "BCA"),
    (r"\bb\.?\s?sc\b|\bbachelor(?:s)? of science\b", 2, "B.Sc"),
    (r"\bb\.?\s?b\.?\s?a\b(?!\w)|\bbachelor(?:s)? of business administration\b", 2, "BBA"),
    (r"\bb\.?\s?com\b|\bbachelor(?:s)? of commerce\b", 2, "B.Com"),
    (r"\bbachelor(?:s)?\b(?: of| in|'s)", 2, "Bachelor's"),
    (r"\bdiploma\b|\bpolytechnic\b", 1, "Diploma"),
    (r"\b(?:12th|xii|hsc|intermediate|senior secondary|higher secondary)\b", 0, "12th"),
    (r"\b(?:10th|x\b|ssc|matriculation|secondary school)\b", 0, "10th"),
]
FIELD_KEYWORDS = [
    "computer science", "information technology", "software engineering", "computer applications", "data science",
    "artificial intelligence", "machine learning", "electronics", "electrical", "mechanical", "civil", "chemical",
    "mathematics", "statistics", "physics", "business", "commerce", "finance", "design", "information systems", "cyber security",
]
_YEAR_RE = re.compile(r"\b(19[89]\d|20[0-4]\d)\b")


def extract_education(section_text: str) -> list[dict]:
    entries: list[dict] = []
    seen: set[tuple] = set()
    for raw in [l.strip("- ").strip() for l in section_text.split("\n") if l.strip()]:
        low = raw.lower()
        for pattern, level, label in _DEGREES:
            if re.search(pattern, low):
                fields = [f for f in FIELD_KEYWORDS if f in low]
                years = _YEAR_RE.findall(raw)
                key = (label, tuple(fields), years[-1] if years else None)
                if key in seen:
                    break
                seen.add(key)
                entries.append({"degree": label, "level": level, "fields": fields, "year": int(years[-1]) if years else None, "raw": raw[:200]})
                break
    # Field of study is often on the line after the degree: attach to the nearest preceding degree if missing
    if entries and not any(e["fields"] for e in entries):
        low = section_text.lower()
        fields = [f for f in FIELD_KEYWORDS if f in low]
        if fields:
            entries[0]["fields"] = fields
    return entries


# --------------------------------------------------------------- experience
_MONTHS = {m: i + 1 for i, m in enumerate(["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"])}
_MON = r"(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)"
_END = r"(?:present|current|till date|to date|now|ongoing)"
_DATE = rf"(?:(?P<{{n}}m>{_MON})\.?,?\s*(?P<{{n}}y>(?:19|20)\d{{{{2}}}})|(?P<{{n}}n>\d{{{{1,2}}}})[/.\-](?P<{{n}}ny>(?:19|20)\d{{{{2}}}})|(?P<{{n}}yo>(?:19|20)\d{{{{2}}}}))"
_RANGE_RE = re.compile(
    rf"(?P<a>{_DATE.format(n='s')})\s*(?:-|–|—|to|until)\s*(?P<b>{_END}|{_DATE.format(n='e')})",
    re.I,
)
_STATED_YEARS_RE = re.compile(r"(\d{1,2}(?:\.\d)?)\s*\+?\s*(?:years?|yrs?)\s+(?:of\s+)?(?:professional\s+|relevant\s+|industry\s+|work\s+)?experience", re.I)


def _to_ym(m: re.Match, prefix: str) -> tuple[int, int] | None:
    g = m.groupdict()
    if g.get(f"{prefix}m") and g.get(f"{prefix}y"):
        return int(g[f"{prefix}y"]), _MONTHS[g[f"{prefix}m"][:3].lower()]
    if g.get(f"{prefix}n") and g.get(f"{prefix}ny"):
        mo = int(g[f"{prefix}n"])
        return (int(g[f"{prefix}ny"]), mo) if 1 <= mo <= 12 else None
    if g.get(f"{prefix}yo"):
        return int(g[f"{prefix}yo"]), 1
    return None


def extract_experience_months(text: str, today: date | None = None) -> tuple[int | None, int]:
    """Total months across the date ranges in `text` (overlaps merged). Returns (months|None, ranges_found)."""
    today = today or date.today()
    spans: list[tuple[int, int]] = []
    for m in _RANGE_RE.finditer(text):
        start = _to_ym(m, "s")
        if not start:
            continue
        end_txt = m.group("b").strip().lower()
        if re.fullmatch(_END, end_txt):
            end = (today.year, today.month)
        else:
            em = re.fullmatch(_DATE.format(n="e"), m.group("b").strip(), re.I)
            end = _to_ym(em, "e") if em else None
        if not end:
            continue
        s, e = start[0] * 12 + start[1], end[0] * 12 + end[1]
        if e < s or e - s > 12 * 45:
            continue
        year_only = bool(m.group("syo")) and bool(m.groupdict().get("eyo"))
        # year-only ranges ("2018 - 2019") are credited conservatively as whole years; otherwise the end month is inclusive
        spans.append((s, e if year_only else e + 1))
    if not spans:
        return None, 0
    spans.sort()
    merged = [list(spans[0])]
    for s, e in spans[1:]:
        if s <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], e)
        else:
            merged.append([s, e])
    months = sum(max(1, e - s) for s, e in merged)
    return months, len(spans)


def stated_years(text: str) -> float | None:
    m = _STATED_YEARS_RE.search(text or "")
    return float(m.group(1)) if m else None


# ---------------------------------------------------------- projects / certs
def _is_bullet(line: str) -> bool:
    return bool(re.match(r"^\s*[-*•]\s+", line))


def extract_projects(section_text: str, limit: int = 15) -> list[str]:
    """Project titles: first non-bullet short line of each block (blocks are separated by blank lines or bullet runs)."""
    titles: list[str] = []
    prev_blank = True
    prev_bullet = False
    for line in section_text.split("\n"):
        if not line.strip():
            prev_blank = True
            continue
        is_b = _is_bullet(line)
        if not is_b and len(line.strip()) <= 120 and (prev_blank or prev_bullet):
            titles.append(re.sub(r"\s*[|–—-]\s*(?:tech|stack|technologies).*$", "", line.strip(), flags=re.I)[:120])
        prev_blank, prev_bullet = False, is_b
    return titles[:limit]


def extract_certifications(section_text: str, limit: int = 15) -> list[str]:
    out = [re.sub(r"^[-*•]\s*", "", l).strip() for l in section_text.split("\n") if l.strip()]
    return [l[:150] for l in out if len(l) > 3][:limit]


def is_context_section(name: str) -> bool:
    return name in _CONTEXT_SECTIONS
