import streamlit as st
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from modules.ui import init_page
from modules.data_loader   import load_linkedin_dataset, get_monthly_skill_demand
from modules.forecaster    import (
    forecast_skill_demand, get_growth_ranking,
    get_salary_trends, get_role_demand, get_city_demand,
    train_salary_model, predict_salary_lpa, explain_salary_impact,
)
from modules.market_pulse  import (
    fetch_live_counts_batch, fetch_salary_batch, fetch_trending_jobs,
)
import plotly.express as px
import plotly.graph_objects as go
import pandas as pd
import numpy as np


def _to_rgba(color: str, alpha: float = 0.08) -> str:
    if color.startswith("#"):
        h = color.lstrip("#")
        r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
        return f"rgba({r},{g},{b},{alpha})"
    if color.startswith("rgb("):
        return color.replace("rgb(", "rgba(").replace(")", f",{alpha})")
    return color


DARK_LAYOUT = dict(
    paper_bgcolor="rgba(0,0,0,0)",
    plot_bgcolor ="rgba(0,0,0,0)",
    font_color   ="rgba(148,163,184,1)",
    legend=dict(bgcolor="rgba(0,0,0,0)", font=dict(size=11)),
    margin=dict(t=40, b=30, l=10, r=10),
)
GRID = dict(gridcolor="rgba(255,255,255,0.06)", zerolinecolor="rgba(255,255,255,0.06)")

# ── Page config ────────────────────────────────────────────────────────────
init_page("Forecasting · WIS", "📈")

# ── Page header ────────────────────────────────────────────────────────────
st.markdown("""
<div class="section-header">
    <span style="font-size:1.8rem">📈</span>
    <h2>Skill Demand Forecasting</h2>
</div>
<p style="color:#94a3b8; margin-bottom:1.4rem;">
    Multi-dimensional analytics powered by the <b>Indian Fresher Salary &amp; Skills 2025</b> dataset
    <b>+</b> <span style="color:#6366f1;">live JSearch API</span> market data.
    Forecasts are anchored with real-time job counts.
</p>
""", unsafe_allow_html=True)

# ── Load data ──────────────────────────────────────────────────────────────
with st.spinner("📊 Loading dataset…"):
    raw_df     = load_linkedin_dataset()
    monthly_df = get_monthly_skill_demand(raw_df)

if monthly_df.empty:
    st.error("Could not build time-series data.")
    st.stop()

all_skills = sorted(monthly_df["Skill"].unique().tolist())

# ── Summary metrics from raw dataset ──────────────────────────────────────
total_jobs  = len(raw_df)
avg_salary  = raw_df["salary_lpa"].mean() if "salary_lpa" in raw_df.columns else 0
top_city    = raw_df["city"].mode()[0] if "city" in raw_df.columns else "N/A"
top_role    = raw_df["role"].mode()[0] if "role" in raw_df.columns else "N/A"

m1, m2, m3, m4 = st.columns(4)
m1.metric("📋 Total Job Records",  f"{total_jobs:,}")
m2.metric("💰 Avg Salary (LPA)",   f"₹{avg_salary:.2f}")
m3.metric("🏙️ Top Hiring City",    top_city)
m4.metric("🎯 Most In-Demand Role", top_role.split()[0] if top_role != "N/A" else "N/A")

st.markdown("<br>", unsafe_allow_html=True)

# ── Tabs ───────────────────────────────────────────────────────────────────
tab1, tab2, tab3, tab4, tab5 = st.tabs([
    "🔮 Skill Demand Forecast",
    "💰 Salary Benchmarks",
    "🎯 Role & City Insights",
    "📊 Growth Ranking",
    "🌐 Live Market Pulse",
])


