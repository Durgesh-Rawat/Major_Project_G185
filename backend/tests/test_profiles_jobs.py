from conftest import JOB_BODY, register, upload_resume


def test_candidate_profile_roundtrip_camelcase(candidate):
    p = candidate.get("/api/candidates/profile").json()
    assert p["fullName"] == "Aarav Sharma" and p["skills"] == [] and "full_name" not in p
    body = {"fullName": "Aarav S", "phone": "+91 99999", "location": "Pune", "college": "GLA University", "degree": "B.Tech", "graduationYear": 2026,
            "skills": ["Python", "python", "React"], "linkedinUrl": "https://linkedin.com/in/a",
            "experience": [{"id": "e1", "title": "Dev", "company": "Acme", "startDate": "2024-01", "endDate": None, "current": True, "description": "x"}],
            "projects": [{"id": "p1", "name": "Shopper", "description": "shop", "techStack": ["React"]}],
            "education": [{"id": "ed1", "degree": "B.Tech", "institution": "GLA", "fieldOfStudy": "CS", "graduationYear": 2026}],
            "certifications": [{"id": "c1", "name": "AI-900", "issuer": "Microsoft", "year": 2025}]}
    r = candidate.put("/api/candidates/profile", json=body)
    assert r.status_code == 200, r.text
    p = r.json()
    assert p["fullName"] == "Aarav S" and p["skills"] == ["Python", "React"] and p["projects"][0]["techStack"] == ["React"]
    assert candidate.get("/api/auth/me").json()["name"] == "Aarav S"
    assert candidate.put("/api/candidates/profile", json={"phone": "123"}).json()["skills"] == ["Python", "React"]  # partial update keeps the rest


def test_job_crud_and_ownership(recruiter, make_client, job):
    jid = job["id"]
    assert job["companyName"] == "Acme Tech" and job["deadline"] == "2099-12-31" and job["applicantsCount"] == 0
    other = make_client(); register(other, "RECRUITER", "r2@example.com", company="Other Co")
    assert other.put(f"/api/jobs/{jid}", json=JOB_BODY).status_code == 404
    assert other.delete(f"/api/jobs/{jid}").status_code == 404
    assert other.patch(f"/api/jobs/{jid}/active", json={"isActive": False}).status_code == 404
    upd = recruiter.put(f"/api/jobs/{jid}", json={**JOB_BODY, "title": "Senior Backend Engineer"})
    assert upd.status_code == 200 and upd.json()["title"] == "Senior Backend Engineer"
    assert recruiter.patch(f"/api/jobs/{jid}/active", json={"isActive": False}).json()["isActive"] is False
    anon = make_client()
    assert anon.get(f"/api/jobs/{jid}").status_code == 404           # inactive jobs are hidden from the public
    assert recruiter.get(f"/api/jobs/{jid}").status_code == 200        # but visible to the owner
    assert recruiter.delete(f"/api/jobs/{jid}").status_code == 204


def test_job_validation_and_roles(candidate, recruiter):
    assert candidate.post("/api/jobs", json=JOB_BODY).status_code == 403
    assert recruiter.post("/api/jobs", json={**JOB_BODY, "salaryMin": 10, "salaryMax": 5}).status_code == 422
    assert recruiter.post("/api/jobs", json={**JOB_BODY, "title": "x"}).status_code == 422
    assert make_anon(recruiter).post("/api/jobs", json=JOB_BODY).status_code == 401


def make_anon(c):
    from fastapi.testclient import TestClient
    return TestClient(c.app, base_url="http://localhost:8000")


def test_public_listing_pagination_filters_sorting(recruiter, make_client):
    for i, (t, loc, et, lvl, sk) in enumerate([("React Developer", "Remote", "REMOTE", "MID", ["React"]), ("Python Developer", "Pune", "FULL_TIME", "JUNIOR", ["Python"]),
                                               ("Data Intern", "Delhi", "INTERNSHIP", "FRESHER", ["SQL"])]):
        assert recruiter.post("/api/jobs", json={**JOB_BODY, "title": t, "location": loc, "employmentType": et, "experienceLevel": lvl, "requiredSkills": sk, "salaryMax": 1000 * (i + 1) + 1000000}).status_code == 201
    a = make_client()
    page = a.get("/api/jobs", params={"page": 1, "pageSize": 2}).json()
    assert set(page) == {"items", "total", "page", "pageSize"} and page["total"] == 3 and len(page["items"]) == 2 and page["pageSize"] == 2
    assert page["items"][0]["title"] == "Data Intern"                                     # newest first
    assert a.get("/api/jobs", params={"q": "intern"}).json()["total"] == 1
    assert a.get("/api/jobs", params={"employmentType": "REMOTE"}).json()["items"][0]["title"] == "React Developer"
    assert a.get("/api/jobs", params={"skills": ["react", "sql"]}).json()["total"] == 2
    assert a.get("/api/jobs", params={"location": "pun"}).json()["total"] == 1
    assert [j["title"] for j in a.get("/api/jobs", params={"sort": "title"}).json()["items"]][0] == "Data Intern"
    assert a.get("/api/jobs", params={"sort": "salary_high"}).json()["items"][0]["title"] == "Data Intern"
    assert a.get("/api/jobs", params={"employmentType": "BOGUS"}).status_code == 422
    assert a.get("/api/jobs", params={"pageSize": 1000}).status_code == 422


def test_expired_deadline_hidden_and_not_applicable(recruiter, candidate, resume_files):
    assert recruiter.post("/api/jobs", json={**JOB_BODY, "deadline": "2020-01-01"}).status_code == 201
    assert candidate.get("/api/jobs").json()["total"] == 0


def test_recruiter_without_company_cannot_post(make_client):
    c = make_client(); register(c, "RECRUITER", "nocompany@example.com")
    r = c.post("/api/jobs", json=JOB_BODY)
    assert r.status_code == 400 and r.json()["code"] == "COMPANY_REQUIRED"
    assert c.put("/api/recruiter/company", json={"name": "NewCo", "description": "d", "website": "https://n.co"}).status_code == 200
    assert c.post("/api/jobs", json=JOB_BODY).status_code == 201


def test_bookmarks(candidate, job):
    assert candidate.post("/api/candidates/bookmarks", json={"jobId": job["id"]}).status_code == 201
    assert candidate.post("/api/candidates/bookmarks", json={"jobId": job["id"]}).status_code == 201  # idempotent
    assert [j["id"] for j in candidate.get("/api/candidates/bookmarks").json()] == [job["id"]]
    assert candidate.delete(f"/api/candidates/bookmarks/{job['id']}").status_code == 204
    assert candidate.get("/api/candidates/bookmarks").json() == []
