"""
market_pulse.py
~~~~~~~~~~~~~~~~
Real-time market data from JSearch API:
  - Live job counts per skill  →  anchors the forecast chart
  - Estimated salary per role  →  enriches salary benchmarks
"""

import requests
import streamlit as st
import pandas as pd
import time

RAPIDAPI_KEY  = "99aa59c468mshf1046dfe6ea39efp1e3fbfjsn8dbd957e7079"
RAPIDAPI_HOST = "jsearch.p.rapidapi.com"
BASE_URL      = "https://jsearch.p.rapidapi.com"

HEADERS = {
    "X-RapidAPI-Key":  RAPIDAPI_KEY,
    "X-RapidAPI-Host": RAPIDAPI_HOST,
}


# ── Live job count per skill ───────────────────────────────────────────────

@st.cache_data(ttl=1800, show_spinner=False)   # cache 30 min
def fetch_live_job_count(skill: str, country: str = "in") -> int:
    """Return estimated job count for a skill by scanning multiple pages."""
    total = 0
    for page in range(1, 4):   # fetch up to 3 pages to get real counts
        try:
            resp = requests.get(
                f"{BASE_URL}/search",
                headers=HEADERS,
                params={
                    "query":      f"{skill} jobs",
                    "page":       str(page),
                    "num_pages":  "1",
                    "country":    country,
                    "date_posted": "all",
                },
                timeout=10,
            )
            resp.raise_for_status()
            data     = resp.json()
            raw_jobs = data.get("data") or []
            if not raw_jobs:
                break           # no more results
            total += len(raw_jobs)
            # If total_pages available, use it to scale up
            if page == 1:
                total_pages = int(data.get("total_pages") or 1)
                if total_pages > 3:
                    # Estimate full count without hitting all pages
                    return len(raw_jobs) * total_pages
        except Exception:
            break
        time.sleep(0.25)
    return max(total, 0)


@st.cache_data(ttl=1800, show_spinner=False)
def fetch_live_counts_batch(skills: list[str], country: str = "in") -> pd.DataFrame:
    """
    Fetch live job counts for a list of skills.
    Returns DataFrame: Skill, Live_Count
    """
    records = []
    for skill in skills[:12]:   # limit to avoid rate limits
        count = fetch_live_job_count(skill, country)
        records.append({"Skill": skill, "Live_Count": count})
        time.sleep(0.3)   # gentle rate-limit
    return pd.DataFrame(records)


# ── Estimated salary ───────────────────────────────────────────────────────

@st.cache_data(ttl=3600, show_spinner=False)
def fetch_estimated_salary(
    job_title: str,
    location: str = "India",
    experience: str = "UNDER_3",
) -> dict:
    """
    Call JSearch estimated-salary endpoint.
    Tries India first, falls back to United States if empty.
    Returns dict with min_salary, max_salary, median_salary, currency.
    """
    def _call(loc: str) -> dict:
        try:
            resp = requests.get(
                f"{BASE_URL}/estimated-salary",
                headers=HEADERS,
                params={
                    "job_title":           job_title,
                    "location":            loc,
                    "location_type":       "ANY",
                    "years_of_experience": experience,
                },
                timeout=12,
            )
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

    # Try India, then US as fallback
    result = _call("India")
    if not result or result.get("median_salary", 0) == 0:
        result = _call("United States")
    return result


@st.cache_data(ttl=3600, show_spinner=False)
def fetch_salary_batch(roles: list[str]) -> pd.DataFrame:
    """
    Fetch estimated salaries for multiple roles.
    Returns DataFrame: Role, Min, Median, Max, Currency
    """
    records = []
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
        time.sleep(0.4)
    return pd.DataFrame(records)


# ── Trending jobs (latest postings) ───────────────────────────────────────

@st.cache_data(ttl=1800, show_spinner=False)
def fetch_trending_jobs(query: str = "tech jobs India", num_pages: int = 2) -> pd.DataFrame:
    """Fetch latest trending job postings for a broad query."""
    try:
        resp = requests.get(
            f"{BASE_URL}/search",
            headers=HEADERS,
            params={
                "query":      query,
                "page":       "1",
                "num_pages":  str(num_pages),
                "country":    "in",
                "date_posted": "month",
            },
            timeout=15,
        )
        resp.raise_for_status()
        raw_jobs = resp.json().get("data", [])
    except Exception:
        return pd.DataFrame()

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
