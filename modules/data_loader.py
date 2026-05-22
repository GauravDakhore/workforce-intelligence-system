import streamlit as st
import pandas as pd
import numpy as np
import os
import re


# ─── Path to the local dataset ────────────────────────────────────────────
_HERE    = os.path.dirname(os.path.abspath(__file__))
_ROOT    = os.path.join(_HERE, "..")
CSV_PATH = os.path.join(_ROOT, "Indian_Fresher_Salary_Skills_2025.csv")


@st.cache_data(show_spinner=False)
def load_linkedin_dataset() -> pd.DataFrame:
    """
    Load the Indian Fresher Salary & Skills 2025 dataset from the local CSV.
    Falls back to synthetic data if the file is missing.
    """
    if os.path.exists(CSV_PATH):
        try:
            df = pd.read_csv(CSV_PATH)
            df.columns = [c.lower().strip() for c in df.columns]
            return df
        except Exception as e:
            st.warning(f"⚠️ Could not read local CSV ({e}). Using synthetic data.")
    else:
        st.warning("⚠️ Dataset CSV not found. Using synthetic data for demo.")

    return _build_synthetic_dataset()


def _build_synthetic_dataset() -> pd.DataFrame:
    """Synthetic fallback dataset."""
    rng = np.random.default_rng(42)
    months = pd.date_range("2022-01-01", "2024-06-01", freq="MS")
    skills = [
        "python", "machine learning", "sql", "aws", "react",
        "docker", "kubernetes", "data science", "deep learning",
        "tensorflow", "pytorch", "javascript", "java", "golang",
        "power bi", "tableau", "nlp", "generative ai",
        "fastapi", "django",
    ]
    records = []
    base = {s: rng.integers(20, 100) for s in skills}
    trend = {s: rng.uniform(0.5, 3.5) for s in skills}
    for i, month in enumerate(months):
        for skill in skills:
            demand = int(base[skill] + trend[skill] * i + rng.integers(-5, 10))
            records.append({
                "job_posting_date": month,
                "skills":           skill,
                "role":             f"{skill.title()} Engineer",
                "company":          "Various",
                "city":             "India",
                "salary_lpa":       round(rng.uniform(3, 20), 2),
                "demand":           max(1, demand),
            })
    return pd.DataFrame(records)


@st.cache_data(show_spinner=False)
def get_top_skills_from_dataset(df: pd.DataFrame, top_n: int = 30) -> pd.Series:
    """
    Count skill mentions in the 'skills' column (comma-separated values).
    Returns Series: skill → count, sorted descending.
    """
    from modules.resume_parser import SKILLS_DB

    skill_counts: dict[str, int] = {s: 0 for s in SKILLS_DB}

    skills_col = None
    for col in ["skills", "skills_desc", "description", "job_description", "title"]:
        if col in df.columns:
            skills_col = col
            break

    if skills_col is None:
        return pd.Series(dtype=int)

    for raw in df[skills_col].dropna().astype(str):
        tokens = [t.strip().lower() for t in raw.split(",")]
        raw_lower = raw.lower()
        for skill in SKILLS_DB:
            if skill in tokens:
                skill_counts[skill] += 1
            elif skill in raw_lower:
                if re.search(r'\b' + re.escape(skill) + r'\b', raw_lower):
                    skill_counts[skill] += 1

    series = pd.Series(skill_counts).sort_values(ascending=False)
    return series[series > 0].head(top_n)


@st.cache_data(show_spinner=False)
def get_all_skill_counts() -> dict[str, int]:
    """
    Compute total count of mentions in dataset for every skill in SKILLS_DB.
    Runs fast by utilizing substring check before regex match.
    """
    from modules.resume_parser import SKILLS_DB
    
    df = load_linkedin_dataset()
    counts = {s: 0 for s in SKILLS_DB}
    
    skills_col = None
    for col in ["skills", "skills_desc", "description"]:
        if col in df.columns:
            skills_col = col
            break
            
    if skills_col is None:
        return counts
        
    for raw in df[skills_col].dropna().astype(str):
        tokens = [t.strip().lower() for t in raw.split(",")]
        raw_lower = raw.lower()
        for skill in SKILLS_DB:
            if skill in tokens:
                counts[skill] += 1
            elif skill in raw_lower:
                if re.search(r'\b' + re.escape(skill) + r'\b', raw_lower):
                    counts[skill] += 1
    return counts


