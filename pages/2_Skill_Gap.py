import streamlit as st
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from modules.ui import init_page
from modules.data_loader  import load_linkedin_dataset, get_top_skills_from_dataset
from modules.skill_gap    import analyse_skill_gap
from modules.resume_parser import categorize_skills
import plotly.graph_objects as go
import plotly.express as px
import pandas as pd


def _hex_to_rgba(hex_color: str, alpha: float = 0.15) -> str:
    """Convert a #RRGGBB hex colour to an rgba() string safe for Plotly."""
    h = hex_color.lstrip("#")
    r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    return f"rgba({r},{g},{b},{alpha})"

init_page("Skill Gap · WIS", "🎯")

# ── Page header ────────────────────────────────────────────────────────────
st.markdown("""
<div class="section-header">
    <span style="font-size:1.8rem">🎯</span>
    <h2>Skill Gap Intelligence</h2>
</div>
<p style="color:#94a3b8; margin-bottom:1.8rem;">
    Your skills vs the real job market. Pinpoint exactly what to learn next
    to maximise your career value.
</p>
""", unsafe_allow_html=True)

# ── Guard: need resume ─────────────────────────────────────────────────────
if not st.session_state.get("resume_uploaded"):
    st.warning("⚠️ Please upload your resume on the **Resume Analysis** page first.")
    st.stop()

resume_skills = st.session_state.extracted_skills

# ── Load dataset ───────────────────────────────────────────────────────────
with st.spinner("📊 Loading LinkedIn job market data…"):
    df = load_linkedin_dataset()
    if st.session_state.get("market_skills") is None:
        market_skills = get_top_skills_from_dataset(df, top_n=40)
        st.session_state.market_skills = market_skills
    else:
        market_skills = st.session_state.market_skills

# ── Run gap analysis ───────────────────────────────────────────────────────
gap = analyse_skill_gap(resume_skills, market_skills)

# ── Top metrics ────────────────────────────────────────────────────────────
col1, col2, col3, col4 = st.columns(4)
coverage_pct = round(len(gap["strong_skills"]) / max(len(resume_skills), 1) * 100)
col1.metric("Your Skills",        len(resume_skills))
col2.metric("Market-Matched ✅",  len(gap["strong_skills"]))
col3.metric("Gaps to Fill 🔴",    len(gap["missing_skills"]))
col4.metric("Market Coverage",    f"{coverage_pct}%")

st.markdown("<br>", unsafe_allow_html=True)

# ── Radar chart + bar chart ────────────────────────────────────────────────
left, right = st.columns(2)

with left:
    st.markdown("#### 🕸 You vs Market — Skill Radar")
    radar_df = gap["radar_data"]
    if not radar_df.empty:
        skills_list = radar_df["Skill"].tolist()
        fig_radar = go.Figure()
        for col_name, color in [("You", "#6366f1"), ("Market Demand", "#06b6d4")]:
            fig_radar.add_trace(go.Scatterpolar(
                r     = radar_df[col_name].tolist() + [radar_df[col_name].tolist()[0]],
                theta = skills_list + [skills_list[0]],
                fill  = "toself",
                name  = col_name,
                line  = dict(color=color, width=2),
                fillcolor = _hex_to_rgba(color, 0.15) if color.startswith("#") else color,
            ))
        fig_radar.update_layout(
            polar=dict(
                bgcolor="rgba(0,0,0,0)",
                radialaxis=dict(visible=True, range=[0,100], gridcolor="rgba(255,255,255,0.1)",
                                tickfont=dict(color="#64748b", size=9)),
                angularaxis=dict(gridcolor="rgba(255,255,255,0.1)", tickfont=dict(color="#94a3b8", size=10)),
            ),
            showlegend=True,
            legend=dict(font=dict(color="#94a3b8")),
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor ="rgba(0,0,0,0)",
            font_color   ="#94a3b8",
            margin=dict(t=30, b=20),
            height=380,
        )
        st.plotly_chart(fig_radar, use_container_width=True)

with right:
    st.markdown("#### 📊 Top Market Skills (LinkedIn Data)")
    top_bar = market_skills.head(15).reset_index()
    top_bar.columns = ["Skill", "Demand"]
    top_bar["In Resume"] = top_bar["Skill"].apply(lambda s: "✅ You Have It" if s in resume_skills else "❌ Missing")

    fig_bar = px.bar(
        top_bar, x="Demand", y="Skill", orientation="h",
        color="In Resume",
        color_discrete_map={"✅ You Have It": "#10b981", "❌ Missing": "#6366f1"},
    )
    fig_bar.update_layout(
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor ="rgba(0,0,0,0)",
        font_color   ="#94a3b8",
        legend=dict(font=dict(color="#94a3b8"), bgcolor="rgba(0,0,0,0)"),
        yaxis=dict(categoryorder="total ascending", tickfont=dict(size=11)),
        xaxis=dict(gridcolor="rgba(255,255,255,0.06)"),
        margin=dict(t=20, b=20, l=10),
        height=380,
    )
    st.plotly_chart(fig_bar, use_container_width=True)

st.markdown("---")

