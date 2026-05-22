import streamlit as st
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from modules.ui import init_page
from modules.resume_parser import extract_text_from_pdf, extract_skills, categorize_skills
from modules.job_fetcher   import fetch_jobs, fetch_jobs_multi
import plotly.express as px
import pandas as pd

init_page("Resume Analysis · WIS", "📄")


# ── Job card renderer (defined FIRST so it can be called anywhere below) ───
def _render_job_cards(df: pd.DataFrame):
    if df.empty:
        st.warning("No jobs to display.")
        return
    for _, row in df.iterrows():
        title    = row.get("Title",       "N/A")
        company  = row.get("Company",     "N/A")
        location = row.get("Location",    "")
        jtype    = row.get("Job Type",    "")
        salary   = row.get("Salary",      "")
        posted   = row.get("Posted",      "")
        desc     = row.get("Description", "")
        link     = row.get("Apply Link",  "#")

        skill_tag = ""
        if "Skill" in row and row["Skill"]:
            skill_tag = (
                f'<span style="background:rgba(99,102,241,0.18);color:#a5b4fc;'
                f'padding:2px 9px;border-radius:999px;font-size:0.75rem;">'
                f'{row["Skill"]}</span>'
            )

        meta_parts = []
        if location: meta_parts.append(f"📍 {location}")
        if jtype:    meta_parts.append(f"⏱ {jtype}")
        if salary and salary != "Not disclosed": meta_parts.append(f"💰 {salary}")
        if posted and posted != "N/A":           meta_parts.append(f"📅 {posted}")
        meta_str = "&nbsp;&nbsp;|&nbsp;&nbsp;".join(meta_parts)

        desc_html = (
            f'<div style="color:#94a3b8;font-size:0.82rem;margin-top:8px;line-height:1.5;">'
            f'{desc}</div>'
            if desc else ""
        )

        st.markdown(f"""
        <div class="job-card">
            <div class="job-title">{title} {skill_tag}</div>
            <div class="job-company">🏢 {company}</div>
            <div class="job-meta">{meta_str}</div>
            {desc_html}
            <a href="{link}" target="_blank" class="job-apply-btn">Apply Now →</a>
        </div>
        """, unsafe_allow_html=True)


# ── Page Header ───────────────────────────────────────────────────────────
st.markdown("""
<div class="section-header">
    <span style="font-size:1.8rem">📄</span>
    <h2>Resume Analysis</h2>
</div>
<p style="color:#94a3b8; margin-bottom:1.8rem;">
    Upload your PDF resume or paste your resume text. We'll extract every technical skill and surface job opportunities matching your profile.
</p>
""", unsafe_allow_html=True)

# ── Input Choice ───────────────────────────────────────────────────────────
input_method = st.radio(
    "Choose how to input your resume:",
    options=["📄 Upload PDF Resume", "📝 Paste Resume Text"],
    horizontal=True,
    label_visibility="collapsed"
)

text = None
skills = []

if input_method == "📄 Upload PDF Resume":
    uploaded_file = st.file_uploader(
        "Drop your Resume PDF here or click to browse",
        type=["pdf"],
        label_visibility="visible",
    )
    if uploaded_file:
        with st.spinner("🔍 Parsing resume…"):
            text   = extract_text_from_pdf(uploaded_file)
            skills = extract_skills(text)
else:
    resume_text_input = st.text_area(
        "Paste your resume text or LinkedIn profile details here:",
        height=180,
        placeholder="Paste technical skills, projects, or experience text here to scan...",
        label_visibility="visible"
    )
    if resume_text_input:
        with st.spinner("🔍 Parsing text…"):
            text = resume_text_input
            skills = extract_skills(text)

