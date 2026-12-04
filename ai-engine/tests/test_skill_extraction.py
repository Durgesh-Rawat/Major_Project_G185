from ai_engine.skill_extraction.skill_extractor import SkillExtractor
from ai_engine.skill_extraction.skill_taxonomy import Taxonomy

ex = SkillExtractor()


def names(text, **kw):
    return {e.name for e in ex.extract({"text": text}, **kw)}


def test_normalisation_of_variants():
    assert ex.normalize("reactjs") == "React" and ex.normalize("Postgres") == "PostgreSQL"
    assert ex.normalize("NODEJS") == "Node.js" and ex.normalize("sklearn") == "Scikit-learn"
    assert ex.normalize("Unknown Thing") == "Unknown Thing"


def test_no_substring_false_positives():
    assert "Java" not in names("Experienced with JavaScript only")
    assert "C" not in names("Expert in C++ and C# development")
    assert "Go" not in names("We go to market quickly")
    assert "REST APIs" not in names("the rest of the team")
    assert "Express.js" not in names("I express interest in the role")
    assert "Spring Boot" not in names("Spring 2023 semester")


def test_c_family_and_symbols():
    assert {"C", "C++", "C#"} <= names("Languages: C, C++, C#")
    assert ".NET" in names("Built with .NET Core")
    assert "CI/CD" in names("Maintained CI/CD pipelines")


def test_variants_map_to_one_skill():
    assert names("ReactJS and React.js and react") == {"React"}


def test_evidence_and_sections():
    ev = {e.name: e for e in ex.extract({"skills": "Python, Docker", "projects": "Built an API in Python"})}
    assert ev["Python"].in_skills_section and ev["Python"].in_context_section and ev["Python"].mentions == 2
    assert ev["Docker"].in_skills_section and not ev["Docker"].in_context_section
    assert any("API" in s for s in ev["Python"].snippets)


def test_custom_job_terms_outside_taxonomy():
    found = {e.name for e in ex.extract({"text": "Experienced in SAP HANA and Python"}, extra_terms=["SAP HANA"], scan_all_taxonomy=False)}
    assert found == {"SAP HANA"}


def test_taxonomy_is_extendable():
    t = Taxonomy(); t.extend({"Snowflake": {"category": "Data", "aliases": ["snowflake db"]}})
    e = SkillExtractor(t)
    assert {x.name for x in e.extract({"text": "used Snowflake DB daily"})} == {"Snowflake"}