# ── Skill Status Cards ─────────────────────────────────────────────────────
sc1, sc2, sc3 = st.columns(3)

def skill_box(title, skills_list, bg, border, color, icon):
    badges = " ".join(f'<span class="skill-badge {color}">{s}</span>' for s in skills_list) or \
             f'<span style="color:#64748b;font-size:0.85rem;">None found</span>'
    st.markdown(f"""
    <div style="background:{bg}; border:1px solid {border}; border-radius:14px; 
                padding:1.2rem 1.4rem; height:100%;">
        <div style="font-size:0.78rem; font-weight:700; text-transform:uppercase;
                    letter-spacing:0.1em; margin-bottom:10px; color:{border.replace('0.3','0.9')};">
            {icon} {title}
        </div>
        <div>{badges}</div>
    </div>
    """, unsafe_allow_html=True)

with sc1:
    skill_box("✅ Strong Skills", gap["strong_skills"],
              "rgba(16,185,129,0.07)", "rgba(16,185,129,0.3)", "green", "🟢")
with sc2:
    skill_box("⚠️ Weak / Partial", gap["weak_skills"],
              "rgba(245,158,11,0.07)", "rgba(245,158,11,0.3)", "amber", "🟡")
with sc3:
    skill_box("❌ Missing Skills", gap["missing_skills"],
              "rgba(239,68,68,0.07)", "rgba(239,68,68,0.3)", "red", "🔴")

st.markdown("<br>", unsafe_allow_html=True)

# ── Recommendations ────────────────────────────────────────────────────────
st.markdown("### 🚀 Personalised Learning Roadmap")
st.caption("Prioritised by market urgency — start from the top!")

recs = gap["recommendations"]
if not recs:
    st.success("🎉 You have all the top market skills! Keep sharpening your expertise.")
else:
    priority_order = ["🔥 Hot & Urgent", "📈 High Growth", "✅ Core Essentials", "normal"]
    recs_sorted = sorted(recs, key=lambda r: priority_order.index(r["priority"])
                          if r["priority"] in priority_order else 99)

    for rec in recs_sorted:
        p = rec["priority"]
        if p == "🔥 Hot & Urgent":
            pill_cls, pill_lbl = "pill-hot",    "🔥 HOT"
        elif p == "📈 High Growth":
            pill_cls, pill_lbl = "pill-growth", "📈 GROWTH"
        else:
            pill_cls, pill_lbl = "pill-normal", "✅ ESSENTIAL"

        in_resume_note = (
            '<span style="color:#fcd34d;font-size:0.78rem;"> ⚠ You have this — strengthen it</span>'
            if rec["in_resume"] else ""
        )

        st.markdown(f"""
        <div class="rec-card">
            <span class="rec-pill {pill_cls}">{pill_lbl}</span>
            <div style="flex:1;">
                <span style="font-weight:600; color:#e2e8f0; text-transform:capitalize;">
                    {rec['skill']}
                </span>
                {in_resume_note}
            </div>
            <a href="{rec['url']}" target="_blank"
               style="font-size:0.82rem; color:#6366f1; text-decoration:none; 
                      white-space:nowrap; font-weight:500;">
                📚 {rec['resource']} →
            </a>
        </div>
        """, unsafe_allow_html=True)

st.markdown("<br>", unsafe_allow_html=True)

# ── Match score gauge ──────────────────────────────────────────────────────
st.markdown("### 🏆 Overall Market-Readiness Score")
total_top = len(market_skills.head(20))
matched   = len([s for s in resume_skills if s in market_skills.head(20).index])
score     = int(matched / total_top * 100)

fig_gauge = go.Figure(go.Indicator(
    mode  = "gauge+number+delta",
    value = score,
    delta = {"reference": 50, "suffix": "%"},
    number= {"suffix": "%", "font": {"size": 48, "color": "#f1f5f9"}},
    gauge = {
        "axis": {"range": [0, 100], "tickcolor": "#64748b"},
        "bar":  {"color": "#6366f1"},
        "steps": [
            {"range": [0,  40], "color": "rgba(239,68,68,0.2)"},
            {"range": [40, 70], "color": "rgba(245,158,11,0.2)"},
            {"range": [70,100], "color": "rgba(16,185,129,0.2)"},
        ],
        "threshold": {
            "line":  {"color": "#06b6d4", "width": 3},
            "thickness": 0.8,
            "value": 70,
        },
        "bgcolor": "rgba(0,0,0,0)",
    },
    title = {"text": "Market Readiness", "font": {"color": "#94a3b8", "size": 14}},
))
fig_gauge.update_layout(
    paper_bgcolor="rgba(0,0,0,0)",
    font_color   ="#94a3b8",
    height=260,
    margin=dict(t=30, b=10),
)
st.plotly_chart(fig_gauge, use_container_width=True)

if score >= 70:
    st.success("🎉 **Excellent!** You're highly aligned with current market demands.")
elif score >= 40:
    st.info("📈 **Good progress!** Focus on the 🔥 Hot & Urgent skills to boost your score.")
else:
    st.warning("⚡ **Time to skill up!** Start with Core Essentials, then tackle High Growth areas.")
