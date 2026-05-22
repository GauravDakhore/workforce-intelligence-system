"""
trainer.py — Train all ML models from the dataset and save to disk.
Run once: python -m ml.trainer
"""

import os, sys, joblib, warnings
import numpy as np
import pandas as pd
from pathlib import Path

warnings.filterwarnings("ignore")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sklearn.ensemble          import GradientBoostingRegressor, RandomForestClassifier
from sklearn.linear_model      import Ridge
from sklearn.preprocessing     import LabelEncoder, MultiLabelBinarizer
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.pipeline          import Pipeline
from sklearn.model_selection   import cross_val_score
from sklearn.metrics           import mean_absolute_error, accuracy_score

MODELS_DIR = Path(__file__).parent.parent / "models"
MODELS_DIR.mkdir(exist_ok=True)

CSV = Path(__file__).parent.parent / "Indian_Fresher_Salary_Skills_2025.csv"


# ── Feature engineering helpers ───────────────────────────────────────────

TOP_SKILLS = [
    "python","machine learning","sql","aws","react","docker","kubernetes",
    "data science","deep learning","javascript","power bi","tableau","java",
    "tensorflow","pytorch","nlp","generative ai","linux","excel","mongodb",
    "git","fastapi","django","flask","spark","typescript","nodejs",
]

def _load_df():
    df = pd.read_csv(CSV)
    df.columns = [c.lower().strip() for c in df.columns]
    return df

def _encode_features(df):
    """Build feature matrix X from raw dataframe."""
    rows = []
    for _, r in df.iterrows():
        skill_str = str(r.get("skills","")).lower()
        row = {}
        # Multi-hot skills
        for sk in TOP_SKILLS:
            row[f"sk_{sk.replace(' ','_')}"] = int(sk in skill_str)
        # Categorical
        row["remote"]               = int(r.get("remote", 0) or 0)
        row["aptitude_test"]        = int(r.get("aptitude_test", 0) or 0)
        row["coding_test"]          = int(r.get("coding_test", 0) or 0)
        row["internship_experience"]= int(r.get("internship_experience", 0) or 0)
        row["interview_count"]      = float(r.get("interview_count", 1) or 1)
        row["selection_rounds"]     = float(r.get("selection_rounds", 2) or 2)
        row["experience_required"]  = float(r.get("experience_required", 0) or 0)
        # Degree OHE
        for d in ["b.tech","mba","bca","m.tech","b.sc","mca"]:
            row[f"deg_{d.replace('.','').replace(' ','_')}"] = int(str(r.get("degree","")).lower() == d)
        # Work type OHE
        for wt in ["full-time","internship","part-time","contract"]:
            row[f"wt_{wt.replace('-','_')}"] = int(str(r.get("work_type","")).lower() == wt)
        # Company type OHE
        for ct in ["product-based","service-based","startup","mnc"]:
            row[f"ct_{ct.replace('-','_')}"] = int(str(r.get("company_type","")).lower() == ct)
        rows.append(row)
    return pd.DataFrame(rows).fillna(0)


def encode_user_input(skills, city="", degree="B.Tech",
                       work_type="Full-Time", company_type="Product-Based",
                       remote=False, aptitude_test=True, coding_test=True,
                       internship_experience=True, interview_count=2,
                       selection_rounds=3, experience_required=0):
    """Build a single feature row for inference."""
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
        row[f"deg_{d.replace('.','').replace(' ','_')}"] = int(degree.lower() == d)
    for wt in ["full-time","internship","part-time","contract"]:
        row[f"wt_{wt.replace('-','_')}"] = int(work_type.lower() == wt)
    for ct in ["product-based","service-based","startup","mnc"]:
        row[f"ct_{ct.replace('-','_')}"] = int(company_type.lower() == ct)
    return pd.DataFrame([row])


# ── Model 1: Salary Predictor ─────────────────────────────────────────────

def train_salary_model(df, X):
    y = df["salary_lpa"].fillna(df["salary_lpa"].median())
    model = GradientBoostingRegressor(
        n_estimators=200, max_depth=4, learning_rate=0.08,
        subsample=0.8, random_state=42
    )
    scores = cross_val_score(model, X, y, cv=5, scoring="r2")
    model.fit(X, y)
    preds = model.predict(X)
    mae   = mean_absolute_error(y, preds)
    print(f"  Salary Model  | R² (cv): {scores.mean():.3f} ± {scores.std():.3f} | MAE: {mae:.2f} LPA")
    return model, list(X.columns), float(scores.mean()), float(mae)


# ── Model 2: Offer Predictor ──────────────────────────────────────────────

def train_offer_model(df, X):
    y = df["offer_made"].fillna(0).astype(int)
    model = RandomForestClassifier(
        n_estimators=200, max_depth=8, min_samples_leaf=3,
        class_weight="balanced", random_state=42
    )
    scores = cross_val_score(model, X, y, cv=5, scoring="accuracy")
    model.fit(X, y)
    acc = accuracy_score(y, model.predict(X))
    print(f"  Offer Model   | Acc (cv): {scores.mean():.3f} ± {scores.std():.3f} | Train acc: {acc:.3f}")
    return model, float(scores.mean())


