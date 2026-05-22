"""ML inference helpers — loaded once at server startup."""
import re, joblib, warnings
import numpy as np
import pandas as pd
from pathlib import Path
from sklearn.metrics.pairwise import cosine_similarity

warnings.filterwarnings("ignore")
MODELS_DIR = Path(__file__).parent.parent / "models"

# ── Lazy-loaded singletons ─────────────────────────────────────────────────
_salary  = None
_offer   = None
_demand  = None
_skill_v = None


def _load():
    global _salary, _offer, _demand, _skill_v
    if _salary is None:
        _salary  = joblib.load(MODELS_DIR / "salary_model.pkl")
    if _offer is None:
        _offer   = joblib.load(MODELS_DIR / "offer_model.pkl")
    if _demand is None:
        _demand  = joblib.load(MODELS_DIR / "demand_models.pkl")
    if _skill_v is None:
        _skill_v = joblib.load(MODELS_DIR / "skill_vectorizer.pkl")


# ── Feature builder (mirrors trainer.py) ──────────────────────────────────
TOP_SKILLS = [
    "python","machine learning","sql","aws","react","docker","kubernetes",
    "data science","deep learning","javascript","power bi","tableau","java",
    "tensorflow","pytorch","nlp","generative ai","linux","excel","mongodb",
    "git","fastapi","django","flask","spark","typescript","nodejs",
]

def _build_row(skills, degree, work_type, company_type,
               remote, aptitude_test, coding_test,
               internship_experience, interview_count,
               selection_rounds, experience_required):
    skill_str = " ".join(skills).lower()
    row = {}
    for sk in TOP_SKILLS:
        row[f"sk_{sk.replace(' ','_')}"] = int(sk in skill_str)
    row["remote"]                = int(remote)
    row["aptitude_test"]         = int(aptitude_test)
    row["coding_test"]           = int(coding_test)
    row["internship_experience"] = int(internship_experience)
    row["interview_count"]       = float(interview_count)
    row["selection_rounds"]      = float(selection_rounds)
    row["experience_required"]   = float(experience_required)
    for d in ["b.tech","mba","bca","m.tech","b.sc","mca"]:
        row[f"deg_{d.replace('.','').replace(' ','_')}"] = int(degree.lower()==d)
    for wt in ["full-time","internship","part-time","contract"]:
        row[f"wt_{wt.replace('-','_')}"] = int(work_type.lower()==wt)
    for ct in ["product-based","service-based","startup","mnc"]:
        row[f"ct_{ct.replace('-','_')}"] = int(company_type.lower()==ct)
    return pd.DataFrame([row])


# ── Public inference functions ─────────────────────────────────────────────

def predict_salary(skills, degree="B.Tech", work_type="Full-Time",
                   company_type="Product-Based", remote=False,
                   aptitude_test=True, coding_test=True,
                   internship_experience=True, interview_count=2,
                   selection_rounds=3, experience_required=0):
    _load()
    X = _build_row(skills, degree, work_type, company_type,
                   remote, aptitude_test, coding_test,
                   internship_experience, interview_count,
                   selection_rounds, experience_required)
    # Align columns to training feature set
    for c in _salary["features"]:
        if c not in X.columns: X[c] = 0
    X = X[_salary["features"]]

    pred  = float(_salary["model"].predict(X)[0])
    noise = _salary["mae"]
    importances = _salary["model"].feature_importances_
    top_idx = np.argsort(importances)[::-1][:8]
    factors = [{"feature": _salary["features"][i].replace("sk_","").replace("_"," "),
                "importance": round(float(importances[i]),4)}
               for i in top_idx if importances[i] > 0.01]
    return {
        "predicted_lpa": round(pred, 2),
        "range":         [round(max(0, pred - noise*1.5), 2), round(pred + noise*1.5, 2)],
        "top_factors":   factors,
        "model_mae":     round(_salary["mae"], 2),
        "model_r2":      round(_salary["r2"],  3),
    }


def predict_offer(skills, degree="B.Tech", work_type="Full-Time",
                  company_type="Product-Based", remote=False,
                  aptitude_test=True, coding_test=True,
                  internship_experience=True, interview_count=2,
                  selection_rounds=3, experience_required=0):
    _load()
    X = _build_row(skills, degree, work_type, company_type,
                   remote, aptitude_test, coding_test,
                   internship_experience, interview_count,
                   selection_rounds, experience_required)
    for c in _offer["features"]:
        if c not in X.columns: X[c] = 0
    X = X[_offer["features"]]

    proba = float(_offer["model"].predict_proba(X)[0][1])
    verdict = "Very High 🟢" if proba>=0.75 else \
              "High 🟡"      if proba>=0.55 else \
              "Moderate 🟠"  if proba>=0.40 else "Low 🔴"
    tips = []
    if not aptitude_test:  tips.append("Pass aptitude test — increases offer probability significantly")
    if not coding_test:    tips.append("Clear coding round — top differentiator in selection")
    if interview_count<2:  tips.append("Aim for ≥2 interview rounds experience")
    if not internship_experience: tips.append("Internship experience boosts your profile")
    if len(skills)<4:      tips.append(f"Add more skills — you have {len(skills)}, market expects 4+")
    return {
        "offer_probability": round(proba, 3),
        "offer_pct":         int(proba*100),
        "verdict":           verdict,
        "tips":              tips[:4],
        "model_accuracy":    round(_offer["accuracy"], 3),
    }


