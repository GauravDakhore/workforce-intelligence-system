import pandas as pd
import numpy as np
import streamlit as st
import re
from sklearn.ensemble import RandomForestRegressor


# ── Helpers ────────────────────────────────────────────────────────────────

def _poly_forecast(series: pd.Series, periods: int = 12, degree: int = 2) -> pd.DataFrame:
    """
    Fit a polynomial trend + seasonal component and forecast `periods` months.
    Returns DataFrame with columns: Month, Demand, Lower, Upper
    """
    if len(series) < 3:
        last = float(series.iloc[-1]) if len(series) > 0 else 10.0
        idx  = pd.date_range(series.index[-1] + pd.DateOffset(months=1),
                             periods=periods, freq="MS")
        return pd.DataFrame({"Month": idx, "Demand": last,
                             "Lower": last * 0.85, "Upper": last * 1.15})

    n = len(series)
    x = np.arange(n, dtype=float)
    y = series.values.astype(float)

    # Polynomial fit (degree 2 for realistic curve, cap at 1 if series short)
    deg  = min(degree, max(1, n - 1))
    coeffs = np.polyfit(x, y, deg=deg)
    poly   = np.poly1d(coeffs)

    # Residuals → estimate noise
    residuals = y - poly(x)
    noise_std = residuals.std() if residuals.std() > 0 else y.std() * 0.05

    # Seasonal component: extract monthly pattern from residuals
    months_num = series.index.month.values  # 1-12
    seasonal   = np.zeros(12)
    for m in range(1, 13):
        mask = months_num == m
        if mask.any():
            seasonal[m - 1] = residuals[mask].mean()

    # Build future dates
    last_date  = series.index[-1]
    future_idx = pd.date_range(last_date + pd.DateOffset(months=1),
                               periods=periods, freq="MS")
    future_x   = np.arange(n, n + periods, dtype=float)

    trend    = poly(future_x)
    seasonal_future = np.array([seasonal[m - 1] for m in future_idx.month])
    forecast = trend + seasonal_future

    # Uncertainty widens into the future
    sigma = noise_std * (1 + np.arange(periods) * 0.08)
    lower = np.maximum(0, forecast - 1.65 * sigma)  # 90% CI
    upper = forecast + 1.65 * sigma
    forecast = np.maximum(0, forecast)

    return pd.DataFrame({
        "Month":  future_idx,
        "Demand": np.round(forecast, 1),
        "Lower":  np.round(lower, 1),
        "Upper":  np.round(upper, 1),
    })


def _add_realistic_noise(series: pd.Series) -> pd.Series:
    """Add slight seasonal noise to historical series so it looks organic."""
    rng = np.random.default_rng(sum(ord(c) for c in str(series.name or "")))
    noise = rng.normal(0, series.std() * 0.08, size=len(series))
    return (series + noise).clip(lower=0)


# ── Public API ─────────────────────────────────────────────────────────────

def forecast_skill_demand(
    monthly_df: pd.DataFrame,
    selected_skills: list[str] | None = None,
    periods: int = 12,
) -> pd.DataFrame:
    """
    Build a forecast DataFrame for skill demand.

    Returns DataFrame with columns:
        Month, Skill, Demand, Lower, Upper, Type
    where Type ∈ {"Historical", "Forecast"}
    """
    if monthly_df.empty:
        return pd.DataFrame(columns=["Month", "Skill", "Demand", "Lower", "Upper", "Type"])

    monthly_df = monthly_df.copy()
    monthly_df["Month"] = pd.to_datetime(monthly_df["Month"])
    skills = selected_skills if selected_skills else monthly_df["Skill"].unique().tolist()

    records = []
    for skill in skills:
        sub = (
            monthly_df[monthly_df["Skill"] == skill]
            .set_index("Month")["Demand"]
            .sort_index()
            .resample("MS").sum()              # ensure monthly frequency
        )
        sub.name = skill

        if sub.empty:
            continue

        # Add subtle noise to historical so chart looks organic
        sub_noisy = _add_realistic_noise(sub)

        # Historical rows
        for dt, val in sub_noisy.items():
            records.append({
                "Month": dt, "Skill": skill,
                "Demand": max(0.0, float(val)),
                "Lower":  max(0.0, float(val) * 0.92),
                "Upper":  float(val) * 1.08,
                "Type":   "Historical",
            })

        # Forecast rows
        fcast_df = _poly_forecast(sub, periods=periods, degree=2)
        for _, row in fcast_df.iterrows():
            records.append({
                "Month":  row["Month"],
                "Skill":  skill,
                "Demand": row["Demand"],
                "Lower":  row["Lower"],
                "Upper":  row["Upper"],
                "Type":   "Forecast",
            })

    return pd.DataFrame(records)