if text and skills:
    st.session_state.resume_text      = text
    st.session_state.extracted_skills = skills
    st.session_state.resume_uploaded  = True
    # Clear cached market skills so gap page re-runs
    st.session_state.market_skills = None

    st.success(f"✅ Resume parsed! Found **{len(skills)}** skills.")
    st.markdown("<br>", unsafe_allow_html=True)

    cat_map    = categorize_skills(skills)
    word_count = len(text.split())

    # ── Metrics ────────────────────────────────────────────────────────────
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Total Skills",   len(skills))
    m2.metric("Categories",     len(cat_map))
    m3.metric("Resume Words",   f"{word_count:,}")
    m4.metric("AI/ML Skills",   len(cat_map.get("AI / ML / Data Science", [])))
    st.markdown("<br>", unsafe_allow_html=True)

    # ── Skill Badges ───────────────────────────────────────────────────────
    st.markdown("### 🏷️ Extracted Skills")
    if not skills:
        st.warning("No skills detected in your resume. Try a more detailed PDF.")
    else:
        for category, cat_skills in cat_map.items():
            badge_html = "".join(
                f'<span class="skill-badge">{s}</span>' for s in sorted(cat_skills)
            )
            st.markdown(f"""
            <div style="margin-bottom:1.2rem;">
                <div style="font-size:0.78rem; font-weight:700; text-transform:uppercase;
                            letter-spacing:0.1em; color:#64748b; margin-bottom:6px;">
                    {category}
                </div>
                <div>{badge_html}</div>
            </div>
            """, unsafe_allow_html=True)

    # ── Skill Distribution Donut ───────────────────────────────────────────
    st.markdown("<br>", unsafe_allow_html=True)
    st.markdown("### 📊 Skill Distribution")
    donut_data = pd.DataFrame([
        {"Category": cat, "Count": len(s)} for cat, s in cat_map.items()
    ])
    fig_donut = px.pie(
        donut_data, names="Category", values="Count",
        hole=0.55,
        color_discrete_sequence=px.colors.qualitative.Bold,
    )
    fig_donut.update_layout(
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor ="rgba(0,0,0,0)",
        font_color   ="#94a3b8",
        legend=dict(font=dict(size=11)),
        margin=dict(t=30, b=10),
    )
    fig_donut.update_traces(textfont_color="#f1f5f9")
    st.plotly_chart(fig_donut, use_container_width=True)

    st.markdown("---")

    # ── Live Job Search ────────────────────────────────────────────────────
    st.markdown("### 💼 Live Job Listings")
    st.caption("Powered by JSearch API — real-time postings")

    tab1, tab2 = st.tabs(["🔍 Search by Skill", "🌐 Search All Top Skills"])

    with tab1:
        col_sel, col_btn = st.columns([3, 1])
        with col_sel:
            selected_skill = st.selectbox(
                "Select a skill to search jobs",
                options=skills,
                key="single_skill_select",
            )
        with col_btn:
            st.markdown("<br>", unsafe_allow_html=True)
            search_single = st.button("🔎 Search Jobs", key="btn_single")

        if search_single:
            with st.spinner(f"Fetching jobs for **{selected_skill}**…"):
                jobs_df = fetch_jobs(selected_skill)
            if jobs_df.empty:
                st.warning("No jobs found. Try a different skill or check API key.")
            else:
                st.markdown(f"**{len(jobs_df)} jobs found for `{selected_skill}`**")
                _render_job_cards(jobs_df)

    with tab2:
        n_slider = min(8, len(skills))
        if n_slider < 2:
            st.info("Upload a resume with more skills to use multi-skill search.")
        else:
            top_n = st.slider("How many top skills to search?", 2, n_slider, min(3, n_slider), key="multi_n")
            if st.button("🔎 Search Top Skills", key="btn_multi"):
                top_skills = skills[:top_n]
                with st.spinner(f"Fetching jobs for: {', '.join(top_skills)}…"):
                    multi_df = fetch_jobs_multi(top_skills)
                if multi_df.empty:
                    st.warning("No jobs found. Check your API key or try fewer skills.")
                else:
                    st.markdown(f"**{len(multi_df)} unique jobs found across {top_n} skills**")
                    avail_skills = sorted(multi_df["Skill"].unique().tolist()) \
                        if "Skill" in multi_df.columns else []
                    if avail_skills:
                        chosen = st.multiselect(
                            "Filter by skill", avail_skills, default=avail_skills, key="ms_filter"
                        )
                        multi_df = multi_df[multi_df["Skill"].isin(chosen)]
                    _render_job_cards(multi_df)

# ── No file: show placeholder or session resume ────────────────────────────
elif st.session_state.resume_uploaded:
    skills  = st.session_state.extracted_skills
    cat_map = categorize_skills(skills)

    st.info("✅ Resume already loaded from session. Re-upload to refresh.")
    st.markdown("### 🏷️ Extracted Skills")
    for category, cat_skills in cat_map.items():
        badge_html = "".join(f'<span class="skill-badge">{s}</span>' for s in sorted(cat_skills))
        st.markdown(f"""
        <div style="margin-bottom:1.2rem;">
            <div style="font-size:0.78rem; font-weight:700; text-transform:uppercase;
                        letter-spacing:0.1em; color:#64748b; margin-bottom:6px;">{category}</div>
            <div>{badge_html}</div>
        </div>
        """, unsafe_allow_html=True)

    st.markdown("---")
    st.markdown("### 💼 Live Job Listings")
    selected_skill = st.selectbox("Select skill to search", skills, key="session_skill_select")
    if st.button("🔎 Search Jobs", key="session_btn"):
        with st.spinner(f"Fetching jobs for **{selected_skill}**…"):
            jobs_df = fetch_jobs(selected_skill)
        _render_job_cards(jobs_df)

else:
    st.markdown("""
    <div style="text-align:center; padding:4rem 2rem;
                background:rgba(255,255,255,0.02); border:2px dashed rgba(99,102,241,0.3);
                border-radius:20px; margin-top:1rem;">
        <div style="font-size:4rem; margin-bottom:1rem;">📑</div>
        <div style="font-size:1.2rem; font-weight:600; color:#e2e8f0; margin-bottom:8px;">
            No Resume Uploaded Yet
        </div>
        <div style="color:#64748b; font-size:0.9rem;">
            Upload a PDF above to extract your skills and find matching jobs.
        </div>
    </div>
    """, unsafe_allow_html=True)
