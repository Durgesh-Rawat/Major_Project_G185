"""Skill extraction with word-boundary matching, normalisation and per-section evidence."""
from __future__ import annotations

import re
from functools import lru_cache
from typing import Iterable

from ..models.schemas import SkillEvidence
from ..resume_parser.section_extractor import is_context_section
from .skill_taxonomy import Taxonomy, default_taxonomy

_LEFT = r"(?<![A-Za-z0-9_+#])"
_RIGHT = r"(?![A-Za-z0-9_+#])"


def _alias_pattern(alias: str, case_sensitive: bool, not_followed: Iterable[str] = ()) -> re.Pattern:
    esc = re.escape(alias)
    esc = esc.replace(r"\ ", r"[\s_]+").replace(r"\-", r"[\s\-]?")
    neg = "".join(f"(?!{p})" for p in not_followed)
    # a trailing '.' is allowed (end of sentence); '.net' keeps its leading dot
    return re.compile(f"{_LEFT}{esc}{_RIGHT}{neg}", 0 if case_sensitive else re.I)


class SkillExtractor:
    def __init__(self, taxonomy: Taxonomy | None = None):
        self.taxonomy = taxonomy or default_taxonomy()
        self._patterns: dict[str, list[re.Pattern]] = {}
        self._build()

    def _build(self) -> None:
        for canon, spec in self.taxonomy.entries.items():
            cs_exact = set(spec.get("case_sensitive", []))
            nf = spec.get("not_followed_by", [])
            pats = []
            for alias in sorted(set(spec["aliases"]), key=len, reverse=True):
                pats.append(_alias_pattern(alias, alias in cs_exact, nf))
            self._patterns[canon] = pats

    def _adhoc(self, term: str) -> list[re.Pattern]:
        return [_alias_pattern(term, False)]

    def normalize(self, name: str) -> str:
        return self.taxonomy.normalize(name)

    def _find(self, canon: str, text: str, extra_terms: dict[str, list[re.Pattern]]) -> list[re.Match]:
        pats = self._patterns.get(canon) or extra_terms.get(canon) or []
        found: list[re.Match] = []
        for p in pats:
            found.extend(p.finditer(text))
        found.sort(key=lambda m: m.start())
        # drop overlapping hits caused by several aliases matching the same span
        dedup: list[re.Match] = []
        last_end = -1
        for m in found:
            if m.start() >= last_end:
                dedup.append(m)
                last_end = m.end()
        return dedup

    def extract(
        self,
        sections: dict[str, str],
        extra_terms: Iterable[str] = (),
        scan_all_taxonomy: bool = True,
    ) -> list[SkillEvidence]:
        """Find skills per section. `extra_terms` (e.g. a job's custom skills) are searched even if not in the taxonomy."""
        extra: dict[str, list[re.Pattern]] = {}
        canon_terms: list[str] = []
        for t in extra_terms:
            c = self.normalize(t)
            canon_terms.append(c)
            if c not in self._patterns:
                extra[c] = self._adhoc(c)
        names = list(self._patterns) if scan_all_taxonomy else []
        names += [c for c in dict.fromkeys(canon_terms) if c not in names]

        scan_sections = {k: v for k, v in sections.items() if k != "contact"}  # names / contact details are not skills
        if not scan_sections:
            scan_sections = dict(sections)
        evidence: dict[str, SkillEvidence] = {}
        for sec, text in scan_sections.items():
            for canon in names:
                matches = self._find(canon, text, extra)
                if not matches:
                    continue
                ev = evidence.setdefault(canon, SkillEvidence(name=canon))
                ev.mentions += len(matches)
                if sec == "skills":
                    ev.in_skills_section = True
                elif is_context_section(sec) or sec == "other":
                    ev.in_context_section = True
                if len(ev.snippets) < 2 and (sec != "skills" or not ev.snippets):
                    m = matches[0]
                    a, b = max(0, m.start() - 45), min(len(text), m.end() + 45)
                    ev.snippets.append(("…" if a else "") + " ".join(text[a:b].split()) + ("…" if b < len(text) else ""))
        return sorted(evidence.values(), key=lambda e: (-e.mentions, e.name))

    def extract_names(self, text: str) -> list[str]:
        """Skills mentioned anywhere in a free text (e.g. a job description)."""
        return [e.name for e in self.extract({"text": text})]


@lru_cache(maxsize=1)
def default_extractor() -> SkillExtractor:
    return SkillExtractor()