def forecast_demand(skills, periods=12):
    """Ridge regression forecast per skill, with expanding uncertainty."""
    _load()
    results = []
    for skill in skills:
        info = _demand.get(skill.lower())
        if not info:
            continue
        model    = info["model"]
        std      = info["std"]
        last_idx = info["last_idx"]

        # Historical: reconstruct from fitted values
        hist_indices = list(range(last_idx + 1))
        def _row(i):
            m = (i % 12) + 1
            return {"idx":i,"sin12":np.sin(2*np.pi*m/12),"cos12":np.cos(2*np.pi*m/12),
                    "sin6":np.sin(2*np.pi*m/6),"cos6":np.cos(2*np.pi*m/6),
                    "year":2023+i//12}
        X_hist = pd.DataFrame([_row(i) for i in hist_indices])
        y_hist = model.predict(X_hist)
        base_date = pd.Timestamp("2023-01-01")
        for i, val in zip(hist_indices, y_hist):
            month = base_date + pd.DateOffset(months=i)
            results.append({"skill":skill,"month":month.strftime("%Y-%m-%d"),
                             "demand":max(1,round(float(val),1)),
                             "lower": max(1,round(float(val)-std,1)),
                             "upper": round(float(val)+std,1), "type":"Historical"})

        # Forecast: widen uncertainty into future
        for j in range(1, periods+1):
            fi  = last_idx + j
            row = pd.DataFrame([_row(fi)])
            val = float(model.predict(row)[0])
            sigma = std * (1 + j * 0.07)        # widen 7% per month
            month = base_date + pd.DateOffset(months=fi)
            results.append({"skill":skill,"month":month.strftime("%Y-%m-%d"),
                             "demand":max(1,round(val,1)),
                             "lower": max(1,round(val-1.65*sigma,1)),
                             "upper": round(val+1.65*sigma,1), "type":"Forecast"})
    return results


def score_skill_gap(resume_skills, market_skills_series, top_n=20):
    """TF-IDF cosine similarity: how much does each market skill align with resume?"""
    _load()
    vec = _skill_v
    resume_doc = " ".join(resume_skills).lower()
    resume_vec = vec.transform([resume_doc])

    market_list = list(market_skills_series.index[:top_n])
    scores = {}
    for sk in market_list:
        sk_vec = vec.transform([sk.lower()])
        sim = float(cosine_similarity(resume_vec, sk_vec)[0][0])
        scores[sk] = round(sim, 4)

    top10 = set(market_list[:10])
    top20 = set(market_list[:top_n])
    resume_set = set(s.lower() for s in resume_skills)

    strong  = sorted(resume_set & top10)
    weak    = sorted(resume_set & (top20 - top10))
    missing = sorted((top20 - resume_set) & top20)

    max_mkt = float(market_skills_series.max() or 1)
    radar = [{"skill": s.title(),
              "you":  round(max(scores.get(s,0)*2, 1.0 if s in resume_set else 0), 3),
              "market": round(float(market_skills_series.get(s,0))/max_mkt, 3)}
             for s in market_list[:12]]

    readiness = round(
        (len(strong)*1.0 + len(weak)*0.5) / max(len(top20), 1) * 100
    )

    ranked = sorted(scores.items(), key=lambda x: -x[1])
    return {
        "strong_skills":    strong,
        "weak_skills":      weak,
        "missing_skills":   missing,
        "readiness_pct":    readiness,
        "relevance_scores": [{"skill":s,"score":v} for s,v in ranked[:top_n]],
        "radar_data":       radar,
    }


def match_jobs(resume_skills, jobs):
    """Score each job against resume using TF-IDF cosine similarity."""
    _load()
    vec = _skill_v
    resume_doc = " ".join(resume_skills).lower()
    resume_vec = vec.transform([resume_doc])
    scored = []
    for job in jobs:
        desc = " ".join([
            str(job.get("Title","")),
            str(job.get("Company","")),
            str(job.get("Description","") or ""),
        ]).lower()
        job_vec = vec.transform([desc])
        sim = float(cosine_similarity(resume_vec, job_vec)[0][0])
        scored.append({**job, "match_score": round(sim, 4),
                       "match_pct": min(100, int(sim * 400))})
    return sorted(scored, key=lambda x: -x["match_score"])


def model_info():
    _load()
    return {
        "salary_model":  {"algorithm":"GradientBoostingRegressor","r2":round(_salary["r2"],3),"mae_lpa":round(_salary["mae"],2)},
        "offer_model":   {"algorithm":"RandomForestClassifier","accuracy":round(_offer["accuracy"],3)},
        "demand_models": {"algorithm":"Ridge (per-skill)","skills_trained":len(_demand)},
        "skill_ranker":  {"algorithm":"TF-IDF Cosine Similarity","vocab_size":len(_skill_v.vocabulary_)},
    }