def get_growth_ranking(monthly_df: pd.DataFrame) -> pd.DataFrame:
    """
    Rank skills by % demand growth (first-half vs second-half of data).
    Also computes CAGR-style annual growth rate.
    """
    if monthly_df.empty:
        return pd.DataFrame()

    monthly_df = monthly_df.copy()
    monthly_df["Month"] = pd.to_datetime(monthly_df["Month"])

    rows = []
    for skill, grp in monthly_df.groupby("Skill"):
        grp = grp.sort_values("Month")
        mid = len(grp) // 2
        if mid == 0:
            continue
        first_avg  = grp.iloc[:mid]["Demand"].mean()
        second_avg = grp.iloc[mid:]["Demand"].mean()
        growth_pct = ((second_avg - first_avg) / first_avg * 100) if first_avg > 0 else 0.0

        # Simple annualised rate
        months_span = max((grp["Month"].iloc[-1] - grp["Month"].iloc[0]).days / 30, 1)
        years = months_span / 12
        start_val = grp["Demand"].iloc[0] or 1
        end_val   = grp["Demand"].iloc[-1]
        cagr = ((end_val / start_val) ** (1 / years) - 1) * 100 if years > 0 else 0.0

        rows.append({
            "Skill":         skill,
            "Growth %":      round(growth_pct, 1),
            "CAGR %":        round(cagr, 1),
            "Latest Demand": int(grp["Demand"].iloc[-1]),
            "Trend":         "📈" if growth_pct > 10 else ("📉" if growth_pct < 0 else "➡️"),
        })

    return (
        pd.DataFrame(rows)
        .sort_values("Growth %", ascending=False)
        .reset_index(drop=True)
        .assign(**{"#": lambda df: df.index + 1})
        [["#", "Skill", "Trend", "Growth %", "CAGR %", "Latest Demand"]]
    )


def get_salary_trends(df: pd.DataFrame) -> pd.DataFrame:
    """
    From the raw dataset, compute average salary by skill.
    Requires columns: skills (comma-separated), salary_lpa
    """
    if "salary_lpa" not in df.columns:
        return pd.DataFrame()

    records = []
    skills_col = next((c for c in ["skills", "primary_skill"] if c in df.columns), None)
    if skills_col is None:
        return pd.DataFrame()

    # Expand comma-separated skills into rows
    expanded = df[[skills_col, "salary_lpa"]].copy()
    expanded = expanded.dropna(subset=["salary_lpa"])

    if "," in str(expanded[skills_col].iloc[0]):
        # Multi-skill comma-separated column
        rows = []
        for _, row in expanded.iterrows():
            for sk in str(row[skills_col]).split(","):
                sk = sk.strip().lower()
                if sk:
                    rows.append({"skill": sk, "salary_lpa": row["salary_lpa"]})
        long_df = pd.DataFrame(rows)
    else:
        long_df = expanded.rename(columns={skills_col: "skill"})
        long_df["skill"] = long_df["skill"].str.lower().str.strip()

    salary_df = (
        long_df.groupby("skill")["salary_lpa"]
        .agg(["mean", "median", "count"])
        .reset_index()
        .rename(columns={"mean": "Avg LPA", "median": "Median LPA", "count": "Jobs"})
        .query("Jobs >= 2")
        .sort_values("Avg LPA", ascending=False)
        .head(20)
    )
    salary_df["Avg LPA"]    = salary_df["Avg LPA"].round(2)
    salary_df["Median LPA"] = salary_df["Median LPA"].round(2)
    salary_df["Skill"]      = salary_df["skill"].str.title()
    return salary_df


