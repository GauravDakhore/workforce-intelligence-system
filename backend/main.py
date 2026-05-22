"""
main.py — FastAPI backend for Workforce Intelligence System
Serves both the REST API and the static frontend.
Run: uvicorn main:app --host 0.0.0.0 --port 8000 --reload
"""

import sys, os, io, json
sys.path.insert(0, os.path.dirname(__file__))

# Reconfigure encoding for Windows console to support emojis/UTF-8
if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8')
if hasattr(sys.stderr, 'reconfigure'):
    sys.stderr.reconfigure(encoding='utf-8')

from fastapi import FastAPI, File, UploadFile, HTTPException, Query
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from typing import Optional
import pandas as pd

# ── Module imports ─────────────────────────────────────────────────────────
from modules.resume_parser import extract_text_from_pdf, extract_skills, categorize_skills
from modules.job_fetcher   import fetch_jobs
from modules.data_loader   import load_linkedin_dataset, get_top_skills_from_dataset, get_monthly_skill_demand
from modules.skill_gap     import analyse_skill_gap
from modules.market_pulse  import fetch_live_counts_batch, fetch_estimated_salary, fetch_trending_jobs
from modules.forecaster    import get_salary_trends, get_role_demand, get_city_demand

# ── ML imports ────────────────────────────────────────────────────────────
from ml import models as ML
from ml.trainer import train_all

