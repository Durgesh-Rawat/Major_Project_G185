"""Configurable skill taxonomy.

Each entry: canonical name -> {category, aliases, [case_sensitive], [not_followed_by]}.
Extend at runtime with `Taxonomy.extend({...})` or a JSON file (see README) – no code change needed.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

BUILTIN: dict[str, dict[str, Any]] = {
    # --- programming
    "Python": {"category": "Programming", "aliases": ["python", "python3", "python 3"]},
    "Java": {"category": "Programming", "aliases": ["java", "core java", "java se", "java 8", "java 11", "java 17"]},
    "C": {"category": "Programming", "aliases": ["C", "C language", "c programming"], "case_sensitive": ["C"]},
    "C++": {"category": "Programming", "aliases": ["c++", "cpp", "c plus plus"]},
    "C#": {"category": "Programming", "aliases": ["c#", "c sharp", "csharp"]},
    "JavaScript": {"category": "Programming", "aliases": ["javascript", "java script", "es6", "ecmascript"]},
    "TypeScript": {"category": "Programming", "aliases": ["typescript", "type script"]},
    "Go": {"category": "Programming", "aliases": ["golang", "Go"], "case_sensitive": ["Go"], "match_name": False, "not_followed_by": [r"\s+(?:to|for|the|with|ahead|live|through)\b"]},
    "Rust": {"category": "Programming", "aliases": ["rust lang", "rustlang"]},
    "Kotlin": {"category": "Programming", "aliases": ["kotlin"]},
    "PHP": {"category": "Programming", "aliases": ["php"]},
    "SQL": {"category": "Database", "aliases": ["sql", "t-sql", "pl/sql", "plsql"]},
    "Bash": {"category": "Programming", "aliases": ["bash", "shell scripting", "shell script"]},
    # --- frontend
    "HTML": {"category": "Frontend", "aliases": ["html", "html5"]},
    "CSS": {"category": "Frontend", "aliases": ["css", "css3"]},
    "React": {"category": "Frontend", "aliases": ["react", "react.js", "reactjs", "react js"], "not_followed_by": [r"\s+native"]},
    "React Native": {"category": "Frontend", "aliases": ["react native"]},
    "Next.js": {"category": "Frontend", "aliases": ["next.js", "nextjs", "next js"]},
    "Angular": {"category": "Frontend", "aliases": ["angular", "angularjs", "angular.js"]},
    "Vue.js": {"category": "Frontend", "aliases": ["vue", "vue.js", "vuejs"]},
    "Tailwind CSS": {"category": "Frontend", "aliases": ["tailwind", "tailwind css", "tailwindcss"]},
    "Redux": {"category": "Frontend", "aliases": ["redux", "redux toolkit"]},
    "Bootstrap": {"category": "Frontend", "aliases": ["bootstrap"]},
    # --- backend
    "Node.js": {"category": "Backend", "aliases": ["node.js", "nodejs", "node js"]},
    "Express.js": {"category": "Backend", "aliases": ["Express", "express.js", "expressjs", "express js"], "case_sensitive": ["Express"], "not_followed_by": [r"\s+(?:interest|delivery|mail|shipping|service|courier)\b"]},
    "FastAPI": {"category": "Backend", "aliases": ["fastapi", "fast api"]},
    "Django": {"category": "Backend", "aliases": ["django", "django rest framework", "drf"]},
    "Flask": {"category": "Backend", "aliases": ["flask"]},
    "Spring Boot": {"category": "Backend", "aliases": ["spring boot", "springboot", "spring framework"]},
    ".NET": {"category": "Backend", "aliases": [".net", "dotnet", "asp.net", ".net core"]},
    "REST APIs": {"category": "Backend", "aliases": ["rest api", "rest apis", "restful api", "restful apis", "restful", "REST"], "case_sensitive": ["REST"]},
    "GraphQL": {"category": "Backend", "aliases": ["graphql"]},
    "Microservices": {"category": "Backend", "aliases": ["microservices", "microservice"]},
    # --- database
    "PostgreSQL": {"category": "Database", "aliases": ["postgresql", "postgres", "psql"]},
    "MySQL": {"category": "Database", "aliases": ["mysql"]},
    "MongoDB": {"category": "Database", "aliases": ["mongodb", "mongo db", "mongo"]},
    "Redis": {"category": "Database", "aliases": ["redis"]},
    "SQLite": {"category": "Database", "aliases": ["sqlite"]},
    "Firebase": {"category": "Database", "aliases": ["firebase", "firestore"]},
    "Elasticsearch": {"category": "Database", "aliases": ["elasticsearch", "elastic search"]},
    # --- cloud / devops
    "AWS": {"category": "Cloud & DevOps", "aliases": ["aws", "amazon web services", "EC2", "S3"], "case_sensitive": ["S3", "EC2"]},
    "Azure": {"category": "Cloud & DevOps", "aliases": ["azure", "microsoft azure"]},
    "GCP": {"category": "Cloud & DevOps", "aliases": ["gcp", "google cloud", "google cloud platform"]},
    "Docker": {"category": "Cloud & DevOps", "aliases": ["docker", "dockerfile", "docker compose", "docker-compose"]},
    "Kubernetes": {"category": "Cloud & DevOps", "aliases": ["kubernetes", "k8s"]},
    "Git": {"category": "Cloud & DevOps", "aliases": ["git", "git version control"]},
    "GitHub": {"category": "Cloud & DevOps", "aliases": ["github", "github actions"]},
    "CI/CD": {"category": "Cloud & DevOps", "aliases": ["ci/cd", "ci cd", "cicd", "continuous integration", "continuous delivery", "continuous deployment", "jenkins"]},
    "Linux": {"category": "Cloud & DevOps", "aliases": ["linux", "ubuntu"]},
    "Terraform": {"category": "Cloud & DevOps", "aliases": ["terraform"]},
    # --- AI / data
    "Machine Learning": {"category": "AI & Data", "aliases": ["machine learning", "ML"], "case_sensitive": ["ML"]},
    "Deep Learning": {"category": "AI & Data", "aliases": ["deep learning", "neural networks", "neural network", "CNN", "RNN", "LSTM"], "case_sensitive": ["CNN", "RNN", "LSTM"]},
    "NLP": {"category": "AI & Data", "aliases": ["nlp", "natural language processing"]},
    "Computer Vision": {"category": "AI & Data", "aliases": ["computer vision", "opencv"]},
    "Generative AI": {"category": "AI & Data", "aliases": ["generative ai", "gen ai", "genai", "llm", "llms", "large language models", "large language model", "langchain"]},
    "TensorFlow": {"category": "AI & Data", "aliases": ["tensorflow", "tensor flow", "keras"]},
    "PyTorch": {"category": "AI & Data", "aliases": ["pytorch", "py torch"]},
    "Scikit-learn": {"category": "AI & Data", "aliases": ["scikit-learn", "scikit learn", "sklearn"]},
    "Pandas": {"category": "AI & Data", "aliases": ["pandas"]},
    "NumPy": {"category": "AI & Data", "aliases": ["numpy"]},
    "Data Analysis": {"category": "AI & Data", "aliases": ["data analysis", "data analytics", "exploratory data analysis", "EDA", "data analyst"], "case_sensitive": ["EDA"]},
    "Power BI": {"category": "AI & Data", "aliases": ["power bi", "powerbi"]},
    "Tableau": {"category": "AI & Data", "aliases": ["tableau"]},
    "Excel": {"category": "AI & Data", "aliases": ["excel", "ms excel", "microsoft excel"]},
    # --- design / testing / process
    "Figma": {"category": "Design", "aliases": ["figma"]},
    "UI/UX Design": {"category": "Design", "aliases": ["ui/ux", "ux design", "ui design", "user experience", "user interface design"]},
    "Software Testing": {"category": "Testing", "aliases": ["unit testing", "software testing", "test automation", "pytest", "jest", "selenium", "junit"]},
    "Agile": {"category": "Process", "aliases": ["agile", "scrum", "kanban"]},
    "Data Structures & Algorithms": {"category": "Computer Science", "aliases": ["data structures", "DSA", "algorithms", "data structures and algorithms", "data structures & algorithms"], "case_sensitive": ["DSA"]},
    "Object-Oriented Programming": {"category": "Computer Science", "aliases": ["OOP", "OOPs", "OOPS", "object oriented programming", "object-oriented programming", "object oriented design"], "case_sensitive": ["OOP", "OOPs", "OOPS"]},
    "Operating Systems": {"category": "Computer Science", "aliases": ["operating systems", "operating system", "os concepts"]},
    "Computer Networks": {"category": "Computer Science", "aliases": ["computer networks", "computer networking"]},
    "DBMS": {"category": "Database", "aliases": ["DBMS", "database management systems", "database management system", "RDBMS"], "case_sensitive": ["DBMS", "RDBMS"]},
    "Cybersecurity": {"category": "Security", "aliases": ["cybersecurity", "cyber security", "information security", "penetration testing"]},
}


class Taxonomy:
    def __init__(self, entries: dict[str, dict[str, Any]] | None = None):
        self.entries: dict[str, dict[str, Any]] = {}
        self._alias_map: dict[str, str] = {}
        self.extend(entries if entries is not None else BUILTIN)

    def extend(self, entries: dict[str, dict[str, Any]]) -> None:
        for name, spec in entries.items():
            spec = dict(spec)
            spec.setdefault("category", "Custom")
            spec.setdefault("aliases", [])
            if spec.get("match_name", True) and name.lower() not in [a.lower() for a in spec["aliases"]]:
                spec["aliases"] = [name, *spec["aliases"]]
            existing = self.entries.get(name)
            if existing:  # merge aliases when extending an existing skill
                spec["aliases"] = list(dict.fromkeys([*existing["aliases"], *spec["aliases"]]))
                spec["case_sensitive"] = list(dict.fromkeys([*existing.get("case_sensitive", []), *spec.get("case_sensitive", [])]))
            self.entries[name] = spec
        self._alias_map = {}
        for canon, spec in self.entries.items():
            for a in spec["aliases"]:
                self._alias_map.setdefault(a.lower(), canon)

    def load_file(self, path: str | Path) -> None:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        self.extend(data)

    def normalize(self, name: str) -> str:
        """Map a user-typed skill ('reactjs', 'Postgres') to its canonical form; unknown names are kept (trimmed)."""
        key = " ".join((name or "").split()).lower()
        return self._alias_map.get(key, " ".join((name or "").split()))

    def category(self, canonical: str) -> str | None:
        return self.entries.get(canonical, {}).get("category")

    def __contains__(self, name: str) -> bool:
        return name in self.entries


_default: Taxonomy | None = None


def default_taxonomy() -> Taxonomy:
    global _default
    if _default is None:
        _default = Taxonomy()
    return _default
