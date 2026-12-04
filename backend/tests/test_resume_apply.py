from pathlib import Path

from conftest import register, upload_resume


def test_resume_upload_download_delete(candidate, resume_files, tmp_path):
    assert candidate.get("/api/candidates/resume").json() is None
    r = upload_resume(candidate, resume_files["backend_pdf"])
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["fileName"] == "backend_dev.pdf" and body["mimeType"] == "application/pdf" and body["parseStatus"] in ("UPLOADED", "PARSING", "PARSED")
    meta = candidate.get("/api/candidates/resume").json()
    assert meta["parseStatus"] == "PARSED"            # background task ran the real parser
    dl = candidate.get("/api/candidates/resume/download")
    assert dl.status_code == 200 and dl.content.startswith(b"%PDF-") and "backend_dev.pdf" in dl.headers["content-disposition"]
    assert dl.headers["cache-control"] == "private, no-store"
    # replacing keeps exactly one resume and removes the old file from disk
    old = [p for p in Path(__import__("os").environ["UPLOAD_DIR"], "resumes").glob("*.pdf")]
    assert upload_resume(candidate, resume_files["backend_docx"]).status_code == 201
    assert candidate.get("/api/candidates/resume").json()["fileName"] == "backend_dev.docx"
    assert not any(p.exists() for p in old)
    assert candidate.delete("/api/candidates/resume").status_code == 204
    assert candidate.get("/api/candidates/resume").json() is None
    assert candidate.delete("/api/candidates/resume").status_code == 404


def test_upload_validation(candidate, tmp_path):
    def up(name, data):
        return candidate.post("/api/candidates/resume/upload", files={"file": (name, data, "application/pdf")})
    assert up("cv.txt", b"hello").status_code == 400
    assert up("cv.pdf", b"not really a pdf").status_code == 400            # magic bytes
    assert up("cv.docx", b"PKnot a docx").status_code == 400
    assert up("cv.pdf", b"").status_code == 400
    assert up("cv.pdf", b"%PDF-1.4" + b"0" * (6 * 1024 * 1024)).status_code == 413
    assert up("../../etc/passwd.pdf", b"x").status_code == 400
    assert candidate.get("/api/candidates/resume").json() is None


def test_corrupt_but_valid_looking_pdf_marked_failed(candidate):
    r = candidate.post("/api/candidates/resume/upload", files={"file": ("broken.pdf", b"%PDF-1.4\ngarbage that is not a real pdf", "application/pdf")})
    assert r.status_code == 201
    assert candidate.get("/api/candidates/resume").json()["parseStatus"] == "FAILED"


def test_stored_name_is_server_generated(candidate, resume_files):
    upload_resume(candidate, resume_files["backend_pdf"])
    names = [p.name for p in Path(__import__("os").environ["UPLOAD_DIR"], "resumes").iterdir()]
    assert names and all(len(n.split(".")[0]) == 32 and n.endswith((".pdf", ".docx")) for n in names)


def test_resumes_not_publicly_served(candidate, resume_files, make_client):
    upload_resume(candidate, resume_files["backend_pdf"])
    name = next(Path(__import__("os").environ["UPLOAD_DIR"], "resumes").iterdir()).name
    anon = make_client()
    for url in (f"/media/{name}", f"/uploads/resumes/{name}", f"/resumes/{name}", "/api/candidates/resume/download"):
        assert anon.get(url).status_code in (401, 404)


def test_apply_requires_resume_and_blocks_duplicates(candidate, recruiter, job, resume_files):
    r = candidate.post("/api/applications", json={"jobId": job["id"]})
    assert r.status_code == 400 and r.json()["code"] == "RESUME_REQUIRED"
    upload_resume(candidate, resume_files["backend_pdf"])
    r = candidate.post("/api/applications", json={"jobId": job["id"]})
    assert r.status_code == 201, r.text
    app = r.json()
    assert app["status"] == "APPLIED" and app["jobTitle"] == "Backend Engineer" and app["companyName"] == "Acme Tech" and app["history"][0]["status"] == "APPLIED"
    dup = candidate.post("/api/applications", json={"jobId": job["id"]})
    assert dup.status_code == 409 and dup.json()["code"] == "ALREADY_APPLIED"
    assert [a["id"] for a in candidate.get("/api/candidates/applications").json()] == [app["id"]]
    assert [a["id"] for a in candidate.get("/api/applications").json()] == [app["id"]]
    assert candidate.post("/api/applications", json={"jobId": "99999"}).status_code == 404
    assert recruiter.post("/api/applications", json={"jobId": job["id"]}).status_code == 403
    notes = recruiter.get("/api/notifications").json()
    assert notes[0]["type"] == "NEW_APPLICANT" and notes[0]["isRead"] is False and notes[0]["href"].startswith("/recruiter/candidates/")


def test_apply_to_inactive_or_closed_job(candidate, recruiter, job, resume_files):
    upload_resume(candidate, resume_files["backend_pdf"])
    recruiter.patch(f"/api/jobs/{job['id']}/active", json={"isActive": False})
    assert candidate.post("/api/applications", json={"jobId": job["id"]}).status_code == 404


def test_candidates_cannot_see_each_others_applications(candidate, recruiter, job, resume_files, make_client):
    upload_resume(candidate, resume_files["backend_pdf"])
    app = candidate.post("/api/applications", json={"jobId": job["id"]}).json()
    other = make_client(); register(other, "CANDIDATE", "c2@example.com")
    assert other.get(f"/api/applications/{app['id']}").status_code == 404
    assert other.get("/api/candidates/applications").json() == []
    assert other.get("/api/candidates/resume/download").status_code == 404