# ── App setup ──────────────────────────────────────────────────────────────
app = FastAPI(
    title="Workforce Intelligence System API",
    description="ML-powered resume analysis, skill gap, salary prediction, and job forecasting.",
    version="3.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Startup: load data + train/load ML models ──────────────────────────────
@app.on_event("startup")
def startup():
    global _raw_df, _monthly_df, _market_skills

    print("📊 Loading dataset…")
    _raw_df       = load_linkedin_dataset()
    _monthly_df   = get_monthly_skill_demand(_raw_df)
    _market_skills = get_top_skills_from_dataset(_raw_df, top_n=40)
    print(f"   {len(_raw_df)} records | {len(_monthly_df)} monthly rows")

    models_dir = os.path.join(os.path.dirname(__file__), "models")
    salary_pkl  = os.path.join(models_dir, "salary_model.pkl")

    if not os.path.exists(salary_pkl):
        print("🤖 Training ML models (first run — takes ~30s)…")
        metrics = train_all()
        print(f"   Salary R²={metrics['salary_r2']:.3f} | Offer Acc={metrics['offer_acc']:.3f}")
    else:
        print("✅ ML models found — loading from disk")

    ML._load()   # pre-warm all models into memory
    print("🚀 Server ready!")

# Global dataset refs (set in startup)
_raw_df        = None
_monthly_df    = None
_market_skills = None


# ═══════════════════════════════════════════════════════════════════════════
# RESUME ENDPOINTS
# ═══════════════════════════════════════════════════════════════════════════

@app.post("/api/resume/parse", tags=["Resume"])
async def parse_resume(file: UploadFile = File(...)):
    """Upload a PDF resume → extract and categorise skills."""
    if not file.filename.lower().endswith(".pdf"):
        raise HTTPException(400, "Only PDF files are supported.")
    content = await file.read()
    text    = extract_text_from_pdf(io.BytesIO(content))
    skills  = extract_skills(text)
    cats    = categorize_skills(skills)
    return {
        "skills":      skills,
        "categories":  cats,
        "word_count":  len(text.split()),
        "skill_count": len(skills),
    }


# ═══════════════════════════════════════════════════════════════════════════
# JOB ENDPOINTS
# ═══════════════════════════════════════════════════════════════════════════

@app.get("/api/jobs/{skill}", tags=["Jobs"])
def get_jobs(skill: str):
    """Fetch live job listings for a skill via JSearch API."""
    df = fetch_jobs(skill)
    return {"jobs": df.to_dict("records"), "count": len(df)}


class JobMatchRequest(BaseModel):
    skills: list[str]
    jobs:   list[dict]

@app.post("/api/jobs/match", tags=["Jobs"])
def match_jobs(req: JobMatchRequest):
    """Score and rank job listings by match with resume skills (TF-IDF cosine similarity)."""
    ranked = ML.match_jobs(req.skills, req.jobs)
    return {"ranked_jobs": ranked, "count": len(ranked)}


# ═══════════════════════════════════════════════════════════════════════════
# SKILL GAP ENDPOINTS
# ═══════════════════════════════════════════════════════════════════════════

class SkillGapRequest(BaseModel):
    skills: list[str]

@app.post("/api/skill-gap", tags=["Skill Gap"])
def skill_gap(req: SkillGapRequest):
    """ML-powered skill gap: TF-IDF relevance scoring vs market demand."""
    result = ML.score_skill_gap(req.skills, _market_skills, top_n=20)

    # Add learning recommendations
    from modules.skill_gap import PRIORITY_SKILLS, LEARNING_RESOURCES, DEFAULT_RESOURCE
    recs = []
    for sk in result["missing_skills"] + result["weak_skills"]:
        priority = "Normal"
        for tier, lst in PRIORITY_SKILLS.items():
            if sk in lst:
                priority = tier; break
        res_text, res_url = LEARNING_RESOURCES.get(sk, DEFAULT_RESOURCE)
        recs.append({"skill": sk, "priority": priority,
                     "resource": res_text, "url": res_url})

    result["recommendations"] = recs
    result["market_top"] = [
        {"skill": s, "demand": int(v)}
        for s, v in _market_skills.head(15).items()
    ]
    return result


# ═══════════════════════════════════════════════════════════════════════════
# DATASET STATS
# ═══════════════════════════════════════════════════════════════════════════

@app.get("/api/dataset/stats", tags=["Dataset"])
def dataset_stats():
    """High-level dataset statistics + salary/role/city breakdowns."""
    avg_salary = float(_raw_df["salary_lpa"].mean()) if "salary_lpa" in _raw_df.columns else 0
    top_city   = str(_raw_df["city"].mode()[0])  if "city"  in _raw_df.columns else "N/A"
    top_role   = str(_raw_df["role"].mode()[0])  if "role"  in _raw_df.columns else "N/A"

    sal_df  = get_salary_trends(_raw_df)
    role_df = get_role_demand(_raw_df)
    city_df = get_city_demand(_raw_df)

    return {
        "total_records":   len(_raw_df),
        "avg_salary":      round(avg_salary, 2),
        "top_city":        top_city,
        "top_role":        top_role,
        "salary_by_skill": sal_df.to_dict("records")  if not sal_df.empty  else [],
        "role_demand":     role_df.to_dict("records") if not role_df.empty else [],
        "city_demand":     city_df.to_dict("records") if not city_df.empty else [],
    }


# ═══════════════════════════════════════════════════════════════════════════
# ML ENDPOINTS
# ═══════════════════════════════════════════════════════════════════════════

class SalaryRequest(BaseModel):
    skills:               list[str]
    degree:               str  = "B.Tech"
    work_type:            str  = "Full-Time"
    company_type:         str  = "Product-Based"
    remote:               bool = False
    aptitude_test:        bool = True
    coding_test:          bool = True
    internship_experience:bool = True
    interview_count:      int  = 2
    selection_rounds:     int  = 3
    experience_required:  int  = 0

@app.post("/api/ml/salary-predict", tags=["ML"])
def salary_predict(req: SalaryRequest):
    """
    **Gradient Boosting Regressor** — predict expected salary (LPA).
    Returns prediction, ±confidence range, and top feature importances.
    """
    return ML.predict_salary(
        req.skills, req.degree, req.work_type, req.company_type,
        req.remote, req.aptitude_test, req.coding_test,
        req.internship_experience, req.interview_count,
        req.selection_rounds, req.experience_required,
    )


class OfferRequest(BaseModel):
    skills:               list[str]
    degree:               str  = "B.Tech"
    work_type:            str  = "Full-Time"
    company_type:         str  = "Product-Based"
    remote:               bool = False
    aptitude_test:        bool = True
    coding_test:          bool = True
    internship_experience:bool = True
    interview_count:      int  = 2
    selection_rounds:     int  = 3
    experience_required:  int  = 0

@app.post("/api/ml/offer-predict", tags=["ML"])
def offer_predict(req: OfferRequest):
    """
    **Random Forest Classifier** — predict probability of receiving a job offer.
    Returns probability, verdict, and actionable tips.
    """
    return ML.predict_offer(
        req.skills, req.degree, req.work_type, req.company_type,
        req.remote, req.aptitude_test, req.coding_test,
        req.internship_experience, req.interview_count,
        req.selection_rounds, req.experience_required,
    )


class ForecastRequest(BaseModel):
    skills:  list[str]
    months:  int = Field(default=12, ge=3, le=24)

@app.post("/api/ml/forecast", tags=["ML"])
def ml_forecast(req: ForecastRequest):
    """
    **Ridge Regression (per-skill)** with seasonal features — 
    12-month demand forecast with 90% confidence bands.
    """
    data = ML.forecast_demand(req.skills, periods=req.months)
    return {"data": data, "count": len(data)}


@app.get("/api/ml/model-info", tags=["ML"])
def model_info_endpoint():
    """Returns metadata and accuracy metrics for all trained ML models."""
    return ML.model_info()


# Legacy forecast endpoint (uses same ML backend)
@app.get("/api/forecast", tags=["ML"])
def get_forecast(
    skills: str = Query(default="python,machine learning,sql,aws,react"),
    periods: int = Query(default=12, ge=3, le=24),
):
    skill_list = [s.strip() for s in skills.split(",") if s.strip()]
    data = ML.forecast_demand(skill_list, periods=periods)
    return {"data": data}


@app.get("/api/forecast/growth", tags=["ML"])
def get_growth():
    from modules.forecaster import get_growth_ranking
    growth_df = get_growth_ranking(_monthly_df)
    return {"data": growth_df.to_dict("records") if not growth_df.empty else []}


@app.get("/api/forecast/skills", tags=["ML"])
def get_skills():
    from ml.trainer import TOP_SKILLS
    return {"skills": TOP_SKILLS}


# ═══════════════════════════════════════════════════════════════════════════
# LIVE MARKET PULSE (JSearch)
# ═══════════════════════════════════════════════════════════════════════════

@app.get("/api/pulse/counts", tags=["Live Pulse"])
def live_counts(skills: str = Query(default="python,machine learning,sql,aws,react,docker")):
    skill_list = [s.strip() for s in skills.split(",") if s.strip()][:10]
    df = fetch_live_counts_batch(skill_list)
    return {"data": df.to_dict("records") if not df.empty else []}


@app.get("/api/pulse/salary/{role}", tags=["Live Pulse"])
def live_salary(role: str):
    result = fetch_estimated_salary(role)
    return result if result else {"error": "No salary data found"}


@app.get("/api/pulse/trending", tags=["Live Pulse"])
def trending_jobs(query: str = Query(default="software engineer jobs India")):
    df = fetch_trending_jobs(query, num_pages=2)
    return {"jobs": df.to_dict("records") if not df.empty else [], "count": len(df)}


# ═══════════════════════════════════════════════════════════════════════════
# STATIC FRONTEND
# ═══════════════════════════════════════════════════════════════════════════

_frontend = os.path.join(os.path.dirname(__file__), "..", "frontend")

@app.get("/favicon.ico")
async def favicon():
    return JSONResponse({})

app.mount("/static", StaticFiles(directory=_frontend), name="static")

@app.get("/{full_path:path}", include_in_schema=False)
async def serve_spa(full_path: str):
    index = os.path.join(_frontend, "index.html")
    if os.path.exists(index):
        return FileResponse(index)
    return JSONResponse({"error": "Frontend not found"}, status_code=404)
