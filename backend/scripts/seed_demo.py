"""LOCAL DEMO DATA ONLY. Creates sample users, companies, jobs, resumes (real PDF/DOCX files) and applications.

    python -m scripts.seed_demo            # add demo data (skips if already seeded)
    python -m scripts.seed_demo --reset    # wipe all data first
    python -m scripts.seed_demo --screen   # also run the REAL AI screening for every job

No screening scores are ever inserted by this script: they are produced by the AI engine when you click
"Run AI screening" in the recruiter dashboard (or with --screen). Refuses to run when ENVIRONMENT=production.
"""
from __future__ import annotations

import argparse
import sys
import uuid
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from sqlalchemy import select, text

from app.core.config import get_settings
from app.core.security import hash_password
from app.database.session import SessionLocal, get_engine
from app.models import (Application, ApplicationEvent, CandidateProfile, Company, Job, RecruiterProfile, Resume, User)
from app.services import files

PASSWORD = "Demo@12345"
ADMIN = ("admin@demo.example.com", "Demo Admin", "Admin@12345")

RECRUITERS = [
    ("priya.nair@techcorp.example.com", "Priya Nair", "TechCorp Solutions", "Bengaluru", "Engineering Manager", "Software products and IT services"),
    ("rahul.mehta@dataworks.example.com", "Rahul Mehta", "DataWorks Analytics", "Pune", "Talent Lead", "Data and AI consulting"),
    ("sara.khan@cloudnine.example.com", "Sara Khan", "CloudNine Systems", "Hyderabad", "HR Business Partner", "Cloud and DevOps platforms"),
]

JOBS = [  # recruiter index, title, level, exp text, location, type, required, preferred, education, description
    (0, "Backend Engineer (Python)", "JUNIOR", "2-4 years", "Bengaluru", "FULL_TIME", ["Python", "FastAPI", "PostgreSQL", "Docker"], ["Git", "Redis", "AWS"], "B.Tech in Computer Science",
     "Design and build REST APIs and microservices with Python and FastAPI backed by PostgreSQL. You will containerise services with Docker and work with CI/CD pipelines."),
    (0, "Frontend Developer (React)", "MID", "3-5 years", "Remote", "REMOTE", ["React", "TypeScript", "HTML", "CSS"], ["Next.js", "Tailwind CSS", "Figma"], "Bachelor's degree in Computer Science or related field",
     "Build responsive, accessible interfaces with React and TypeScript. Work with designers to turn Figma designs into production-quality components."),
    (0, "Software Engineering Intern", "FRESHER", "Fresher", "Bengaluru", "INTERNSHIP", ["JavaScript", "Git"], ["React", "Node.js", "SQL"], "B.Tech / B.E. (Computer Science or IT)",
     "Entry-level internship for students building web applications with JavaScript. You will contribute to real features under a mentor."),
    (1, "Machine Learning Engineer", "MID", "3-5 years", "Pune", "FULL_TIME", ["Python", "Machine Learning", "Scikit-learn", "Pandas"], ["TensorFlow", "PyTorch", "NLP", "Docker"], "M.Tech or B.Tech in Computer Science / Data Science",
     "Develop and deploy machine learning models for customer analytics. Experience with Python, scikit-learn and data pipelines is essential."),
    (1, "Data Analyst", "JUNIOR", "1-3 years", "Pune", "FULL_TIME", ["SQL", "Excel", "Data Analysis", "Python"], ["Power BI", "Tableau"], "Bachelor's degree",
     "Analyse business data, build dashboards in Power BI and Tableau, and present insights to stakeholders. Strong SQL is required."),
    (1, "Generative AI Developer", "MID", "2-4 years", "Remote", "REMOTE", ["Python", "Generative AI", "NLP", "FastAPI"], ["PyTorch", "Docker", "AWS"], "B.Tech in Computer Science",
     "Build LLM-powered features: retrieval, prompt engineering and NLP pipelines served through FastAPI."),
    (2, "DevOps Engineer", "MID", "3-5 years", "Hyderabad", "FULL_TIME", ["Docker", "Kubernetes", "AWS", "CI/CD", "Linux"], ["Terraform", "Git", "Python"], "B.Tech in Computer Science or IT",
     "Own CI/CD pipelines and Kubernetes clusters on AWS. Automate infrastructure with Terraform and keep services reliable."),
    (2, "Full Stack Developer (Node + React)", "JUNIOR", "1-3 years", "Hyderabad", "FULL_TIME", ["JavaScript", "React", "Node.js", "MongoDB"], ["Express.js", "TypeScript", "Docker"], "B.Tech in Computer Science",
     "Deliver features end-to-end with React on the front and Node.js / Express with MongoDB on the back."),
]

