import requests
import pandas as pd
import streamlit as st

RAPIDAPI_KEY  = "99aa59c468mshf1046dfe6ea39efp1e3fbfjsn8dbd957e7079"
RAPIDAPI_HOST = "jsearch.p.rapidapi.com"

HEADERS = {
    "X-RapidAPI-Key":  RAPIDAPI_KEY,
    "X-RapidAPI-Host": RAPIDAPI_HOST,
}


@st.cache_data(ttl=3600, show_spinner=False)
def fetch_jobs(skill: str, country: str = "in", num_pages: int = 1) -> pd.DataFrame:
    """
    Fetch job listings for a given skill from JSearch API.
    Returns a DataFrame with job details.
    """
    url = "https://jsearch.p.rapidapi.com/search"
    params = {
        "query":      f"{skill} jobs",
        "page":       "1",
        "num_pages":  str(num_pages),
        "country":    country,
        "date_posted": "all",
    }

    try:
        response = requests.get(url, headers=HEADERS, params=params, timeout=15)
        response.raise_for_status()
        data = response.json()
    except requests.exceptions.RequestException as e:
        st.error(f"API request failed: {e}")
        return pd.DataFrame()
    except Exception as e:
        st.error(f"Unexpected error: {e}")
        return pd.DataFrame()

    jobs = []
    raw_jobs = data.get("data", [])
    if isinstance(raw_jobs, dict):
        raw_jobs = raw_jobs.get("jobs", [])

    for job in raw_jobs:
        salary_min = job.get("job_min_salary")
        salary_max = job.get("job_max_salary")
        salary_str = "Not disclosed"
        if salary_min and salary_max:
            currency = job.get("job_salary_currency") or "INR"
            salary_str = f"{currency} {int(salary_min):,} – {int(salary_max):,}"
        elif salary_min:
            salary_str = f"{int(salary_min):,}+"

        city    = job.get("job_city")    or ""
        country = job.get("job_country") or ""
        location = city + (", " + country if country else "")

        jobs.append({
            "Title":         job.get("job_title")    or "N/A",
            "Company":       job.get("employer_name") or "N/A",
            "Location":      location,
            "Type":          job.get("job_employment_type", "N/A"),
            "Salary":        salary_str,
            "Posted":        job.get("job_posted_at_datetime_utc", "")[:10] if job.get("job_posted_at_datetime_utc") else "N/A",
            "Description":   (job.get("job_description", "") or "")[:400] + "…",
            "Link":          job.get("job_apply_link", "#"),
            "Company Logo":  job.get("employer_logo", ""),
        })

    return pd.DataFrame(jobs)


@st.cache_data(ttl=3600, show_spinner=False)
def fetch_jobs_multi(skills: list[str], country: str = "in") -> pd.DataFrame:
    """Fetch jobs for multiple skills and combine results."""
    frames = []
    for skill in skills[:5]:   # limit to avoid hitting rate limits
        df = fetch_jobs(skill, country)
        if not df.empty:
            df["Skill"] = skill
            frames.append(df)
    if frames:
        return pd.concat(frames, ignore_index=True).drop_duplicates(subset=["Title", "Company"])
    return pd.DataFrame()