# ══════════════════════════════════════════════════════════════════════════
# TAB 1 — Skill Demand Forecast
# ══════════════════════════════════════════════════════════════════════════
with tab1:
    st.markdown("#### Configure Forecast")
    col_a, col_b = st.columns([3, 1])
    with col_a:
        resume_skills  = st.session_state.get("extracted_skills", [])
        default_skills = [s for s in resume_skills if s in all_skills][:5] or all_skills[:5]
        selected_skills = st.multiselect(
            "Select skills to forecast",
            options=all_skills,
            default=default_skills,
            key="fcast_skills",
        )
    with col_b:
        fcast_months = st.slider("Months ahead", 6, 24, 12, key="fcast_m")

    if not selected_skills:
        st.info("Select at least one skill above.")
        st.stop()

    with st.spinner("⚙️ Running polynomial forecast with seasonality…"):
        fcast_df = forecast_skill_demand(monthly_df, selected_skills, periods=fcast_months)

    colors = px.colors.qualitative.Bold
    fig = go.Figure()

    for i, skill in enumerate(selected_skills):
        color = colors[i % len(colors)]
        rgba  = _to_rgba(color, 0.12)

        hist  = fcast_df[(fcast_df["Skill"] == skill) & (fcast_df["Type"] == "Historical")]
        fore  = fcast_df[(fcast_df["Skill"] == skill) & (fcast_df["Type"] == "Forecast")]

        # Historical line + markers
        if not hist.empty:
            fig.add_trace(go.Scatter(
                x=hist["Month"], y=hist["Demand"],
                name=f"{skill.title()}",
                mode="lines+markers",
                line=dict(color=color, width=2.5),
                marker=dict(size=4, color=color),
                legendgroup=skill,
                hovertemplate=f"<b>{skill.title()}</b><br>%{{x|%b %Y}}<br>Demand: %{{y:.0f}}<extra></extra>",
            ))

        # Forecast line (dashed)
        if not fore.empty:
            fig.add_trace(go.Scatter(
                x=fore["Month"], y=fore["Demand"],
                name=f"{skill.title()} (forecast)",
                mode="lines",
                line=dict(color=color, width=2.5, dash="dot"),
                legendgroup=skill,
                showlegend=False,
                hovertemplate=f"<b>{skill.title()} — Forecast</b><br>%{{x|%b %Y}}<br>Predicted: %{{y:.0f}}<extra></extra>",
            ))

            # 90% confidence band
            fig.add_trace(go.Scatter(
                x=pd.concat([fore["Month"], fore["Month"][::-1]]),
                y=pd.concat([fore["Upper"], fore["Lower"][::-1]]),
                fill="toself",
                fillcolor=rgba,
                line=dict(width=0),
                showlegend=False,
                legendgroup=skill,
                hoverinfo="skip",
            ))

    # ── Overlay LIVE JSearch counts as star markers ────────────────────────────
    with st.spinner("🌐 Fetching live job counts from JSearch API…"):
        live_df = fetch_live_counts_batch(selected_skills)

    if not live_df.empty:
        # Place the live marker at the most recent forecast month
        latest_fcast_month = fcast_df[fcast_df["Type"] == "Forecast"]["Month"].max()
        # Normalise live counts to the same scale as demand
        max_hist_demand = fcast_df[fcast_df["Type"]=="Historical"]["Demand"].max() or 1
        max_live        = live_df["Live_Count"].max() or 1
        scale_factor    = max_hist_demand / max_live

        for i, (_, lrow) in enumerate(live_df.iterrows()):
            skill  = lrow["Skill"]
            color  = colors[i % len(colors)]
            scaled = lrow["Live_Count"] * scale_factor
            fig.add_trace(go.Scatter(
                x=[latest_fcast_month],
                y=[scaled],
                mode="markers",
                name=f"{skill.title()} (live API)",
                marker=dict(symbol="star", size=14, color=color,
                            line=dict(color="white", width=1.5)),
                legendgroup=skill,
                hovertemplate=(
                    f"<b>★ LIVE: {skill.title()}</b><br>"
                    f"JSearch count: {int(lrow['Live_Count'])} jobs<br>"
                    f"(scaled for chart: {scaled:.0f})"
                    "<extra></extra>"
                ),
            ))

    # Divider between historical and forecast
    split_x = str(monthly_df["Month"].max())
    fig.add_shape(
        type="line",
        x0=split_x, x1=split_x,
        y0=0, y1=1, yref="paper",
        line=dict(color="rgba(255,255,255,0.3)", dash="dash", width=1.5),
    )
    fig.add_annotation(
        x=split_x, y=1.0, yref="paper",
        text=" ◀ Historical  |  Forecast ▶",
        showarrow=False,
        font=dict(color="#94a3b8", size=11),
        xanchor="center",
        bgcolor="rgba(15,20,35,0.7)",
        bordercolor="rgba(255,255,255,0.15)",
        borderwidth=1,
    )

    fig.update_layout(
        **DARK_LAYOUT,
        height=480,
        hovermode="x unified",
        xaxis=dict(title="Month", **GRID, tickformat="%b %Y"),
        yaxis=dict(title="Skill Demand (job count)", **GRID),
        title=dict(
            text="📊 Skill Demand: Historical + 90% Confidence Forecast",
            font=dict(size=14, color="#e2e8f0"),
        ),
    )
    st.plotly_chart(fig, use_container_width=True)

    # ── Per-skill forecast summary cards ──────────────────────────────────
    st.markdown("#### 📌 Forecast Snapshot — Next Month")
    cols = st.columns(min(len(selected_skills), 4))
    for i, skill in enumerate(selected_skills):
        fore_sub = fcast_df[(fcast_df["Skill"] == skill) & (fcast_df["Type"] == "Forecast")]
        hist_sub = fcast_df[(fcast_df["Skill"] == skill) & (fcast_df["Type"] == "Historical")]
        if fore_sub.empty:
            continue
        next_val = fore_sub.iloc[0]["Demand"]
        last_val = hist_sub.iloc[-1]["Demand"] if not hist_sub.empty else next_val
        delta    = next_val - last_val
        arrow    = "🟢 +" if delta >= 0 else "🔴 "
        with cols[i % 4]:
            st.markdown(f"""
            <div style="background:rgba(255,255,255,0.04);border:1px solid rgba(255,255,255,0.08);
                        border-radius:12px;padding:1rem 1.2rem;text-align:center;">
                <div style="font-size:0.75rem;color:#64748b;text-transform:uppercase;
                            letter-spacing:0.08em;margin-bottom:6px;">{skill.title()}</div>
                <div style="font-size:1.8rem;font-weight:800;color:#a5b4fc;">{next_val:.0f}</div>
                <div style="font-size:0.82rem;color:#94a3b8;margin-top:4px;">
                    {arrow}{abs(delta):.0f} vs last month
                </div>
            </div>
            """, unsafe_allow_html=True)