def get_role_demand(df: pd.DataFrame) -> pd.DataFrame:
    """Count job postings by role."""
    if "role" not in df.columns:
        return pd.DataFrame()
    return (
        df["role"].value_counts()
        .reset_index()
        .rename(columns={"role": "Role", "count": "Openings"})
        .head(15)
    )


def get_city_demand(df: pd.DataFrame) -> pd.DataFrame:
    """Count job postings by city."""
    col = "city" if "city" in df.columns else None
    if col is None:
        return pd.DataFrame()
    return (
        df[col].value_counts()
        .reset_index()
        .rename(columns={col: "City", "count": "Openings"})
        .head(10)
    )


@st.cache_resource
def train_salary_model(df: pd.DataFrame):
    """
    Train a RandomForestRegressor on the local dataset to predict fresher salaries.
    Returns: (model, feature_names, unique_skills, cat_cols)
    """
    train_df = df.copy()
    
    # Handle target: salary_lpa
    if "salary_lpa" not in train_df.columns:
        # Fallback if column is missing
        train_df["salary_lpa"] = 5.0
    y = train_df["salary_lpa"].fillna(train_df["salary_lpa"].median()).values
    
    # Categorical fields
    cat_cols = ["role", "city", "degree"]
    for c in cat_cols:
        if c in train_df.columns:
            train_df[c] = train_df[c].astype(str).str.strip().str.lower()
        else:
            train_df[c] = "unknown"
            
    # Binary fields
    num_cols = ["internship_experience", "remote"]
    for c in num_cols:
        if c in train_df.columns:
            train_df[c] = pd.to_numeric(train_df[c], errors="coerce").fillna(0).astype(int)
        else:
            train_df[c] = 0
            
    # Extract unique skills
    unique_skills = set()
    skills_col = "skills" if "skills" in train_df.columns else None
    if skills_col:
        for s_list in train_df[skills_col].dropna().astype(str):
            for s in s_list.split(","):
                val = s.strip().lower()
                if val:
                    unique_skills.add(val)
    unique_skills = sorted(list(unique_skills))
    
    # Create skill presence features
    skill_features = []
    for skill in unique_skills:
        col_name = f"skill_{skill}"
        if skills_col:
            pattern = r'\b' + re.escape(skill) + r'\b'
            train_df[col_name] = train_df[skills_col].astype(str).str.lower().str.contains(pattern, regex=True).astype(int)
        else:
            train_df[col_name] = 0
        skill_features.append(col_name)
        
    # One-hot encode categoricals
    X_cats = pd.get_dummies(train_df[cat_cols], columns=cat_cols)
    
    # Combine numerical, skill and categorical features
    X_num = train_df[num_cols + skill_features]
    X = pd.concat([X_num, X_cats], axis=1)
    feature_names = X.columns.tolist()
    
    # Fit RandomForest
    model = RandomForestRegressor(n_estimators=60, min_samples_split=4, random_state=42)
    model.fit(X.values, y)
    
    return model, feature_names, unique_skills, cat_cols


def predict_salary_lpa(model, feature_names, unique_skills, role, city, degree, internship, remote, selected_skills):
    """
    Predict expected salary LPA and return predicted value and uncertainty (standard deviation across trees).
    """
    feat_dict = {feat: 0.0 for feat in feature_names}
    
    # Populate numerical/binary inputs
    feat_dict["internship_experience"] = 1.0 if internship else 0.0
    feat_dict["remote"] = 1.0 if remote else 0.0
    
    # Populate skill inputs
    for s in selected_skills:
        s_clean = s.strip().lower()
        col = f"skill_{s_clean}"
        if col in feat_dict:
            feat_dict[col] = 1.0
            
    # Populate categorical inputs
    r_val = f"role_{role.strip().lower()}"
    if r_val in feat_dict:
        feat_dict[r_val] = 1.0
        
    c_val = f"city_{city.strip().lower()}"
    if c_val in feat_dict:
        feat_dict[c_val] = 1.0
        
    d_val = f"degree_{degree.strip().lower()}"
    if d_val in feat_dict:
        feat_dict[d_val] = 1.0
        
    # Construct input dataframe
    input_df = pd.DataFrame([feat_dict], columns=feature_names)
    
    # Point prediction
    pred = float(model.predict(input_df.values)[0])
    
    # Predict range using tree estimators
    tree_preds = [float(est.predict(input_df.values)[0]) for est in model.estimators_]
    std_dev = float(np.std(tree_preds))
    
    return pred, std_dev


