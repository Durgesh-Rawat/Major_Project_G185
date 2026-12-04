import pytest

from ai_engine import ScoringConfig, analyze_resume_against_job, EngineConfig
from ai_engine.screening import score_calculator as sc


def run(files, key, job, config):
    return analyze_resume_against_job(str(files[key]), job, config, candidate_id="c1")


def test_report_fields_and_ranges(files, jobs, config):
    r = run(files, "backend_pdf", jobs["backend"], config)
    for v in (r.overall_score, r.skill_match_score, r.experience_score, r.education_score, r.semantic_similarity):
        assert v is not None and 0 <= v <= 100
    assert r.analysis_status == "COMPLETED" and r.candidate_id == "c1" and r.job_id == "8"
    assert set(r.matching_skills) == {"Python", "FastAPI", "PostgreSQL", "Docker"} and r.missing_skills == []
    assert r.preferred_skills_matched == ["Git"]
    assert r.screening_summary and "decision-support" in r.screening_summary


def test_scores_are_computed_not_constant(files, jobs, config):
    good = run(files, "backend_pdf", jobs["backend"], config)
    bad = run(files, "frontend_pdf", jobs["backend"], config)
    assert good.overall_score > bad.overall_score + 25
    assert set(bad.missing_skills) == {"Python", "FastAPI", "PostgreSQL", "Docker"}
    assert any("Docker" in a for a in bad.areas_to_verify)


def test_pdf_and_docx_give_same_result(files, jobs, config):
    a, b = run(files, "backend_pdf", jobs["backend"], config), run(files, "backend_docx", jobs["backend"], config)
    assert a.overall_score == b.overall_score and a.matching_skills == b.matching_skills


def test_formula_is_weighted_mean(files, jobs, config):
    r = run(files, "backend_pdf", jobs["backend"], config)
    w = ScoringConfig().weights()
    expected = (r.skill_match_score * w["skills"] + r.experience_score * w["experience"] + r.education_score * w["education"] + r.semantic_similarity * w["semantic"]) / sum(w.values())
    assert r.overall_score == pytest.approx(expected, abs=0.3)
    assert sum(r.weights_used.values()) == pytest.approx(1.0, abs=0.01)


def test_weights_are_configurable(files, jobs):
    cfg = EngineConfig(scoring=ScoringConfig(w_skills=1, w_experience=0, w_education=0, w_semantic=0))
    r = analyze_resume_against_job(str(files["backend_pdf"]), jobs["backend"], cfg)
    assert r.overall_score == r.skill_match_score


def test_missing_information_is_not_a_penalty(files, jobs, config):
    # fresher resume has no dated experience; senior job -> experience not scored, weights renormalised
    job = dict(jobs["backend"], experienceRequired="5+ years", experienceLevel="SENIOR")
    r = run(files, "fresher_docx", job, config)
    assert r.experience_score is None and "experience" not in r.weights_used
    assert r.overall_score is not None and any("experience" in w.lower() for w in r.extraction_warnings)


def test_entry_level_job_rewards_projects(files, jobs, config):
    r = run(files, "fresher_docx", jobs["intern"], config)
    assert r.experience_score >= 80 and r.education_score == 100
    assert set(r.matching_skills) == {"JavaScript", "React"}


def test_fallback_is_reported_honestly(files, jobs, config):
    r = run(files, "backend_pdf", jobs["backend"], config)
    assert r.embedding_backend == "tfidf-fallback"
    assert any("fallback" in w.lower() for w in r.extraction_warnings)


def test_experience_shortfall_flagged(files, jobs, config):
    job = dict(jobs["backend"], experienceRequired="8+ years", experienceLevel="SENIOR")
    r = run(files, "backend_pdf", job, config)
    assert r.experience_score < 60 and any("below" in a for a in r.areas_to_verify)


def test_required_skills_inferred_from_description(files, config):
    job = {"id": "1", "title": "Python developer", "description": "Work with Python, FastAPI and Docker.", "requiredSkills": []}
    r = run(files, "backend_pdf", job, config)
    assert {"Python", "FastAPI", "Docker"} <= set(r.matching_skills)
    assert any("inferred" in w for w in r.extraction_warnings)


def test_no_identity_in_embedding_text(files):
    from ai_engine import parse_resume
    from ai_engine.screening.screening_pipeline import resume_chunks
    text = " ".join(resume_chunks(parse_resume(files["backend_pdf"]))).lower()
    assert "aarav" not in text and "example.com" not in text and "98765" not in text


def test_component_helpers():
    cfg = ScoringConfig()
    assert sc.combine({"skills": 80, "experience": None, "education": None, "semantic": None}, cfg) == (80.0, {"skills": 1.0})
    assert sc.combine({"skills": None, "experience": None, "education": None, "semantic": None}, cfg)[0] is None
    assert sc.required_years(sc.JobSpec(experience_required="2–4 years")) == (2.0, 4.0)
    assert sc.required_years(sc.JobSpec(experience_level="SENIOR")) == (6.0, None)


def test_unreadable_resume_raises(tmp_path, jobs, config):
    from ai_engine import ResumeParseError
    f = tmp_path / "bad.pdf"; f.write_bytes(b"junk")
    with pytest.raises(ResumeParseError):
        analyze_resume_against_job(str(f), jobs["backend"], config)