# ══════════════════════════════════════════════════════════════════════════
# TAB 2 — Salary Benchmarks
# ══════════════════════════════════════════════════════════════════════════
with tab2:
    # Side-by-side columns: left = Predictor form, right = Dataset averages
    col_pred, col_avg = st.columns([1, 1], gap="large")
    
    with col_pred:
        st.markdown("### 🔮 Interactive Salary Predictor")
        st.caption("Estimate fresher salary LPA using a Random Forest model trained on the dataset.")
        
        # Train model
        model, feat_names, uniq_skills, cat_cols = train_salary_model(raw_df)
        
        # Get unique values for selection boxes
        roles_list = sorted([r.title() for r in raw_df["role"].dropna().unique() if r.strip()])
        cities_list = sorted([c.title() for c in raw_df["city"].dropna().unique() if c.strip()])
        degrees_list = sorted([d.upper() for d in raw_df["degree"].dropna().unique() if d.strip()])
        
        # Form inputs
        with st.form("salary_predictor_form"):
            sel_role = st.selectbox("Job Role", roles_list, index=roles_list.index("Software Engineer") if "Software Engineer" in roles_list else 0)
            sel_degree = st.selectbox("Highest Degree", degrees_list, index=degrees_list.index("B.TECH") if "B.TECH" in degrees_list else 0)
            sel_city = st.selectbox("Job Location (City)", cities_list, index=cities_list.index("Bangalore") if "Bangalore" in cities_list else 0)
            
            st.markdown("<b style='font-size:0.85rem;color:#94a3b8;'>Work Preferences & Experience</b>", unsafe_allow_html=True)
            sel_intern = st.checkbox("Has Internship Experience?", value=True)
            sel_remote = st.checkbox("Remote Job Preference?", value=False)
            
            # Skills multiselect: default to matching skills from resume or top skills
            resume_skills = [s.lower().strip() for s in st.session_state.get("extracted_skills", [])]
            matching_default = [s.title() for s in resume_skills if s in uniq_skills]
            sel_skills = st.multiselect("Relevant Skills", [s.title() for s in uniq_skills], default=matching_default[:4])
            
            submit_pred = st.form_submit_button("⚡ Predict Expected Salary Range")
            
        if submit_pred:
            pred_lpa, std_dev = predict_salary_lpa(
                model, feat_names, uniq_skills,
                sel_role, sel_city, sel_degree, sel_intern, sel_remote, [s.lower() for s in sel_skills]
            )
            
            # Calculate range
            low_lpa = max(2.5, pred_lpa - 1.15 * std_dev)
            high_lpa = pred_lpa + 1.15 * std_dev
            
            # Display prediction results nicely
            st.markdown(f"""
            <div style="background: linear-gradient(135deg, rgba(99, 102, 241, 0.12) 0%, rgba(6, 182, 212, 0.12) 100%);
                        border: 1px solid rgba(99, 102, 241, 0.25); border-radius: 12px; padding: 1.2rem; text-align: center; margin-top: 1rem;">
                <div style="font-size: 0.8rem; color: #a5b4fc; text-transform: uppercase; letter-spacing: 0.08em; font-weight: 700; margin-bottom: 0.3rem;">Estimated Salary Range</div>
                <div style="font-size: 2.1rem; font-weight: 800; color: #f1f5f9; margin-bottom: 0.2rem;">
                    ₹{low_lpa:.2f} – ₹{high_lpa:.2f} LPA
                </div>
                <div style="font-size: 0.88rem; color: #94a3b8;">
                    Predicted Median: <b>₹{pred_lpa:.2f} LPA</b>
                </div>
            </div>
            """, unsafe_allow_html=True)
            
            # Explanations of factors
            impacts, baseline_pred, base_role, base_city, base_degree = explain_salary_impact(
                model, feat_names, uniq_skills,
                sel_role, sel_city, sel_degree, sel_intern, sel_remote, [s.lower() for s in sel_skills]
            )
            
            st.markdown("##### 🔍 Factor Breakdown")
            st.write(f"Deviation vs baseline fresher (*{base_role.title()}* in *{base_city.title()}*):")
            
            # Show role impact
            role_diff = impacts["role"]
            if role_diff != 0:
                sign = "+" if role_diff > 0 else ""
                color = "#34d399" if role_diff > 0 else "#f87171"
                st.markdown(f"💼 **Role ({sel_role})**: <span style='color:{color}; font-weight:600;'>{sign}₹{role_diff:.2f}L LPA</span>", unsafe_allow_html=True)
                
            # Show location impact
            city_diff = impacts["city"]
            if city_diff != 0:
                sign = "+" if city_diff > 0 else ""
                color = "#34d399" if city_diff > 0 else "#f87171"
                st.markdown(f"🏙️ **City ({sel_city})**: <span style='color:{color}; font-weight:600;'>{sign}₹{city_diff:.2f}L LPA</span>", unsafe_allow_html=True)
                
            # Show degree impact
            deg_diff = impacts["degree"]
            if deg_diff != 0:
                sign = "+" if deg_diff > 0 else ""
                color = "#34d399" if deg_diff > 0 else "#f87171"
                st.markdown(f"🎓 **Degree ({sel_degree})**: <span style='color:{color}; font-weight:600;'>{sign}₹{deg_diff:.2f}L LPA</span>", unsafe_allow_html=True)
                
            # Show internship impact
            intern_diff = impacts["internship"]
            if intern_diff != 0:
                sign = "+" if intern_diff > 0 else ""
                color = "#34d399" if intern_diff > 0 else "#f87171"
                st.markdown(f"📈 **Internship**: <span style='color:{color}; font-weight:600;'>{sign}₹{intern_diff:.2f}L LPA</span>", unsafe_allow_html=True)
                
            # Show remote impact
            remote_diff = impacts["remote"]
            if remote_diff != 0:
                sign = "+" if remote_diff > 0 else ""
                color = "#34d399" if remote_diff > 0 else "#f87171"
                st.markdown(f"🏠 **Remote Preference**: <span style='color:{color}; font-weight:600;'>{sign}₹{remote_diff:.2f}L LPA</span>", unsafe_allow_html=True)
                
            # Show skills impact
            skills_diff = impacts["skills_total"]
            if skills_diff != 0:
                sign = "+" if skills_diff > 0 else ""
                color = "#34d399" if skills_diff > 0 else "#f87171"
                st.markdown(f"⚡ **Combined Skills**: <span style='color:{color}; font-weight:600;'>{sign}₹{skills_diff:.2f}L LPA</span>", unsafe_allow_html=True)
                
                indiv_skills = impacts.get("skills_individual", {})
                for skill_name, s_diff in indiv_skills.items():
                    if s_diff != 0:
                        sign_s = "+" if s_diff > 0 else ""
                        color_s = "#34d399" if s_diff > 0 else "#f87171"
                        st.markdown(f"&nbsp;&nbsp;&nbsp;&nbsp;▪ *{skill_name.title()}*: <span style='color:{color_s};'>{sign_s}₹{s_diff:.2f}L LPA</span>", unsafe_allow_html=True)
        else:
            st.info("💡 Adjust values and click **Predict** to view your customized salary range and details of driving factors.")
            
    with col_avg:
        salary_df = get_salary_trends(raw_df)
        if salary_df.empty:
            st.warning("Salary data not available in dataset.")
        else:
            st.markdown("### 💰 Average Salary by Skill (LPA)")
            st.caption("Indian Fresher Market 2025 (Top 20 high-paying skills in dataset)")
            
            # Highlight resume skills
            resume_set = set(st.session_state.get("extracted_skills", []))
            salary_df["You Have It"] = salary_df["skill"].apply(
                lambda s: "✅ In Your Resume" if s in resume_set else "📋 Not in Resume"
            )
            
            fig_sal = px.bar(
                salary_df.sort_values("Avg LPA"),
                x="Avg LPA", y="Skill",
                orientation="h",
                color="You Have It",
                color_discrete_map={
                    "✅ In Your Resume": "#10b981",
                    "📋 Not in Resume":  "#6366f1",
                },
                error_x=salary_df.sort_values("Avg LPA")["Avg LPA"] - salary_df.sort_values("Avg LPA")["Median LPA"],
                text="Avg LPA",
                hover_data={"Median LPA": True, "Jobs": True},
            )
            fig_sal.update_traces(
                texttemplate="₹%{text:.1f}L",
                textposition="outside",
                textfont_color="#f1f5f9",
            )
            fig_sal.update_layout(
                **DARK_LAYOUT,
                height=460,
                xaxis=dict(title="Average Salary (LPA)", **GRID),
                yaxis=dict(title=""),
                margin=dict(t=20, b=20, l=10, r=10),
            )
            st.plotly_chart(fig_sal, use_container_width=True)
            
            # Box plot
            if "salary_lpa" in raw_df.columns and "primary_skill" in raw_df.columns:
                st.markdown("### 📦 Salary Distribution by Primary Skill")
                top_primary = raw_df["primary_skill"].value_counts().head(8).index.tolist()
                box_df = raw_df[raw_df["primary_skill"].isin(top_primary)]
                fig_box = px.box(
                    box_df, x="primary_skill", y="salary_lpa",
                    color="primary_skill",
                    color_discrete_sequence=px.colors.qualitative.Bold,
                    labels={"primary_skill": "Primary Skill", "salary_lpa": "Salary (LPA)"},
                )
                fig_box.update_layout(
                    **DARK_LAYOUT,
                    showlegend=False,
                    height=340,
                    xaxis=dict(title="Primary Skill", tickangle=-30),
                    yaxis=dict(title="Salary (LPA)", **GRID),
                    margin=dict(t=20, b=20, l=10, r=10),
                )
                st.plotly_chart(fig_box, use_container_width=True)


