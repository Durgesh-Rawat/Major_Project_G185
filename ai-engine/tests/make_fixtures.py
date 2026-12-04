"""Generates real PDF and DOCX resumes used by the tests (and by the demo seed script)."""
from __future__ import annotations

from pathlib import Path

BACKEND_RESUME = """Aarav Sharma
aarav.sharma@example.com | +91 98765 43210 | Pune, India

SUMMARY
Backend developer with 3 years of experience building REST APIs.

SKILLS
Python, FastAPI, PostgreSQL, Docker, Git, REST APIs, SQL, Redis

EXPERIENCE
Backend Developer, Acme Tech            Jan 2021 - Dec 2023
- Built FastAPI microservices backed by PostgreSQL and Redis caching
- Containerised services with Docker and automated CI/CD pipelines
Software Intern, Foo Labs               Jun 2020 - Aug 2020
- Wrote Python scripts for data cleaning

PROJECTS
Inventory API
- REST service in FastAPI and PostgreSQL with JWT authentication
Log Analyzer
- Python tool using pandas for data analysis

EDUCATION
B.Tech in Computer Science, GLA University, 2020

CERTIFICATIONS
- AWS Cloud Practitioner
"""

FRONTEND_RESUME = """Meera Iyer
meera@example.com | Bengaluru

SKILLS
JavaScript, TypeScript, React, Next.js, HTML, CSS, Tailwind CSS, Figma

EXPERIENCE
Frontend Engineer, PixelWorks          Mar 2019 - Present
- Built dashboards in React and Next.js with TypeScript
- Designed UI in Figma and styled with Tailwind CSS

EDUCATION
B.E. in Information Technology, 2018
"""

FRESHER_RESUME = """Rohan Gupta
rohan@example.com

EDUCATION
B.Tech in Computer Science, 2026

SKILLS
Java, Python, SQL, React, Git

PROJECTS
Shopper E-commerce
- Full stack shop built with React, Node.js and MongoDB
Chat App
- Real-time chat using JavaScript and Firebase
"""


def make_pdf(path: Path, text: str) -> Path:
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen import canvas

    c = canvas.Canvas(str(path), pagesize=A4)
    y = 800
    for line in text.split("\n"):
        if y < 60:
            c.showPage()
            y = 800
        c.setFont("Helvetica-Bold" if line.isupper() and line.strip() else "Helvetica", 10)
        c.drawString(50, y, line[:110])
        y -= 14
    c.save()
    return path


def make_docx(path: Path, text: str) -> Path:
    import docx

    d = docx.Document()
    for line in text.split("\n"):
        p = d.add_paragraph(line)
        if line.isupper() and line.strip():
            for r in p.runs:
                r.bold = True
    d.save(str(path))
    return path


def build_all(folder: Path) -> dict[str, Path]:
    folder.mkdir(parents=True, exist_ok=True)
    return {
        "backend_pdf": make_pdf(folder / "backend_dev.pdf", BACKEND_RESUME),
        "backend_docx": make_docx(folder / "backend_dev.docx", BACKEND_RESUME),
        "frontend_pdf": make_pdf(folder / "frontend_dev.pdf", FRONTEND_RESUME),
        "fresher_docx": make_docx(folder / "fresher.docx", FRESHER_RESUME),
    }


if __name__ == "__main__":
    out = Path(__file__).parent / "fixtures"
    for k, v in build_all(out).items():
        print(k, v)
