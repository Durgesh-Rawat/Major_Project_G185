from ai_engine import recommend_jobs

PROFILE = {
    "skills": ["Python", "FastAPI", "PostgreSQL", "Docker"],
    "summary": "Backend developer building REST APIs.",
    "experience": [{"title": "Backend Developer", "company": "Acme", "startDate": "2022-01", "endDate": "2024-01", "description": "Built FastAPI services"}],
    "projects": [{"name": "Inventory API", "description": "REST service", "techStack": ["FastAPI", "PostgreSQL"]}],
    "education": [{"degree": "B.Tech", "fieldOfStudy": "Computer Science", "graduationYear": 2021}],
}


def test_ranking_prefers_matching_job(jobs, config):
    recs = recommend_jobs({"profile": PROFILE}, list(jobs.values()), config=config)
    assert [r.job_id for r in recs][0] == "8"
    assert recs[0].compatibility_score > recs[-1].compatibility_score
    assert "Docker" in recs[0].matching_skills and recs[0].explanation


def test_uses_resume_when_profile_is_sparse(files, jobs, config):
    recs = recommend_jobs({"profile": {"skills": []}, "resume_path": str(files["frontend_pdf"])}, list(jobs.values()), config=config)
    assert recs[0].job_id == "9" and "React" in recs[0].matching_skills


def test_empty_inputs(jobs, config):
    assert recommend_jobs({"profile": {}}, list(jobs.values()), config=config) == []
    assert recommend_jobs({"profile": PROFILE}, [], config=config) == []


def test_top_k_and_scores_differ(jobs, config):
    recs = recommend_jobs({"profile": PROFILE}, list(jobs.values()), top_k=2, config=config)
    assert len(recs) == 2 and recs[0].compatibility_score != recs[1].compatibility_score