# ══════════════════════════════════════════════════════════════════════════
# TAB 3 — Role & City Insights
# ══════════════════════════════════════════════════════════════════════════
with tab3:
    left, right = st.columns(2)

    with left:
        st.markdown("#### 🎯 Top In-Demand Roles")
        role_df = get_role_demand(raw_df)
        if not role_df.empty:
            fig_role = px.bar(
                role_df.sort_values("Openings"),
                x="Openings", y="Role",
                orientation="h",
                color="Openings",
                color_continuous_scale=["#1e1b4b", "#6366f1", "#a5b4fc"],
                text="Openings",
            )
            fig_role.update_traces(textposition="outside", textfont_color="#f1f5f9")
            fig_role.update_layout(
                **DARK_LAYOUT,
                showlegend=False,
                height=440,
                xaxis=dict(**GRID),
                yaxis=dict(title=""),
                coloraxis_showscale=False,
                title=dict(text="Job Openings by Role",
                          font=dict(size=13, color="#e2e8f0")),
            )
            st.plotly_chart(fig_role, use_container_width=True)

    with right:
        st.markdown("#### 🏙️ Top Hiring Cities")
        city_df = get_city_demand(raw_df)
        if not city_df.empty:
            fig_city = px.pie(
                city_df,
                names="City", values="Openings",
                hole=0.5,
                color_discrete_sequence=px.colors.qualitative.Bold,
            )
            fig_city.update_traces(
                textfont_color="#f1f5f9",
                texttemplate="%{label}<br>%{percent}",
            )
            fig_city.update_layout(
                **DARK_LAYOUT,
                height=440,
                title=dict(text="Hiring Distribution by City",
                          font=dict(size=13, color="#e2e8f0")),
            )
            st.plotly_chart(fig_city, use_container_width=True)

    # Work type & remote breakdown
    if "work_type" in raw_df.columns or "remote" in raw_df.columns:
        st.markdown("#### ⚙️ Work Mode Breakdown")
        wl, wr = st.columns(2)

        with wl:
            if "work_type" in raw_df.columns:
                wt = raw_df["work_type"].value_counts().reset_index()
                wt.columns = ["Type", "Count"]
                fig_wt = px.pie(wt, names="Type", values="Count",
                                hole=0.45,
                                color_discrete_sequence=["#6366f1","#06b6d4","#10b981","#f59e0b"])
                fig_wt.update_layout(**DARK_LAYOUT, height=300,
                                     title=dict(text="Employment Type",
                                               font=dict(size=12,color="#e2e8f0")))
                st.plotly_chart(fig_wt, use_container_width=True)

        with wr:
            if "remote" in raw_df.columns:
                rem = raw_df["remote"].map({1: "Remote", 0: "On-site"}).value_counts().reset_index()
                rem.columns = ["Mode", "Count"]
                fig_rem = px.pie(rem, names="Mode", values="Count",
                                 hole=0.45,
                                 color_discrete_sequence=["#10b981","#6366f1"])
                fig_rem.update_layout(**DARK_LAYOUT, height=300,
                                      title=dict(text="Remote vs On-site",
                                                font=dict(size=12,color="#e2e8f0")))
                st.plotly_chart(fig_rem, use_container_width=True)

    # Salary by city
    if "city" in raw_df.columns and "salary_lpa" in raw_df.columns:
        st.markdown("#### 💵 Average Salary by City")
        city_sal = (
            raw_df.groupby("city")["salary_lpa"]
            .mean().reset_index()
            .rename(columns={"city": "City", "salary_lpa": "Avg LPA"})
            .sort_values("Avg LPA", ascending=False)
            .head(10)
        )
        fig_csal = px.bar(
            city_sal, x="City", y="Avg LPA",
            color="Avg LPA",
            color_continuous_scale=["#1e1b4b", "#6366f1", "#06b6d4"],
            text="Avg LPA",
        )
        fig_csal.update_traces(texttemplate="₹%{text:.1f}L", textposition="outside",
                               textfont_color="#f1f5f9")
        fig_csal.update_layout(
            **DARK_LAYOUT, height=340,
            coloraxis_showscale=False,
            xaxis=dict(tickangle=-30),
            yaxis=dict(title="Avg Salary (LPA)", **GRID),
            title=dict(text="City-wise Average Salary Offered",
                      font=dict(size=13, color="#e2e8f0")),
        )
        st.plotly_chart(fig_csal, use_container_width=True)

    # ── Selection Process Analytics Section ───────────────────────────────
    st.markdown("---")
    st.markdown("### 📋 Selection Process Analytics by Job Role")
    st.write("Understand the hiring filters (interviews, tests, selection rounds) for different fresher roles in India.")
    
    # Calculate selection metrics per role
    if all(col in raw_df.columns for col in ["role", "selection_rounds", "interview_count", "coding_test", "aptitude_test"]):
        # Group by role
        sel_stats = raw_df.groupby("role").agg({
            "selection_rounds": "mean",
            "interview_count": "mean",
            "coding_test": "mean",
            "aptitude_test": "mean",
            "job_id": "count"
        }).reset_index().rename(columns={"job_id": "Postings"})
        
        # Clean roles capitalization
        sel_stats["role"] = sel_stats["role"].str.title()
        
        # Plot 1: Average Rounds & Interviews
        fig_rounds = go.Figure()
        fig_rounds.add_trace(go.Bar(
            x=sel_stats["role"],
            y=sel_stats["selection_rounds"],
            name="Avg Selection Rounds",
            marker_color="#6366f1"
        ))
        fig_rounds.add_trace(go.Bar(
            x=sel_stats["role"],
            y=sel_stats["interview_count"],
            name="Avg Interviews",
            marker_color="#06b6d4"
        ))
        fig_rounds.update_layout(
            barmode="group",
            **DARK_LAYOUT,
            height=380,
            xaxis=dict(title="Job Role", tickangle=-30),
            yaxis=dict(title="Average Count", **GRID),
            title=dict(text="Average Selection Rounds & Interview Count by Role", font=dict(size=13, color="#e2e8f0"))
        )
        
        # Plot 2: Testing Ratios (Coding & Aptitude Test)
        sel_stats["Coding Test %"] = sel_stats["coding_test"] * 100
        sel_stats["Aptitude Test %"] = sel_stats["aptitude_test"] * 100
        
        fig_tests = go.Figure()
        fig_tests.add_trace(go.Bar(
            x=sel_stats["role"],
            y=sel_stats["Coding Test %"],
            name="Coding Test Required",
            marker_color="#10b981"
        ))
        fig_tests.add_trace(go.Bar(
            x=sel_stats["role"],
            y=sel_stats["Aptitude Test %"],
            name="Aptitude Test Required",
            marker_color="#f59e0b"
        ))
        fig_tests.update_layout(
            barmode="group",
            **DARK_LAYOUT,
            height=380,
            xaxis=dict(title="Job Role", tickangle=-30),
            yaxis=dict(title="Percentage (%)", range=[0, 100], **GRID),
            title=dict(text="Coding & Aptitude Test Requirements by Role", font=dict(size=13, color="#e2e8f0"))
        )
        
        col_rounds, col_tests = st.columns(2)
        with col_rounds:
            st.plotly_chart(fig_rounds, use_container_width=True)
        with col_tests:
            st.plotly_chart(fig_tests, use_container_width=True)
            
        st.markdown("""
        > [!TIP]
        > **Hiring Insight:** Technical roles like **AI/ML Engineer** and **Software Engineer** have the highest frequency of coding tests (often over 75%), whereas **Business Analyst** roles focus more heavily on aptitude testing and interview rounds.
        """)
    else:
        st.warning("⚠️ Selection process columns missing from the loaded dataset.")


