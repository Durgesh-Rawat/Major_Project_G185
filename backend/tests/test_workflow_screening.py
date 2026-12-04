"""End-to-end: candidate -> recruiter -> real AI screening -> status updates -> notifications."""
from conftest import JOB_BODY, register, upload_resume


def apply_as(make_client, email, name, path, job_id):
    c = make_client(); register(c, "CANDIDATE", email, name)
    assert upload_resume(c, path).status_code == 201
    assert c.post("/api/applications", json={"jobId": job_id}).status_code == 201, "apply failed"
    return c


def test_full_candidate_to_recruiter_workflow(make_client, recruiter, job, resume_files):
    cand = apply_as(make_client, "aarav@example.com", "Aarav Sharma", resume_files["backend_pdf"], job["id"])
    other = apply_as(make_client, "meera@example.com", "Meera Iyer", resume_files["frontend_pdf"], job["id"])

    # recruiter sees applicants, none screened yet
    page = recruiter.get(f"/api/recruiter/jobs/{job['id']}/applicants").json()
    assert page["total"] == 2 and {a["screeningStatus"] for a in page["items"]} == {"NOT_SCREENED"} and page["items"][0]["resumeStatus"] == "PARSED"
    assert recruiter.get(f"/api/screening/{job['id']}/results").json() == []

    # start screening (background task executes the real engine)
    r = recruiter.post(f"/api/screening/{job['id']}/analyze")
    assert r.status_code == 202 and r.json()["status"] in ("QUEUED", "RUNNING", "COMPLETED") and r.json()["total"] == 2
    st = recruiter.get(f"/api/screening/{job['id']}/status").json()
    assert st["status"] == "COMPLETED" and st["processed"] == 2 and st["failed"] == 0

    results = recruiter.get(f"/api/screening/{job['id']}/results").json()
    assert [x["candidateName"] for x in results] == ["Aarav Sharma", "Meera Iyer"]     # sorted by score desc
    top, low = results
    assert top["overallScore"] > low["overallScore"] + 25
    assert set(top["matchingSkills"]) == {"Python", "FastAPI", "PostgreSQL", "Docker"} and top["missingSkills"] == []
    assert set(low["missingSkills"]) == {"Python", "FastAPI", "PostgreSQL", "Docker"}
    for k in ("skillsScore", "experienceScore", "educationScore", "semanticScore"):
        assert 0 <= top[k] <= 100
    assert top["strengths"] and "summary" in top and top["embeddingBackend"] == "tfidf-fallback" and top["extractionWarnings"]
    assert abs(top["overallScore"] - sum(top[k] * w for k, w in (("skillsScore", .4), ("experienceScore", .25), ("educationScore", .1), ("semanticScore", .25)))) < 0.5
    assert any("Docker" in v for v in low["verificationAreas"])

    # applicants list now carries the real score; filter + sort by score
    page = recruiter.get(f"/api/recruiter/jobs/{job['id']}/applicants", params={"sort": "score_desc"}).json()
    assert [a["candidateName"] for a in page["items"]] == ["Aarav Sharma", "Meera Iyer"] and page["items"][0]["aiScore"] == top["overallScore"]
    assert recruiter.get("/api/recruiter/applicants", params={"minScore": 70}).json()["total"] == 1
    assert recruiter.get("/api/recruiter/applicants", params={"screeningStatus": "COMPLETED"}).json()["total"] == 2
    assert recruiter.get("/api/recruiter/applicants", params={"q": "meera"}).json()["total"] == 1
    assert recruiter.get(f"/api/screening/{job['id']}/results", params={"minScore": 70}).json()[0]["candidateName"] == "Aarav Sharma"
    assert recruiter.get(f"/api/screening/{job['id']}/results/{top['candidateId']}").json()["overallScore"] == top["overallScore"]

    # candidate details contain profile + resume + screening
    app_id = top["applicationId"]
    det = recruiter.get(f"/api/recruiter/applications/{app_id}").json()
    assert det["screening"]["overallScore"] == top["overallScore"] and det["resume"]["fileName"] == "backend_dev.pdf" and det["profile"]["fullName"] == "Aarav Sharma"
    dl = recruiter.get(f"/api/recruiter/candidates/{top['candidateId']}/resume")
    assert dl.status_code == 200 and dl.content.startswith(b"%PDF")

    # screening is idempotent: nothing new to analyse, no duplicate work
    again = recruiter.post(f"/api/screening/{job['id']}/analyze")
    assert again.status_code == 200 and again.json()["status"] == "COMPLETED" and again.json()["analyzed"] == 0

    # shortlist -> candidate sees status + notification; reject the other
    s = recruiter.patch(f"/api/applications/{app_id}/status", json={"status": "SHORTLISTED", "note": "Strong backend skills"})
    assert s.status_code == 200 and s.json()["status"] == "SHORTLISTED"
    recruiter.patch(f"/api/applications/{low['applicationId']}/status", json={"status": "REJECTED"})
    mine = cand.get("/api/candidates/applications").json()[0]
    assert mine["status"] == "SHORTLISTED" and [h["status"] for h in mine["history"]] == ["APPLIED", "SHORTLISTED"] and mine["history"][1]["note"] == "Strong backend skills"
    notes = cand.get("/api/notifications").json()
    assert notes[0]["type"] == "SHORTLISTED" and "Backend Engineer" in notes[0]["message"]
    assert cand.post(f"/api/notifications/{notes[0]['id']}/read").status_code == 204
    assert cand.get("/api/notifications").json()[0]["isRead"] is True
    assert cand.post("/api/notifications/read-all").status_code == 204
    rec_notes = recruiter.get("/api/notifications").json()
    assert any(n["type"] == "SCREENING_COMPLETE" for n in rec_notes)

    dash = recruiter.get("/api/recruiter/dashboard").json()
    assert dash["totals"] == {"activeJobs": 1, "applicants": 2, "shortlisted": 1, "rejected": 1}
    assert dash["screeningActivity"] == {"screened": 2, "pending": 0, "notScreened": 0} and len(dash["applicationsTrend"]) == 7
    assert dash["jobPerformance"][0]["applicants"] == 2 and len(dash["recentApplications"]) == 2
    cd = cand.get("/api/candidates/dashboard").json()
    assert cd["totals"]["applications"] == 1 and cd["totals"]["shortlisted"] == 1 and 0 < cd["profileCompletion"] <= 100 and cd["resume"]["fileName"]


