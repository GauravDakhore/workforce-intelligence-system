import re
from PyPDF2 import PdfReader

# ─────────────────────────────────────────────
# EXPANDED SKILLS DATABASE  (100 + skills)
# ─────────────────────────────────────────────
SKILLS_DB = {
    # Programming Languages
    "python", "java", "javascript", "typescript", "c++", "c#", "golang", "rust",
    "kotlin", "swift", "r", "scala", "perl", "php", "ruby", "matlab",

    # Web / Frontend
    "react", "angular", "vue", "nextjs", "html", "css", "tailwind",
    "bootstrap", "jquery", "webpack", "graphql", "rest api",

    # Backend / Frameworks
    "nodejs", "django", "flask", "fastapi", "spring boot", "express",
    "laravel", "rails", "asp.net",

    # Data / ML / AI
    "machine learning", "deep learning", "nlp", "computer vision",
    "tensorflow", "pytorch", "keras", "scikit-learn", "xgboost",
    "lightgbm", "huggingface", "langchain", "llm", "generative ai",
    "reinforcement learning", "data science", "data analysis",
    "feature engineering", "model deployment", "mlops",

    # Data Engineering / BI
    "sql", "mysql", "postgresql", "mongodb", "redis", "elasticsearch",
    "hadoop", "spark", "kafka", "airflow", "dbt", "snowflake",
    "bigquery", "pandas", "numpy", "scipy", "power bi", "tableau",
    "excel", "looker",

    # Cloud / DevOps
    "aws", "azure", "gcp", "docker", "kubernetes", "terraform",
    "ansible", "jenkins", "github actions", "ci/cd", "linux",
    "bash", "git", "devops", "sre",

    # Cybersecurity
    "cybersecurity", "penetration testing", "ethical hacking",
    "network security", "siem", "soc",

    # Soft / Management
    "agile", "scrum", "project management", "product management",
    "communication", "leadership", "problem solving",

    # Emerging
    "blockchain", "web3", "solidity", "ar/vr", "iot", "robotics",
    "quantum computing", "edge computing",
}

# Category mapping for display
SKILL_CATEGORIES = {
    "Programming Languages": [
        "python", "java", "javascript", "typescript", "c++", "c#", "golang",
        "rust", "kotlin", "swift", "r", "scala", "perl", "php", "ruby", "matlab",
    ],
    "Web & Frontend": [
        "react", "angular", "vue", "nextjs", "html", "css", "tailwind",
        "bootstrap", "jquery", "webpack", "graphql", "rest api",
    ],
    "Backend & Frameworks": [
        "nodejs", "django", "flask", "fastapi", "spring boot", "express",
        "laravel", "rails", "asp.net",
    ],
    "AI / ML / Data Science": [
        "machine learning", "deep learning", "nlp", "computer vision",
        "tensorflow", "pytorch", "keras", "scikit-learn", "xgboost",
        "lightgbm", "huggingface", "langchain", "llm", "generative ai",
        "reinforcement learning", "data science", "data analysis",
        "feature engineering", "model deployment", "mlops",
    ],
    "Data Engineering & BI": [
        "sql", "mysql", "postgresql", "mongodb", "redis", "elasticsearch",
        "hadoop", "spark", "kafka", "airflow", "dbt", "snowflake",
        "bigquery", "pandas", "numpy", "scipy", "power bi", "tableau",
        "excel", "looker",
    ],
    "Cloud & DevOps": [
        "aws", "azure", "gcp", "docker", "kubernetes", "terraform",
        "ansible", "jenkins", "github actions", "ci/cd", "linux",
        "bash", "git", "devops", "sre",
    ],
    "Cybersecurity": [
        "cybersecurity", "penetration testing", "ethical hacking",
        "network security", "siem", "soc",
    ],
    "Soft Skills & Management": [
        "agile", "scrum", "project management", "product management",
        "communication", "leadership", "problem solving",
    ],
    "Emerging Tech": [
        "blockchain", "web3", "solidity", "ar/vr", "iot", "robotics",
        "quantum computing", "edge computing",
    ],
}


def extract_text_from_pdf(pdf_file) -> str:
    """Extract and return lowercased text from all pages of a PDF."""
    text = ""
    reader = PdfReader(pdf_file)
    for page in reader.pages:
        extracted = page.extract_text()
        if extracted:
            text += extracted + "\n"
    return text.lower()


def extract_skills(text: str) -> list[str]:
    """Return sorted list of detected skills from text."""
    found = []
    for skill in SKILLS_DB:
        pattern = r'\b' + re.escape(skill) + r'\b'
        if re.search(pattern, text, re.IGNORECASE):
            found.append(skill)
    return sorted(set(found))


def categorize_skills(skills: list[str]) -> dict[str, list[str]]:
    """Group a list of skills by category."""
    result = {cat: [] for cat in SKILL_CATEGORIES}
    uncategorized = []
    for skill in skills:
        placed = False
        for cat, cat_skills in SKILL_CATEGORIES.items():
            if skill in cat_skills:
                result[cat].append(skill)
                placed = True
                break
        if not placed:
            uncategorized.append(skill)
    if uncategorized:
        result["Other"] = uncategorized
    # Remove empty categories
    return {k: v for k, v in result.items() if v}
