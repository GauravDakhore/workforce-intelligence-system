import pandas as pd
import numpy as np
from modules.resume_parser import SKILLS_DB, SKILL_CATEGORIES


# ── Priority tiers ──────────────────────────────────────────────────────────
PRIORITY_SKILLS = {
    "🔥 Hot & Urgent": [
        "generative ai", "llm", "langchain", "mlops", "kubernetes",
        "terraform", "golang", "rust", "huggingface",
    ],
    "📈 High Growth": [
        "machine learning", "deep learning", "pytorch", "tensorflow",
        "spark", "kafka", "aws", "azure", "gcp", "fastapi",
        "typescript", "nextjs", "docker",
    ],
    "✅ Core Essentials": [
        "python", "sql", "git", "linux", "react", "javascript",
        "nodejs", "django", "flask", "pandas", "numpy",
    ],
}

LEARNING_RESOURCES = {
    "python":        ("Python – Real Python",        "https://realpython.com/"),
    "machine learning": ("ML – Coursera Andrew Ng",  "https://www.coursera.org/learn/machine-learning"),
    "deep learning": ("DL Specialisation – Coursera", "https://www.coursera.org/specializations/deep-learning"),
    "tensorflow":    ("TF – official tutorials",      "https://www.tensorflow.org/tutorials"),
    "pytorch":       ("PyTorch – official tutorials", "https://pytorch.org/tutorials/"),
    "sql":           ("SQL – SQLZoo",                 "https://sqlzoo.net/"),
    "aws":           ("AWS – Skill Builder",          "https://skillbuilder.aws/"),
    "docker":        ("Docker – Play with Docker",    "https://labs.play-with-docker.com/"),
    "kubernetes":    ("K8s – KubeAcademy",            "https://kube.academy/"),
    "react":         ("React – react.dev",            "https://react.dev/learn"),
    "generative ai": ("GenAI – Google Cloud Skills",  "https://cloudskillsboost.google/paths/118"),
    "langchain":     ("LangChain – docs",             "https://python.langchain.com/docs/"),
    "llm":           ("LLM – HuggingFace course",     "https://huggingface.co/learn"),
    "spark":         ("Spark – Apache Docs",          "https://spark.apache.org/docs/latest/"),
    "golang":        ("Go – A Tour of Go",            "https://go.dev/tour/"),
}

DEFAULT_RESOURCE = ("Search on Coursera", "https://www.coursera.org/search?query=")


def analyse_skill_gap(
    resume_skills: list[str],
    market_top_skills: pd.Series,
) -> dict:
    """
    Compare resume skills against market demand.
    Returns a dict with:
      - missing_skills : list[str]
      - weak_skills    : list[str]   (present but low in market ranking)
      - strong_skills  : list[str]   (present & high demand)
      - recommendations: list[dict]
      - radar_data     : pd.DataFrame
    """
    resume_set = set(resume_skills)
    market_list = list(market_top_skills.index)
    market_set  = set(market_list)

    top_10  = set(market_list[:10])
    top_20  = set(market_list[:20])

    strong_skills  = sorted(resume_set & top_10)
    weak_skills    = sorted(resume_set & (top_20 - top_10))
    missing_skills = sorted((market_set - resume_set) & top_20)

    # Build recommendations
    recommendations = []
    for skill in missing_skills + weak_skills:
        priority = "normal"
        for tier_name, tier_skills in PRIORITY_SKILLS.items():
            if skill in tier_skills:
                priority = tier_name
                break
        link_text, link_url = LEARNING_RESOURCES.get(skill, DEFAULT_RESOURCE)
        recommendations.append({
            "skill":     skill,
            "priority":  priority,
            "resource":  link_text,
            "url":       link_url,
            "in_resume": skill in resume_set,
        })

    # Radar chart data: user score vs market score
    radar_skills = sorted(market_list[:12])
    max_market   = market_top_skills.max() or 1
    radar_rows   = []
    for s in radar_skills:
        radar_rows.append({
            "Skill":        s.title(),
            "You":          100 if s in resume_set else 0,
            "Market Demand": int(market_top_skills.get(s, 0) / max_market * 100),
        })
    radar_df = pd.DataFrame(radar_rows)

    return {
        "strong_skills":   strong_skills,
        "weak_skills":     weak_skills,
        "missing_skills":  missing_skills,
        "recommendations": recommendations,
        "radar_data":      radar_df,
    }