def test_screening_retry_after_failure_and_missing_resume(make_client, recruiter, job, resume_files):
    c = apply_as(make_client, "x@example.com", "Xavier Roy", resume_files["backend_pdf"], job["id"])
    c.delete("/api/candidates/resume")                              # resume disappears after applying
    r = recruiter.post(f"/api/screening/{job['id']}/analyze")
    assert r.status_code == 202
    st = recruiter.get(f"/api/screening/{job['id']}/status").json()
    assert st["status"] == "FAILED" and st["failed"] == 1
    page = recruiter.get(f"/api/recruiter/jobs/{job['id']}/applicants").json()["items"][0]
    assert page["screeningStatus"] == "FAILED" and page["resumeStatus"] == "MISSING" and page["aiScore"] is None
    # candidate uploads a new resume -> retry succeeds
    assert upload_resume(c, resume_files["backend_docx"]).status_code == 201
    assert recruiter.post(f"/api/screening/{job['id']}/analyze").status_code == 202
    assert recruiter.get(f"/api/screening/{job['id']}/status").json()["status"] == "COMPLETED"
    res = recruiter.get(f"/api/screening/{job['id']}/results").json()
    assert len(res) == 1 and res[0]["overallScore"] > 70
    # rescreen re-analyses everyone
    assert recruiter.post(f"/api/screening/{job['id']}/analyze", params={"rescreen": "true"}).json()["total"] == 1


def test_corrupt_resume_fails_gracefully(make_client, recruiter, job):
    c = make_client(); register(c, "CANDIDATE", "bad@example.com", "Bad Resume")
    c.post("/api/candidates/resume/upload", files={"file": ("bad.pdf", b"%PDF-1.4 not parseable", "application/pdf")})
    assert c.post("/api/applications", json={"jobId": job["id"]}).status_code == 201
    recruiter.post(f"/api/screening/{job['id']}/analyze")
    item = recruiter.get(f"/api/recruiter/jobs/{job['id']}/applicants").json()["items"][0]
    assert item["screeningStatus"] == "FAILED" and item["resumeStatus"] == "FAILED"


def test_no_duplicate_concurrent_runs(recruiter, job, make_client, resume_files):
    from app.database.session import SessionLocal
    from app.models import ScreeningRun
    apply_as(make_client, "d@example.com", "Dev D", resume_files["backend_pdf"], job["id"])
    with SessionLocal() as db:                                       # simulate a run that is still in progress
        db.add(ScreeningRun(job_id=int(job["id"]), status="RUNNING", total=1)); db.commit()
    r = recruiter.post(f"/api/screening/{job['id']}/analyze")
    assert r.status_code == 200 and r.json()["status"] == "RUNNING" and "already in progress" in r.json()["message"]
    with SessionLocal() as db:
        from sqlalchemy import func, select
        assert db.scalar(select(func.count(ScreeningRun.id))) == 1


def test_interrupted_runs_recovered_on_startup(recruiter, job):
    from app.database.session import SessionLocal
    from app.models import ScreeningRun
    from app.services.screening_service import recover_interrupted_runs
    with SessionLocal() as db:
        db.add(ScreeningRun(job_id=int(job["id"]), status="RUNNING", total=1)); db.commit()
    assert recover_interrupted_runs() == 1
    assert recruiter.get(f"/api/screening/{job['id']}/status").json()["status"] == "FAILED"


def test_recommendations_use_real_matching(candidate, recruiter, resume_files):
    recruiter.post("/api/jobs", json=JOB_BODY)
    recruiter.post("/api/jobs", json={**JOB_BODY, "title": "Frontend Developer", "description": "Build UIs with React, Next.js and TypeScript.",
                                      "requiredSkills": ["React", "Next.js", "TypeScript"], "preferredSkills": ["Figma"], "experienceLevel": "MID", "experienceRequired": "3-5 years"})
    assert candidate.get("/api/candidates/recommended-jobs").json() == []           # nothing known about the candidate yet
    upload_resume(candidate, resume_files["backend_pdf"])
    candidate.put("/api/candidates/profile", json={"skills": ["Python", "FastAPI", "PostgreSQL", "Docker"]})
    recs = candidate.get("/api/candidates/recommended-jobs").json()
    assert [r["title"] for r in recs][0] == "Backend Engineer" and len(recs) == 2
    assert recs[0]["matchScore"] > recs[1]["matchScore"] and "Docker" in recs[0]["matchingSkills"] and recs[0]["matchExplanation"]
    assert set(recs[1]["missingSkills"]) == {"React", "Next.js", "TypeScript"}