# ══════════════════════════════════════════════════════════════════════════
# TAB 4 — Growth Ranking
# ══════════════════════════════════════════════════════════════════════════
with tab4:
    st.markdown("#### 📊 Skill Demand Growth Ranking")
    st.caption("Ranked by % growth from first half to second half of historical data · CAGR = Compound Annual Growth Rate")

    growth_df = get_growth_ranking(monthly_df)

    if not growth_df.empty:
        # Styled table
        def _style_row(val):
            if isinstance(val, (int, float)):
                if val >= 50:  return "color:#6ee7b7;font-weight:700"
                if val >= 20:  return "color:#fcd34d"
                if val < 0:    return "color:#fca5a5"
            return ""

        try:
            styled = growth_df.style.map(_style_row, subset=["Growth %", "CAGR %"])
        except AttributeError:
            styled = growth_df.style.applymap(_style_row, subset=["Growth %", "CAGR %"])

        st.dataframe(styled, use_container_width=True, height=420, hide_index=True)

        # Waterfall-style growth chart
        st.markdown("#### 🏅 Growth % Visualised")
        fig_g = px.bar(
            growth_df.sort_values("Growth %", ascending=True).tail(15),
            x="Growth %", y="Skill",
            orientation="h",
            color="Growth %",
            color_continuous_scale=["#ef4444", "#f59e0b", "#10b981"],
            text="Growth %",
        )
        fig_g.update_traces(texttemplate="%{text:.1f}%", textposition="outside",
                            textfont_color="#f1f5f9")
        fig_g.update_layout(
            **DARK_LAYOUT,
            height=480,
            xaxis=dict(title="Demand Growth %", **GRID),
            yaxis=dict(title=""),
            coloraxis_showscale=False,
            title=dict(text="Top Skills by Demand Growth %",
                      font=dict(size=13, color="#e2e8f0")),
        )
        st.plotly_chart(fig_g, use_container_width=True)

        # Heatmap: skill × month
        st.markdown("#### 🌡️ Monthly Demand Heatmap")
        resume_skills = st.session_state.get("extracted_skills", [])
        heat_skills   = [s for s in resume_skills if s in all_skills] or all_skills[:10]

        heatmap_data = (
            monthly_df[monthly_df["Skill"].isin(heat_skills)]
            .pivot_table(index="Skill", columns="Month", values="Demand", aggfunc="sum")
            .fillna(0)
        )
        if not heatmap_data.empty:
            heatmap_data.columns = [
                pd.to_datetime(c).strftime("%b %y") for c in heatmap_data.columns
            ]
            fig_heat = px.imshow(
                heatmap_data,
                color_continuous_scale=["#0a0e1a", "#3730a3", "#6366f1", "#06b6d4"],
                aspect="auto",
                labels=dict(x="Month", y="Skill", color="Demand"),
                text_auto=False,
            )
            fig_heat.update_layout(
                **DARK_LAYOUT,
                height=max(260, len(heat_skills) * 42),
                xaxis=dict(tickangle=-45, tickfont=dict(size=9)),
                yaxis=dict(tickfont=dict(size=10)),
                title=dict(text="Skill Demand Intensity Over Time",
                          font=dict(size=13, color="#e2e8f0")),
            )
            st.plotly_chart(fig_heat, use_container_width=True)