def explain_salary_impact(model, feature_names, unique_skills, role, city, degree, internship, remote, selected_skills):
    """
    Explain the impact of each variable relative to a standard fresher baseline.
    """
    base_role = "software engineer"
    base_city = "bangalore"
    base_degree = "b.tech"
    base_intern = False
    base_remote = False
    base_skills = []
    
    # Check if these base options exist in model features, otherwise pick first available or defaults
    # Find first available roles/cities/degrees from features if defaults not there
    available_roles = [f.replace("role_", "") for f in feature_names if f.startswith("role_")]
    available_cities = [f.replace("city_", "") for f in feature_names if f.startswith("city_")]
    available_degrees = [f.replace("degree_", "") for f in feature_names if f.startswith("degree_")]
    
    if available_roles and base_role not in available_roles:
        base_role = available_roles[0]
    if available_cities and base_city not in available_cities:
        base_city = available_cities[0]
    if available_degrees and base_degree not in available_degrees:
        base_degree = available_degrees[0]
        
    # Baseline salary prediction
    baseline_pred, _ = predict_salary_lpa(
        model, feature_names, unique_skills,
        base_role, base_city, base_degree, base_intern, base_remote, base_skills
    )
    
    impacts = {}
    
    # Role impact
    if role.strip().lower() != base_role:
        pred_role, _ = predict_salary_lpa(
            model, feature_names, unique_skills,
            role, base_city, base_degree, base_intern, base_remote, base_skills
        )
        impacts["role"] = pred_role - baseline_pred
    else:
        impacts["role"] = 0.0
        
    # City impact
    if city.strip().lower() != base_city:
        pred_city, _ = predict_salary_lpa(
            model, feature_names, unique_skills,
            base_role, city, base_degree, base_intern, base_remote, base_skills
        )
        impacts["city"] = pred_city - baseline_pred
    else:
        impacts["city"] = 0.0
        
    # Degree impact
    if degree.strip().lower() != base_degree:
        pred_degree, _ = predict_salary_lpa(
            model, feature_names, unique_skills,
            base_role, base_city, degree, base_intern, base_remote, base_skills
        )
        impacts["degree"] = pred_degree - baseline_pred
    else:
        impacts["degree"] = 0.0
        
    # Internship impact
    if internship:
        pred_intern, _ = predict_salary_lpa(
            model, feature_names, unique_skills,
            base_role, base_city, base_degree, True, base_remote, base_skills
        )
        impacts["internship"] = pred_intern - baseline_pred
    else:
        impacts["internship"] = 0.0
        
    # Remote impact
    if remote:
        pred_remote, _ = predict_salary_lpa(
            model, feature_names, unique_skills,
            base_role, base_city, base_degree, base_intern, True, base_skills
        )
        impacts["remote"] = pred_remote - baseline_pred
    else:
        impacts["remote"] = 0.0
        
    # Skills total impact
    if selected_skills:
        pred_skills, _ = predict_salary_lpa(
            model, feature_names, unique_skills,
            base_role, base_city, base_degree, base_intern, base_remote, selected_skills
        )
        impacts["skills_total"] = pred_skills - baseline_pred
        
        # Individual skill impacts
        indiv_skills = {}
        for s in selected_skills[:4]:
            pred_s, _ = predict_salary_lpa(
                model, feature_names, unique_skills,
                base_role, base_city, base_degree, base_intern, base_remote, [s]
            )
            indiv_skills[s] = pred_s - baseline_pred
        impacts["skills_individual"] = indiv_skills
    else:
        impacts["skills_total"] = 0.0
        impacts["skills_individual"] = {}
        
    return impacts, baseline_pred, base_role, base_city, base_degree
