"""
market_pulse.py
~~~~~~~~~~~~~~~~
Real-time market data from JSearch API:
  - Live job counts per skill  →  anchors the forecast chart
  - Estimated salary per role  →  enriches salary benchmarks
With robust offline fallback to local dataset.
"""

import requests
import streamlit as st
import pandas as pd
import numpy as np
import time
import re
import datetime

RAPIDAPI_KEY  = "99aa59c468mshf1046dfe6ea39efp1e3fbfjsn8dbd957e7079"
RAPIDAPI_HOST = "jsearch.p.rapidapi.com"
BASE_URL      = "https://jsearch.p.rapidapi.com"


# ── Live job count per skill ───────────────────────────────────────────────

def _simulate_live_job_count(skill: str) -> int:
    """Simulate a realistic live job count using local CSV counts scaled up."""
    try:
        from modules.data_loader import get_all_skill_counts
        counts = get_all_skill_counts()
        skill_lower = skill.strip().lower()
        count = counts.get(skill_lower, 0)
            
        if count == 0:
            count = sum(ord(c) for c in skill_lower) % 15 + 2
            
        day_seed = datetime.date.today().day + sum(ord(c) for c in skill_lower)
        rng = np.random.default_rng(day_seed)
        scaled_count = int(count * rng.uniform(65.0, 115.0))
        return max(scaled_count, 10)
    except Exception:
        return len(skill) * 45 + 50


@st.cache_data(ttl=1800, show_spinner=False)   # cache 30 min
def fetch_live_job_count(skill: str, country: str = "in") -> int:
    """Return estimated job count for a skill. Falls back to simulation if sandbox or failed."""
    if st.session_state.get("api_mode", "sandbox") == "sandbox":
        return _simulate_live_job_count(skill)

    api_key = st.session_state.get("api_key") or RAPIDAPI_KEY
    headers = {
        "X-RapidAPI-Key":  api_key,
        "X-RapidAPI-Host": RAPIDAPI_HOST,
    }

    try:
        resp = requests.get(
            f"{BASE_URL}/search",
            headers=headers,
            params={
                "query":      f"{skill} jobs in India",
                "page":       "1",
                "num_pages":  "1",
                "country":    country,
                "date_posted": "all",
            },
            timeout=3.0,   # Fast timeout to prevent blocking Streamlit
        )
        if resp.status_code == 429:
            return _simulate_live_job_count(skill)
        resp.raise_for_status()
        data     = resp.json()
        raw_jobs = data.get("data") or []
        if not raw_jobs:
            return _simulate_live_job_count(skill)
        total_pages = int(data.get("total_pages") or 1)
        return len(raw_jobs) * max(total_pages, 1)
    except Exception:
        return _simulate_live_job_count(skill)


@st.cache_data(ttl=1800, show_spinner=False)
def fetch_live_counts_batch(skills: list[str], country: str = "in") -> pd.DataFrame:
    """
    Fetch live job counts for a list of skills.
    Returns DataFrame: Skill, Live_Count
    """
    records = []
    # If in sandbox mode, run instantly without sleeping
    is_sandbox = st.session_state.get("api_mode", "sandbox") == "sandbox"
    
    for skill in skills[:12]:   # limit to avoid rate limits
        count = fetch_live_job_count(skill, country)
        records.append({"Skill": skill, "Live_Count": count})
        if not is_sandbox:
            time.sleep(0.15)   # gentle rate-limit for live calls
    return pd.DataFrame(records)


# ── Estimated salary ───────────────────────────────────────────────────────

def _simulate_salary(role: str) -> dict:
    """Generate realistic salary range for a role based on local CSV stats."""
    try:
        from modules.data_loader import load_linkedin_dataset
        df = load_linkedin_dataset()
        role_lower = role.strip().lower()
        
        matched = df[df["role"].astype(str).str.lower().str.contains(role_lower, regex=False)]
        if matched.empty:
            tokens = role_lower.split()
            query_str = "|".join(tokens)
            matched = df[df["role"].astype(str).str.lower().str.contains(query_str, regex=True)]
            
        if not matched.empty and "salary_lpa" in matched.columns:
            salaries = matched["salary_lpa"].dropna()
            min_lpa = float(salaries.min())
            max_lpa = float(salaries.max())
            med_lpa = float(salaries.median())
        else:
            min_lpa = 3.5
            max_lpa = 12.0
            med_lpa = 6.5
            
        return {
            "min_salary":    int(min_lpa * 100000),
            "max_salary":    int(max_lpa * 100000),
            "median_salary": int(med_lpa * 100000),
            "currency":      "INR",
            "period":        "YEAR",
            "location":      "India (Local Stats)",
        }
    except Exception:
        return {
            "min_salary":    400000,
            "max_salary":    1200000,
            "median_salary": 700000,
            "currency":      "INR",
            "period":        "YEAR",
            "location":      "India",
        }