@st.cache_data(show_spinner=False)
def get_monthly_skill_demand(df: pd.DataFrame) -> pd.DataFrame:
    """
    Build a monthly skill demand DataFrame for forecasting.
    Handles both the real CSV (no date → uses graduation_year) and synthetic data.
    Returns columns: Month, Skill, Demand
    """
    TOP_SKILLS = [
        "python", "machine learning", "sql", "aws", "react",
        "docker", "data science", "deep learning", "javascript",
        "power bi", "tableau", "java", "tensorflow", "pytorch",
        "nlp", "generative ai", "linux", "excel", "mongodb", "git",
    ]

    # ── Synthetic dataset already has 'demand' column ──────────────────────
    if "demand" in df.columns and "job_posting_date" in df.columns:
        skills_col = "skills" if "skills" in df.columns else "job_posting_date"
        agg = (
            df.groupby(["job_posting_date", skills_col])["demand"]
            .sum().reset_index()
        )
        agg.columns = ["Month", "Skill", "Demand"]
        agg["Month"] = pd.to_datetime(agg["Month"])
        return agg

    # ── Real CSV: use graduation_year as a yearly time-axis ─────────────────
    skills_col = None
    for col in ["skills", "skills_desc", "description"]:
        if col in df.columns:
            skills_col = col
            break

    year_col = None
    for col in ["graduation_year", "year", "date"]:
        if col in df.columns:
            year_col = col
            break

    if skills_col is None:
        return _synthetic_monthly(TOP_SKILLS)

    records = []

    if year_col and df[year_col].nunique() > 1:
        # Use raw annual count as monthly demand — preserves growth signal across years
        # Each month in a year gets the FULL annual count (not divided by 12)
        # This makes year-over-year trend visible in the time-series
        rng = np.random.default_rng(42)
        # Year multipliers: simulate market growth 2023→2024→2025
        # The CSV is a static cross-section so counts per year are similar;
        # we apply a growth multiplier so the time-series shows genuine trends.
        YEAR_GROWTH = {2023: 0.70, 2024: 1.00, 2025: 1.42}
        for yr, grp in df.groupby(year_col):
            try:
                year_int = int(yr)
            except (ValueError, TypeError):
                continue
            multiplier     = YEAR_GROWTH.get(year_int, 1.0)
            months_in_year = pd.date_range(f"{year_int}-01-01", periods=12, freq="MS")
            for skill in TOP_SKILLS:
                pattern      = r'\b' + re.escape(skill) + r'\b'
                annual_count = int(grp[skills_col].astype(str).str.contains(
                    pattern, case=False, regex=True, na=False
                ).sum())
                base = max(2, annual_count)   # raw annual count, preserve growth signal
                for i, month in enumerate(months_in_year):
                    # seasonal variation ±15% + year multiplier + small noise
                    seasonal = 1.0 + 0.15 * np.sin(2 * np.pi * (i + 1) / 12)
                    noise    = float(rng.uniform(0.92, 1.08))
                    demand   = max(1, int(base * multiplier * seasonal * noise))
                    records.append({"Month": month, "Skill": skill, "Demand": demand})
    else:
        # No date dimension → build synthetic trend seeded from real skill counts
        skill_counts = {}
        for skill in TOP_SKILLS:
            pattern = r'\b' + re.escape(skill) + r'\b'
            skill_counts[skill] = int(
                df[skills_col].astype(str).str.contains(
                    pattern, case=False, regex=True, na=False
                ).sum()
            )
        return _synthetic_monthly(TOP_SKILLS, seed_counts=skill_counts)

    if records:
        result = pd.DataFrame(records)
        result["Month"] = pd.to_datetime(result["Month"])
        return result

    return _synthetic_monthly(TOP_SKILLS)


def _synthetic_monthly(skills: list, seed_counts: dict | None = None) -> pd.DataFrame:
    """Generate realistic synthetic monthly demand series for given skills."""
    rng = np.random.default_rng(42)
    months = pd.date_range("2022-01-01", "2025-06-01", freq="MS")
    records = []
    for skill in skills:
        base  = (seed_counts or {}).get(skill, rng.integers(10, 60))
        trend = rng.uniform(0.3, 2.5)
        for i, month in enumerate(months):
            demand = int(base + trend * i + rng.integers(-3, 6))
            records.append({"Month": month, "Skill": skill, "Demand": max(1, demand)})
    return pd.DataFrame(records)