# ── Model 3: Demand Forecast (Ridge per skill) ────────────────────────────

def _make_time_features(n_months, start_year=2023):
    """Build time feature matrix for n_months starting from start_year."""
    rows = []
    for i in range(n_months):
        month_in_year = (i % 12) + 1
        rows.append({
            "idx":   i,
            "sin12": np.sin(2*np.pi*month_in_year/12),
            "cos12": np.cos(2*np.pi*month_in_year/12),
            "sin6":  np.sin(2*np.pi*month_in_year/6),
            "cos6":  np.cos(2*np.pi*month_in_year/6),
            "year":  start_year + i // 12,
        })
    return pd.DataFrame(rows)

def train_demand_models(df):
    YEAR_GROWTH = {2023: 0.70, 2024: 1.00, 2025: 1.42}
    skills_col = "skills"
    year_col   = "graduation_year"
    rng = np.random.default_rng(42)
    records = []
    for yr, grp in df.groupby(year_col):
        mult = YEAR_GROWTH.get(int(yr), 1.0)
        for i_m in range(12):
            month_in_year = i_m + 1
            for skill in TOP_SKILLS:
                import re
                count = int(grp[skills_col].astype(str).str.contains(
                    r'\b'+re.escape(skill)+r'\b', case=False, regex=True, na=False).sum())
                base = max(2, count)
                seasonal = 1 + 0.15*np.sin(2*np.pi*month_in_year/12)
                noise    = rng.uniform(0.92,1.08)
                demand   = max(1, int(base*mult*seasonal*noise))
                records.append({"skill":skill,"month_idx": (int(yr)-2023)*12+i_m,
                                 "month_in_year":month_in_year, "year":int(yr), "demand":demand})
    hist_df = pd.DataFrame(records)

    skill_models = {}
    for skill in TOP_SKILLS:
        sub = hist_df[hist_df["skill"]==skill].sort_values("month_idx")
        X = pd.DataFrame({
            "idx":   sub["month_idx"],
            "sin12": np.sin(2*np.pi*sub["month_in_year"]/12),
            "cos12": np.cos(2*np.pi*sub["month_in_year"]/12),
            "sin6":  np.sin(2*np.pi*sub["month_in_year"]/6),
            "cos6":  np.cos(2*np.pi*sub["month_in_year"]/6),
            "year":  sub["year"],
        })
        y = sub["demand"].values
        m = Ridge(alpha=1.0)
        m.fit(X, y)
        residuals = y - m.predict(X)
        skill_models[skill] = {
            "model":    m,
            "std":      float(np.std(residuals)),
            "last_idx": int(sub["month_idx"].max()),
            "last_demand": float(sub["demand"].iloc[-1]),
        }
    print(f"  Demand Models | Trained Ridge regression for {len(skill_models)} skills")
    return skill_models


# ── Model 4: Skill Ranker (TF-IDF) ───────────────────────────────────────

def train_skill_ranker(df):
    docs = df["skills"].fillna("").astype(str).str.lower().tolist()
    # Also add role-based skill docs
    role_docs = (df["role"].fillna("").astype(str) + " " +
                 df["primary_skill"].fillna("").astype(str)).str.lower().tolist()
    all_docs = docs + role_docs
    vec = TfidfVectorizer(
        analyzer="word", token_pattern=r"[a-z][a-z ]+",
        ngram_range=(1,2), max_features=500, min_df=1,
    )
    vec.fit(all_docs)
    print(f"  Skill Ranker  | TF-IDF vocab size: {len(vec.vocabulary_)}")
    return vec


# ── Main trainer ──────────────────────────────────────────────────────────

def train_all():
    print("Loading dataset…")
    df = _load_df()
    print(f"Dataset: {len(df)} rows")

    print("Engineering features…")
    X = _encode_features(df)
    feature_cols = list(X.columns)

    print("Training models:")
    sal_model, feat_cols, sal_r2, sal_mae = train_salary_model(df, X)
    off_model, off_acc  = train_offer_model(df, X)
    demand_models       = train_demand_models(df)
    skill_vec           = train_skill_ranker(df)

    print("Saving models…")
    joblib.dump({
        "model":    sal_model,
        "features": feat_cols,
        "r2":       sal_r2,
        "mae":      sal_mae,
    }, MODELS_DIR / "salary_model.pkl")

    joblib.dump({
        "model":    off_model,
        "features": feat_cols,
        "accuracy": off_acc,
    }, MODELS_DIR / "offer_model.pkl")

    joblib.dump(demand_models, MODELS_DIR / "demand_models.pkl")
    joblib.dump(skill_vec,     MODELS_DIR / "skill_vectorizer.pkl")

    print(f"\n✅ All models saved to {MODELS_DIR}")
    return {
        "salary_r2":    sal_r2,
        "salary_mae":   sal_mae,
        "offer_acc":    off_acc,
        "skills_trained": len(demand_models),
    }


if __name__ == "__main__":
    train_all()