CANDIDATES = [  # email, name, college, degree, year, location, skills, experience [(title, company, start, end)], projects [(name, description)], headline
    ("aarav.sharma@demo.example.com", "Aarav Sharma", "GLA University", "B.Tech", 2022, "Pune", ["Python", "FastAPI", "PostgreSQL", "Docker", "Git", "Redis", "SQL"],
     [("Backend Developer", "Acme Tech", "2022-07", None), ("Software Intern", "Foo Labs", "2021-06", "2021-08")],
     [("Inventory API", "REST service in FastAPI and PostgreSQL with JWT authentication"), ("Log Analyzer", "Python tool using pandas for data analysis")], "Backend developer"),
    ("meera.iyer@demo.example.com", "Meera Iyer", "NIT Trichy", "B.E.", 2019, "Bengaluru", ["JavaScript", "TypeScript", "React", "Next.js", "HTML", "CSS", "Tailwind CSS", "Figma"],
     [("Frontend Engineer", "PixelWorks", "2019-08", None)], [("Design System", "Component library in React and TypeScript documented in Storybook")], "Frontend engineer"),
    ("rohan.gupta@demo.example.com", "Rohan Gupta", "GLA University", "B.Tech", 2026, "Mathura", ["Java", "Python", "SQL", "JavaScript", "React", "Node.js", "MongoDB", "Git"],
     [], [("Shopper E-commerce", "Full stack shop built with React, Node.js and MongoDB"), ("Chat App", "Real-time chat using JavaScript and Firebase")], "Final-year CS student"),
    ("ananya.das@demo.example.com", "Ananya Das", "IIT Kharagpur", "M.Tech", 2020, "Pune", ["Python", "Machine Learning", "Scikit-learn", "Pandas", "NumPy", "TensorFlow", "NLP", "SQL"],
     [("ML Engineer", "Insight AI", "2020-07", None)], [("Churn Prediction", "Machine learning model with scikit-learn and pandas"), ("Resume NLP", "NLP pipeline for entity extraction")], "ML engineer"),
    ("vikram.singh@demo.example.com", "Vikram Singh", "VIT Vellore", "B.Tech", 2018, "Hyderabad", ["Docker", "Kubernetes", "AWS", "CI/CD", "Linux", "Terraform", "Git", "Python", "Bash"],
     [("DevOps Engineer", "CloudOps Inc", "2018-07", None)], [("K8s Platform", "Kubernetes cluster on AWS provisioned with Terraform")], "DevOps engineer"),
    ("neha.verma@demo.example.com", "Neha Verma", "Delhi University", "B.Sc", 2023, "Delhi", ["SQL", "Excel", "Power BI", "Tableau", "Data Analysis", "Python"],
     [("Data Analyst Intern", "Retail Co", "2023-01", "2023-06")], [("Sales Dashboard", "Power BI dashboard analysing sales data")], "Aspiring data analyst"),
]

APPLY_PLAN = {  # candidate index -> job indices
    0: [0, 5, 6], 1: [1, 2, 7], 2: [2, 7, 0], 3: [3, 5, 4], 4: [6, 0], 5: [4, 3],
}


