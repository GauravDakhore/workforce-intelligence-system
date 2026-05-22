import requests
import pandas as pd
import streamlit as st
import re
import datetime

RAPIDAPI_KEY  = "99aa59c468mshf1046dfe6ea39efp1e3fbfjsn8dbd957e7079"
RAPIDAPI_HOST = "jsearch.p.rapidapi.com"

HEADERS = {
    "X-RapidAPI-Key":  RAPIDAPI_KEY,
    "X-RapidAPI-Host": RAPIDAPI_HOST,
}


def _simulate_local_job_search(skill: str) -> pd.DataFrame:
    """Query the local CSV for jobs matching the skill and return formatted details."""
    try:
        from modules.data_loader import load_linkedin_dataset
        df = load_linkedin_dataset()
        
        skill_lower = skill.strip().lower()
        mask = pd.Series(False, index=df.index)
        
        # Look in skills and primary_skill
        if "skills" in df.columns:
            mask = mask | df["skills"].dropna().astype(str).str.lower().str.contains(r'\b' + re.escape(skill_lower) + r'\b', regex=True)
        if "primary_skill" in df.columns:
            mask = mask | (df["primary_skill"].dropna().astype(str).str.lower() == skill_lower)
            
        matched_df = df[mask]
        
        # Fallback if no matching skills in the CSV
        if matched_df.empty:
            matched_df = df.sample(min(6, len(df)), random_state=42)
            
        jobs = []
        for i, (_, row) in enumerate(matched_df.head(10).iterrows()):
            role = row.get("role", "Engineer")
            company = row.get("company", "TechCorp")
            city = row.get("city", "Bangalore")
            wtype = row.get("work_type", "Full-Time")
            salary_lpa = row.get("salary_lpa", 5.0)
            stipend = row.get("stipend_if_intern", 0)
            rounds = row.get("selection_rounds", 3)
            remote = row.get("remote", 0)
            
            salary_str = f"₹ {salary_lpa:.1f} LPA" if wtype == "Full-Time" else f"₹ {int(stipend):,}/mo stipend"
            if remote == 1:
                location = f"{city}, India (Remote)"
            else:
                location = f"{city}, India"
                
            posted_date = (datetime.date.today() - datetime.timedelta(days=i % 5)).strftime("%Y-%m-%d")
            
            desc = (
                f"Opportunity for a Junior {role} at {company}. "
                f"Candidate should possess skills in {skill}. The interview process has {rounds} selection rounds. "
                f"This position offers competitive benefits and learning opportunities in the industry."
            )
            
            jobs.append({
                "Title":         f"{role}",
                "Company":       company,
                "Location":      location,
                "Job Type":      wtype,
                "Salary":        salary_str,
                "Posted":        posted_date,
                "Description":   desc,
                "Apply Link":    f"https://www.google.com/search?q={company.replace(' ', '+')}+{role.replace(' ', '+')}+jobs",
                "Company Logo":  "",
                "Skill":         skill,
            })
            
        return pd.DataFrame(jobs)
    except Exception as e:
        st.error(f"Error in job simulation: {e}")
        return pd.DataFrame()


@st.cache_data(ttl=3600, show_spinner=False)
def fetch_jobs(skill: str, country: str = "in", num_pages: int = 1) -> pd.DataFrame:
    """
    Fetch job listings for a given skill.
    If sandbox mode is active or live API fails, falls back to local CSV job simulator.
    """
    if st.session_state.get("api_mode", "sandbox") == "sandbox":
        return _simulate_local_job_search(skill)

    url = "https://jsearch.p.rapidapi.com/search"
    api_key = st.session_state.get("api_key") or RAPIDAPI_KEY
    headers = {
        "X-RapidAPI-Key":  api_key,
        "X-RapidAPI-Host": RAPIDAPI_HOST,
    }
    
    params = {
        "query":      f"{skill} jobs in India",
        "page":       "1",
        "num_pages":  str(num_pages),
        "country":    country,
        "date_posted": "all",
    }

    try:
        response = requests.get(url, headers=headers, params=params, timeout=4.0)
        if response.status_code == 429:
            return _simulate_local_job_search(skill)
        response.raise_for_status()
        data = response.json()
    except Exception:
        # Fall back to database query on connection errors/key failure
        return _simulate_local_job_search(skill)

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
        country_code = job.get("job_country") or ""
        location = city + (", " + country_code if country_code else "")

        jobs.append({
            "Title":         job.get("job_title")    or "N/A",
            "Company":       job.get("employer_name") or "N/A",
            "Location":      location,
            "Job Type":      job.get("job_employment_type", "N/A"),
            "Salary":        salary_str,
            "Posted":        job.get("job_posted_at_datetime_utc", "")[:10] if job.get("job_posted_at_datetime_utc") else "N/A",
            "Description":   (job.get("job_description", "") or "")[:400] + "…",
            "Apply Link":    job.get("job_apply_link", "#"),
            "Company Logo":  job.get("employer_logo", ""),
            "Skill":         skill,
        })

    return pd.DataFrame(jobs)


@st.cache_data(ttl=3600, show_spinner=False)
def fetch_jobs_multi(skills: list[str], country: str = "in") -> pd.DataFrame:
    """Fetch jobs for multiple skills and combine results."""
    frames = []
    is_sandbox = st.session_state.get("api_mode", "sandbox") == "sandbox"
    # Limit queries to 4 in live mode, 5 in sandbox
    limit = 5 if is_sandbox else 4
    
    for skill in skills[:limit]:
        df = fetch_jobs(skill, country)
        if not df.empty:
            df["Skill"] = skill
            frames.append(df)
    if frames:
        return pd.concat(frames, ignore_index=True).drop_duplicates(subset=["Title", "Company"])
    return pd.DataFrame()