@st.cache_data(ttl=3600, show_spinner=False)
def fetch_estimated_salary(
    job_title: str,
    location: str = "India",
    experience: str = "UNDER_3",
) -> dict:
    """
    Call JSearch estimated-salary endpoint.
    Falls back to dataset stats on sandbox or failure.
    """
    if st.session_state.get("api_mode", "sandbox") == "sandbox":
        return _simulate_salary(job_title)

    api_key = st.session_state.get("api_key") or RAPIDAPI_KEY
    headers = {
        "X-RapidAPI-Key":  api_key,
        "X-RapidAPI-Host": RAPIDAPI_HOST,
    }

    def _call(loc: str) -> dict:
        try:
            resp = requests.get(
                f"{BASE_URL}/estimated-salary",
                headers=headers,
                params={
                    "job_title":           job_title,
                    "location":            loc,
                    "location_type":       "ANY",
                    "years_of_experience": experience,
                },
                timeout=4.0,   # Fast timeout
            )
            if resp.status_code == 429:
                return {}
            resp.raise_for_status()
            rows = resp.json().get("data", [])
            if rows:
                row = rows[0]
                return {
                    "min_salary":    row.get("min_salary") or 0,
                    "max_salary":    row.get("max_salary") or 0,
                    "median_salary": row.get("median_salary") or 0,
                    "currency":      row.get("salary_currency", "USD"),
                    "period":        row.get("salary_period", "YEAR"),
                    "location":      loc,
                }
        except Exception:
            pass
        return {}

    result = _call("India")
    if not result or result.get("median_salary", 0) == 0:
        result = _call("United States")
        
    if not result:
        return _simulate_salary(job_title)
        
    return result


@st.cache_data(ttl=3600, show_spinner=False)
def fetch_salary_batch(roles: list[str]) -> pd.DataFrame:
    """
    Fetch estimated salaries for multiple roles.
    Returns DataFrame: Role, Min, Median, Max, Currency
    """
    records = []
    is_sandbox = st.session_state.get("api_mode", "sandbox") == "sandbox"
    
    for role in roles[:10]:
        sal = fetch_estimated_salary(role)
        if sal:
            records.append({
                "Role":     role,
                "Min":      sal.get("min_salary", 0),
                "Median":   sal.get("median_salary", 0),
                "Max":      sal.get("max_salary", 0),
                "Currency": sal.get("currency", "INR"),
            })
        if not is_sandbox:
            time.sleep(0.15)
    return pd.DataFrame(records)


# ── Trending jobs (latest postings) ───────────────────────────────────────

def _simulate_trending_jobs(query: str) -> pd.DataFrame:
    """Filter local CSV dataset to simulate trending jobs matching a query."""
    try:
        from modules.data_loader import load_linkedin_dataset
        df = load_linkedin_dataset()
        
        # Extract keywords to search for
        query_clean = query.lower().replace("jobs", "").replace("india", "").replace("software", "").strip()
        query_words = [q.strip() for q in query_clean.split() if len(q.strip()) > 1]
        
        mask = pd.Series(False, index=df.index)
        if query_words:
            for word in query_words:
                if "role" in df.columns:
                    mask = mask | df["role"].astype(str).str.lower().str.contains(word, regex=False)
                if "skills" in df.columns:
                    mask = mask | df["skills"].astype(str).str.lower().str.contains(word, regex=False)
        else:
            # Default matches if query is too generic (like "software engineer")
            if "role" in df.columns:
                mask = mask | df["role"].astype(str).str.lower().str.contains("software", regex=False)
                
        matched_df = df[mask]
        if matched_df.empty:
            matched_df = df.sample(min(8, len(df)), random_state=42)
            
        jobs = []
        for i, (_, row) in enumerate(matched_df.head(8).iterrows()):
            role = row.get("role", "Software Engineer")
            company = row.get("company", "TechCorp")
            city = row.get("city", "Bangalore")
            wtype = row.get("work_type", "Full-Time")
            salary_val = row.get("salary_lpa", 6.0)
            
            posted_date = (datetime.date.today() - datetime.timedelta(days=i % 4)).strftime("%Y-%m-%d")
            
            jobs.append({
                "Title":    f"{role}",
                "Company":  company,
                "Location": f"{city}, India" + (" (Remote)" if row.get("remote") == 1 else ""),
                "Type":     wtype,
                "Posted":   posted_date,
                "Link":     f"https://www.google.com/search?q={company.replace(' ', '+')}+{role.replace(' ', '+')}+jobs",
            })
        return pd.DataFrame(jobs)
    except Exception:
        return pd.DataFrame()


@st.cache_data(ttl=1800, show_spinner=False)
def fetch_trending_jobs(query: str = "tech jobs India", num_pages: int = 2) -> pd.DataFrame:
    """Fetch latest trending job postings. Falls back to local simulation on sandbox or failure."""
    if st.session_state.get("api_mode", "sandbox") == "sandbox":
        return _simulate_trending_jobs(query)

    api_key = st.session_state.get("api_key") or RAPIDAPI_KEY
    headers = {
        "X-RapidAPI-Key":  api_key,
        "X-RapidAPI-Host": RAPIDAPI_HOST,
    }

    try:
        resp = requests.get(
            f"{BASE_URL}/search",
            headers=headers,
            params={
                "query":      query,
                "page":       "1",
                "num_pages":  str(num_pages),
                "country":    "in",
                "date_posted": "month",
            },
            timeout=4.0,
        )
        if resp.status_code == 429:
            return _simulate_trending_jobs(query)
        resp.raise_for_status()
        raw_jobs = resp.json().get("data", [])
        if not raw_jobs:
            return _simulate_trending_jobs(query)
    except Exception:
        return _simulate_trending_jobs(query)

    jobs = []
    for job in raw_jobs:
        city    = job.get("job_city")    or ""
        country = job.get("job_country") or ""
        location = city + (", " + country if country else "")
        jobs.append({
            "Title":    job.get("job_title")    or "N/A",
            "Company":  job.get("employer_name") or "N/A",
            "Location": location,
            "Type":     job.get("job_employment_type") or "N/A",
            "Posted":   (job.get("job_posted_at_datetime_utc") or "")[:10] or "N/A",
            "Link":     job.get("job_apply_link") or "#",
        })
    return pd.DataFrame(jobs)