def resume_text(c) -> str:
    email, name, college, degree, year, loc, skills, exp, projects, headline = c
    lines = [name, f"{email} | {loc}", "", "SUMMARY", f"{headline} with hands-on experience in {', '.join(skills[:3])}.", "", "SKILLS", ", ".join(skills), ""]
    if exp:
        lines.append("EXPERIENCE")
        for title, company, start, end in exp:
            y, m = start.split("-")
            e = "Present" if not end else datetime(int(end[:4]), int(end[5:]), 1).strftime("%b %Y")
            lines += [f"{title}, {company}   {datetime(int(y), int(m), 1).strftime('%b %Y')} - {e}", f"- Worked on {', '.join(skills[:3])} in production systems"]
        lines.append("")
    lines.append("PROJECTS")
    for n, d in projects:
        lines += [n, f"- {d}"]
    lines += ["", "EDUCATION", f"{degree} in Computer Science, {college}, {year}"]
    return "\n".join(lines)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--reset", action="store_true")
    ap.add_argument("--screen", action="store_true")
    args = ap.parse_args()
    if get_settings().is_production:
        print("Refusing to seed demo data in production.", file=sys.stderr)
        return 2
    if args.reset:
        with get_engine().begin() as c:
            c.execute(text("TRUNCATE users, companies, contact_messages RESTART IDENTITY CASCADE"))
        for sub in ("resumes", "media"):
            for f in (get_settings().upload_path / sub).glob("*"):
                f.unlink()
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "ai-engine" / "tests"))
    from make_fixtures import make_docx, make_pdf  # real PDF/DOCX generators shared with the AI-engine tests

    with SessionLocal() as db:
        if db.scalar(select(User.id).where(User.email == ADMIN[0])):
            print("Demo data already present (use --reset to recreate).")
            return 0
        db.add(User(full_name=ADMIN[1], email=ADMIN[0], hashed_password=hash_password(ADMIN[2]), role="ADMIN"))
        pw = hash_password(PASSWORD)
        recs: list[RecruiterProfile] = []
        for email, name, company, loc, desig, industry in RECRUITERS:
            u = User(full_name=name, email=email, hashed_password=pw, role="RECRUITER", is_active=True)
            co = Company(company_name=company, location=loc, industry=industry, size="51-200", website=f"https://{company.split()[0].lower()}.example.com",
                         description=f"{company} builds {industry.lower()} for customers across India.")
            db.add_all([u, co]); db.flush()
            rp = RecruiterProfile(user_id=u.id, company_id=co.id, designation=desig)
            db.add(rp); db.flush(); recs.append(rp)
        jobs: list[Job] = []
        for i, (ri, title, lvl, exp, loc, et, req, pref, edu, desc) in enumerate(JOBS):
            j = Job(recruiter_id=recs[ri].id, company_id=recs[ri].company_id, title=title, description=desc, required_skills=req, preferred_skills=pref,
                    experience_level=lvl, experience_required=exp, education_requirements=edu, location=loc, employment_type=et,
                    salary_min=300000 if lvl == "FRESHER" else 600000 + 200000 * i % 800000, salary_max=600000 if lvl == "FRESHER" else 1400000 + 100000 * i,
                    openings=1 + i % 3, application_deadline=date.today() + timedelta(days=45 + 5 * i))
            db.add(j); jobs.append(j)
        db.flush()
        tmp = Path(get_settings().upload_path) / "resumes"
        for ci, c in enumerate(CANDIDATES):
            email, name, college, degree, year, loc, skills, exp, projects, headline = c
            u = User(full_name=name, email=email, hashed_password=pw, role="CANDIDATE")
            db.add(u); db.flush()
            profile = CandidateProfile(
                user_id=u.id, location=loc, headline=headline, college=college, degree=degree, graduation_year=year, skills=skills,
                phone=f"+91 98{ci}00 1{ci}234",
                education=[{"id": f"ed{ci}", "degree": degree, "institution": college, "fieldOfStudy": "Computer Science", "graduationYear": year}],
                experience=[{"id": f"ex{ci}{k}", "title": t, "company": co, "startDate": s, "endDate": e, "current": e is None, "description": ""} for k, (t, co, s, e) in enumerate(exp)],
                projects=[{"id": f"pr{ci}{k}", "name": n, "description": d, "techStack": skills[:2]} for k, (n, d) in enumerate(projects)])
            db.add(profile); db.flush()
            # a real resume file, generated from the profile (alternating PDF / DOCX)
            stored_ext = ".pdf" if ci % 2 == 0 else ".docx"
            stored = f"{uuid.uuid4().hex}{stored_ext}"
            path = tmp / stored
            (make_pdf if stored_ext == ".pdf" else make_docx)(path, resume_text(c))
            r = Resume(candidate_id=profile.id, original_filename=f"{name.replace(' ', '_')}_Resume{stored_ext}", stored_filename=stored, file_path=str(path),
                       file_type=files.RESUME_TYPES[stored_ext], file_size=path.stat().st_size, parse_status="UPLOADED")
            db.add(r); db.flush()
            from app.integrations import ai_engine
            try:
                r.parsed_data, r.parse_status = ai_engine.parse_resume_summary(str(path)), "PARSED"
            except Exception as exc:
                r.parse_status, r.parse_error = "FAILED", str(exc)[:400]
            for k, ji in enumerate(APPLY_PLAN[ci]):
                when = datetime.now(timezone.utc) - timedelta(days=1 + ci + k)
                a = Application(candidate_id=profile.id, job_id=jobs[ji].id, resume_id=r.id, applied_at=when)
                a.events.append(ApplicationEvent(status="APPLIED", note="Application submitted", created_at=when))
                db.add(a)
        jobs[4].is_flagged, jobs[4].flag_reason = True, "Demo: reported as misleading salary range"
        db.commit()
    print("Demo data created.\n"
          f"  Admin:      {ADMIN[0]} / {ADMIN[2]}\n  Recruiters: priya.nair@techcorp.example.com, rahul.mehta@dataworks.example.com, sara.khan@cloudnine.example.com  / {PASSWORD}\n"
          f"  Candidates: aarav.sharma@demo.example.com, meera.iyer@demo.example.com, rohan.gupta@demo.example.com, ananya.das@demo.example.com, vikram.singh@demo.example.com, neha.verma@demo.example.com  / {PASSWORD}")
    if args.screen:
        from app.models import ScreeningResult, ScreeningRun
        from app.services.screening_service import run_screening
        with SessionLocal() as db:
            for job in db.scalars(select(Job)).all():
                apps = db.scalars(select(Application).where(Application.job_id == job.id)).all()
                if not apps:
                    continue
                run = ScreeningRun(job_id=job.id, status="QUEUED", total=len(apps)); db.add(run)
                for a in apps:
                    db.add(ScreeningResult(candidate_id=a.candidate_id, job_id=job.id, application_id=a.id, screening_status="PENDING"))
                db.commit()
                run_screening(run.id)
        print("Real AI screening executed for all jobs.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
