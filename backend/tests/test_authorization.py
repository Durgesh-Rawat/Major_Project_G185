"""Role-based access control and ownership checks."""
from conftest import JOB_BODY, register, upload_resume


def test_endpoints_require_authentication(make_client):
    a = make_client()
    for method, url in [("get", "/api/candidates/profile"), ("get", "/api/recruiter/dashboard"), ("get", "/api/admin/users"), ("get", "/api/notifications"),
                        ("post", "/api/screening/1/analyze"), ("get", "/api/candidates/resume/download"), ("get", "/api/recruiter/company")]:
        assert getattr(a, method)(url).status_code == 401, url


def test_role_boundaries(candidate, recruiter, make_client):
    for url in ("/api/recruiter/dashboard", "/api/admin/dashboard", "/api/screening/1/results"):
        assert candidate.get(url).status_code == 403, url
    for url in ("/api/candidates/dashboard", "/api/candidates/profile", "/api/admin/users", "/api/candidates/applications"):
        assert recruiter.get(url).status_code == 403, url


def test_recruiter_only_sees_own_applicants_and_screening(make_client, recruiter, job, resume_files):
    c = make_client(); register(c, "CANDIDATE", "c@example.com", "Cand One"); upload_resume(c, resume_files["backend_pdf"])
    app_id = c.post("/api/applications", json={"jobId": job["id"]}).json()["id"]
    other = make_client(); register(other, "RECRUITER", "other@example.com", company="Rival Inc")
    jid = job["id"]
    cand_id = recruiter.get("/api/recruiter/jobs/%s/applicants" % jid).json()["items"][0]["candidateId"]
    assert other.get(f"/api/recruiter/jobs/{jid}/applicants").status_code == 404
    assert other.get(f"/api/recruiter/applications/{app_id}").status_code == 404
    assert other.get(f"/api/recruiter/candidates/{cand_id}/resume").status_code == 404
    assert other.get(f"/api/recruiter/applicants/{cand_id}").status_code == 404
    assert other.post(f"/api/screening/{jid}/analyze").status_code == 404
    assert other.get(f"/api/screening/{jid}/results").status_code == 404
    assert other.get(f"/api/screening/{jid}/status").status_code == 404
    assert other.patch(f"/api/applications/{app_id}/status", json={"status": "SELECTED"}).status_code == 404
    assert other.get("/api/recruiter/applicants").json()["total"] == 0
    assert other.get("/api/recruiter/jobs").json()["total"] == 0
    assert recruiter.get(f"/api/recruiter/candidates/{cand_id}/resume").status_code == 200


def test_notifications_are_private(candidate, recruiter, job, resume_files):
    upload_resume(candidate, resume_files["backend_pdf"]); candidate.post("/api/applications", json={"jobId": job["id"]})
    nid = recruiter.get("/api/notifications").json()[0]["id"]
    assert candidate.post(f"/api/notifications/{nid}/read").status_code == 404
    assert recruiter.post(f"/api/notifications/{nid}/read").status_code == 204


def test_status_update_validation(candidate, recruiter, job, resume_files):
    upload_resume(candidate, resume_files["backend_pdf"]); app_id = candidate.post("/api/applications", json={"jobId": job["id"]}).json()["id"]
    assert recruiter.patch(f"/api/applications/{app_id}/status", json={"status": "HIRED"}).status_code == 422
    assert candidate.patch(f"/api/applications/{app_id}/status", json={"status": "SELECTED"}).status_code == 403


def test_admin_apis(admin, candidate, recruiter, job, resume_files):
    upload_resume(candidate, resume_files["backend_pdf"]); candidate.post("/api/applications", json={"jobId": job["id"]})
    d = admin.get("/api/admin/dashboard").json()
    assert d["totals"] == {"users": 2, "candidates": 1, "recruiters": 1, "jobs": 1, "applications": 1} and len(d["activity"]) == 8
    assert sum(p["users"] for p in d["activity"]) == 2
    users = admin.get("/api/admin/users", params={"role": "CANDIDATE"}).json()
    assert users["total"] == 1 and users["items"][0]["email"] == "cand@example.com" and set(users) == {"items", "total", "page", "pageSize"}
    assert all(u["role"] != "ADMIN" for u in admin.get("/api/admin/users").json()["items"])
    assert admin.get("/api/admin/users", params={"q": "rhea"}).json()["total"] == 1
    jobs = admin.get("/api/admin/jobs").json()
    assert jobs["total"] == 1 and jobs["items"][0]["applicantsCount"] == 1 and jobs["items"][0]["isFlagged"] is False
    # report -> flagged -> hidden publicly -> admin dismisses
    assert candidate.post(f"/api/jobs/{job['id']}/report", json={"reason": "Suspicious posting"}).status_code == 204
    assert candidate.get("/api/jobs").json()["total"] == 0
    fl = admin.get("/api/admin/jobs", params={"flaggedOnly": "true"}).json()
    assert fl["total"] == 1 and fl["items"][0]["flagReason"] == "Suspicious posting"
    assert admin.post(f"/api/admin/jobs/{job['id']}/moderation", json={"action": "dismiss"}).status_code == 204
    assert candidate.get("/api/jobs").json()["total"] == 1
    a = admin.get("/api/admin/analytics").json()
    assert len(a["registrations"]) == 6 and sum(p["candidates"] for p in a["registrations"]) == 1 and sum(p["value"] for p in a["jobPostings"]) == 1
    assert {s["status"] for s in a["applicationStats"]} == {"Applied", "Under review", "Shortlisted", "Interview", "Selected", "Rejected"}
    assert next(s for s in a["applicationStats"] if s["status"] == "Applied")["count"] == 1
    assert admin.delete(f"/api/admin/jobs/{job['id']}").status_code == 204
    assert admin.get("/api/admin/jobs").json()["total"] == 0 and admin.delete("/api/admin/jobs/999").status_code == 404
    assert admin.patch("/api/admin/users/999/status", json={"isActive": False}).status_code == 404


def test_contact_form_and_health(make_client):
    c = make_client()
    assert c.post("/api/contact", json={"name": "Visitor", "email": "v@example.com", "subject": "Hi", "message": "Hello there"}).status_code == 201
    assert c.post("/api/contact", json={"name": "V", "email": "bad", "subject": "", "message": ""}).status_code == 422
    assert c.get("/api/health").json() == {"status": "ok"}
    assert c.get("/api/health/ai").json()["backend"] == "tfidf-fallback"


def test_image_uploads(candidate, recruiter):
    png = b"\x89PNG\r\n\x1a\n" + b"0" * 64
    r = candidate.post("/api/candidates/profile/avatar", files={"file": ("me.png", png, "image/png")})
    assert r.status_code == 200 and r.json()["url"].startswith("http://localhost:8000/media/")
    assert candidate.get("/api/auth/me").json()["avatarUrl"] == r.json()["url"]
    assert candidate.post("/api/candidates/profile/avatar", files={"file": ("me.png", b"nope", "image/png")}).status_code == 400
    assert candidate.post("/api/candidates/profile/avatar", files={"file": ("me.svg", b"<svg/>", "image/svg+xml")}).status_code == 400
    lg = recruiter.post("/api/recruiter/company/logo", files={"file": ("logo.png", png, "image/png")})
    assert lg.status_code == 200 and recruiter.get("/api/recruiter/company").json()["logoUrl"] == lg.json()["url"]
    assert recruiter.get("/api/recruiter/company").json()["name"] == "Acme Tech"
