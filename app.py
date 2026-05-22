import streamlit as st
from modules.ui import init_page

init_page("Workforce Intelligence System", "🧠")


# ── Landing hero ───────────────────────────────────────────────────────────
st.markdown("""
<div class="hero-banner">
    <div class="hero-title">Workforce Intelligence System</div>
    <div class="hero-subtitle">
        Upload your resume → extract skills → discover open roles → identify gaps →
        forecast the future of your career with AI-powered analytics.
    </div>
</div>
""", unsafe_allow_html=True)

# ── Feature cards ──────────────────────────────────────────────────────────
col1, col2, col3 = st.columns(3)

cards = [
    ("📄", "Resume Analysis",
     "Upload your PDF resume. We extract 100+ technical skills automatically using NLP pattern matching.",
     "#6366f1"),
    ("🎯", "Skill Gap Intelligence",
     "Compare your skills against real LinkedIn market demand. Get prioritised improvement roadmaps.",
     "#06b6d4"),
    ("📈", "Demand Forecasting",
     "See 12-month skill demand forecasts derived from thousands of LinkedIn job postings.",
     "#10b981"),
]

for col, (icon, title, desc, color) in zip([col1, col2, col3], cards):
    with col:
        st.markdown(f"""
        <div style="background:rgba(255,255,255,0.03); border:1px solid rgba(255,255,255,0.07);
                    border-radius:16px; padding:1.8rem 1.4rem; height:100%;
                    border-top:3px solid {color}; transition:all 0.25s;">
            <div style="font-size:2.2rem; margin-bottom:10px;">{icon}</div>
            <div style="font-size:1rem; font-weight:700; color:#f1f5f9; margin-bottom:8px;">{title}</div>
            <div style="font-size:0.85rem; color:#94a3b8; line-height:1.6;">{desc}</div>
        </div>
        """, unsafe_allow_html=True)

st.markdown("<br>", unsafe_allow_html=True)
st.info("👈 **Get started** — navigate to **Resume Analysis** in the sidebar to upload your resume.")