# ════════════════════════════════════════════════════════════════════════════
# TAB 5 — Live Market Pulse (JSearch API)
# ════════════════════════════════════════════════════════════════════════════
with tab5:
    st.markdown("""
    <div style="background:linear-gradient(135deg,rgba(99,102,241,0.12),rgba(6,182,212,0.08));
                border:1px solid rgba(99,102,241,0.3);border-radius:14px;padding:1.2rem 1.6rem;
                margin-bottom:1.5rem;">
        <div style="font-size:1rem;font-weight:700;color:#e2e8f0;margin-bottom:4px;">
            🌐 Real-Time JSearch Market Intelligence
        </div>
        <div style="font-size:0.85rem;color:#94a3b8;">
            Live data fetched from <b style="color:#6366f1;">JSearch API</b> (RapidAPI).
            Results are cached for 30 minutes. Shows real job counts, salary estimates,
            and latest postings from the live internet.
        </div>
    </div>
    """, unsafe_allow_html=True)

    # ── Section 1: Live job counts per skill ────────────────────────────────
    st.markdown("### 📊 Live Job Counts per Skill")
    st.caption("Scraped from JSearch right now — shows how many postings exist for each skill")

    pulse_skills = all_skills[:10]
    with st.spinner("🔄 Fetching live counts from JSearch…"):
        pulse_df = fetch_live_counts_batch(pulse_skills)

    if not pulse_df.empty and pulse_df["Live_Count"].sum() > 0:
        pulse_df = pulse_df.sort_values("Live_Count", ascending=False)
        pulse_df["Skill_Title"] = pulse_df["Skill"].str.title()

        fig_pulse = px.bar(
            pulse_df, x="Live_Count", y="Skill_Title",
            orientation="h",
            color="Live_Count",
            color_continuous_scale=["#1e1b4b", "#6366f1", "#06b6d4"],
            text="Live_Count",
            labels={"Live_Count": "Live Job Count", "Skill_Title": "Skill"},
        )
        fig_pulse.update_traces(
            texttemplate="%{text:,} jobs",
            textposition="outside",
            textfont_color="#f1f5f9",
        )
        fig_pulse.update_layout(
            **DARK_LAYOUT,
            height=380,
            coloraxis_showscale=False,
            xaxis=dict(title="Live Job Postings (JSearch)", **GRID),
            yaxis=dict(title=""),
            title=dict(text="🌐 Real-Time Skill Demand from JSearch API",
                      font=dict(size=13, color="#e2e8f0")),
        )
        st.plotly_chart(fig_pulse, use_container_width=True)
    else:
        st.info("⚠️ Live job count API returned zero results. The market may be rate-limited — try again in a moment.")

    st.markdown("---")

    # ── Section 2: Estimated Salary from JSearch ───────────────────────────
    st.markdown("### 💵 Estimated Salary by Role (JSearch)")
    st.caption("Uses JSearch /estimated-salary endpoint — freshers (<3 years exp) in India")

    top_roles = []
    if "role" in raw_df.columns:
        top_roles = raw_df["role"].value_counts().head(8).index.tolist()

    if top_roles:
        with st.spinner("💰 Fetching salary estimates…"):
            sal_api_df = fetch_salary_batch(top_roles)

        if not sal_api_df.empty and sal_api_df["Median"].sum() > 0:
            # Build a range bar chart
            fig_sal_api = go.Figure()
            for _, row in sal_api_df.iterrows():
                fig_sal_api.add_trace(go.Scatter(
                    x=[row["Role"], row["Role"]],
                    y=[row["Min"], row["Max"]],
                    mode="lines",
                    line=dict(color="rgba(99,102,241,0.4)", width=10),
                    showlegend=False,
                    hoverinfo="skip",
                ))
                fig_sal_api.add_trace(go.Scatter(
                    x=[row["Role"]],
                    y=[row["Median"]],
                    mode="markers",
                    marker=dict(symbol="diamond", size=12, color="#06b6d4",
                               line=dict(color="white", width=1.5)),
                    name="Median",
                    showlegend=(_ == sal_api_df.index[0]),
                    hovertemplate=(
                        f"<b>{row['Role']}</b><br>"
                        f"Min: {row['Currency']} {row['Min']:,.0f}<br>"
                        f"Median: {row['Currency']} {row['Median']:,.0f}<br>"
                        f"Max: {row['Currency']} {row['Max']:,.0f}"
                        "<extra></extra>"
                    ),
                ))
            fig_sal_api.update_layout(
                **DARK_LAYOUT,
                height=400,
                xaxis=dict(tickangle=-30, title="Role"),
                yaxis=dict(title="Estimated Salary (Annual)", **GRID),
                title=dict(text="Salary Range by Role — Bar = Min–Max ◆ = Median",
                          font=dict(size=13, color="#e2e8f0")),
                showlegend=True,
            )
            st.plotly_chart(fig_sal_api, use_container_width=True)
        else:
            st.info("⚠️ JSearch salary API returned no data for these roles. The endpoint may not have India-specific data for all roles.")
    else:
        st.info("Upload a resume on Resume Analysis to personalise this section.")

    st.markdown("---")

    # ── Section 3: Trending Job Postings RIGHT NOW ──────────────────────
    st.markdown("### 🔥 Trending Jobs Right Now")
    st.caption("Latest postings from the past 30 days via JSearch")

    search_query = st.text_input(
        "🔍 Search query",
        value="software engineer jobs India",
        key="pulse_search",
    )
    if st.button("🟢 Fetch Live Postings", key="pulse_btn"):
        with st.spinner(f"Fetching '{search_query}'…"):
            trending = fetch_trending_jobs(search_query, num_pages=2)

        if trending.empty:
            st.warning("No results returned. Try a different query.")
        else:
            st.success(f"Found **{len(trending)}** live postings.")
            for _, row in trending.iterrows():
                st.markdown(f"""
                <div class="job-card">
                    <div class="job-title">{row['Title']}</div>
                    <div class="job-company">🏢 {row['Company']}</div>
                    <div class="job-meta">
                        {'📍 ' + row['Location'] if row['Location'] else ''}
                        {'&nbsp;&nbsp;|&nbsp;&nbsp;⏱ ' + row['Type'] if row['Type'] != 'N/A' else ''}
                        {'&nbsp;&nbsp;|&nbsp;&nbsp;📅 ' + row['Posted'] if row['Posted'] != 'N/A' else ''}
                    </div>
                    <a href="{row['Link']}" target="_blank" class="job-apply-btn">Apply Now →</a>
                </div>
                """, unsafe_allow_html=True)
