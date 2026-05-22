import streamlit as st
import os

def init_page(title: str, icon: str):
    """
    Set page config, inject global CSS, and render the shared sidebar.
    """
    st.set_page_config(
        page_title=title,
        page_icon=icon,
        layout="wide",
        initial_sidebar_state="expanded",
    )

    # ── Inject global CSS ──────────────────────────────────────────────────
    here = os.path.dirname(os.path.abspath(__file__))
    css_path = os.path.join(here, "..", "assets", "style.css")
    if os.path.exists(css_path):
        with open(css_path) as f:
            st.markdown(f"<style>{f.read()}</style>", unsafe_allow_html=True)

    # ── Initialize session state ───────────────────────────────────────────
    if "resume_text"       not in st.session_state: st.session_state.resume_text       = None
    if "extracted_skills"  not in st.session_state: st.session_state.extracted_skills  = []
    if "resume_uploaded"   not in st.session_state: st.session_state.resume_uploaded   = False
    if "linkedin_df"       not in st.session_state: st.session_state.linkedin_df       = None
    if "market_skills"     not in st.session_state: st.session_state.market_skills     = None
    if "api_mode"          not in st.session_state: st.session_state.api_mode          = "sandbox"
    if "api_key"           not in st.session_state: st.session_state.api_key           = ""

    # ── Render shared Sidebar ──────────────────────────────────────────────
    with st.sidebar:
        st.markdown("""
        <div style="text-align:center; padding: 1rem 0 1.5rem;">
            <div style="font-size:2.8rem; margin-bottom:8px;">🧠</div>
            <div style="font-size:1.1rem; font-weight:700; 
                        background:linear-gradient(135deg,#6366f1,#06b6d4);
                        -webkit-background-clip:text; -webkit-text-fill-color:transparent;
                        background-clip:text;">
                Workforce Intelligence
            </div>
            <div style="font-size:0.78rem; color:#64748b; margin-top:4px;">
                AI-powered Career Analytics
            </div>
        </div>
        """, unsafe_allow_html=True)

        st.markdown("---")

        # API Configuration Panel
        st.markdown("<b style='color:#94a3b8;font-size:0.85rem;'>⚙️ API Connection Settings</b>", unsafe_allow_html=True)
        api_mode = st.radio(
            "Data Source Mode",
            options=["sandbox", "live"],
            format_func=lambda x: "📦 Sandbox Mode (Instant)" if x == "sandbox" else "🌐 Live JSearch API",
            index=0 if st.session_state.api_mode == "sandbox" else 1,
            label_visibility="collapsed",
            key="global_api_mode_selector"
        )
        st.session_state.api_mode = api_mode

        if api_mode == "live":
            custom_key = st.text_input(
                "JSearch API Key",
                value=st.session_state.api_key,
                type="password",
                placeholder="Using default key if empty...",
                help="Paste your RapidAPI JSearch Key here. Leave empty to use system default.",
                key="global_api_key_input"
            )
            st.session_state.api_key = custom_key
            st.warning("⚠️ Live API calls can be slow or rate-limited.")
        else:
            st.success("🟢 Sandbox Fallback (Instant)")

        st.markdown("---")

        # Status indicators
        if st.session_state.resume_uploaded:
            skill_count = len(st.session_state.extracted_skills)
            st.markdown(f"""
            <div style="background:rgba(16,185,129,0.12); border:1px solid rgba(16,185,129,0.3);
                        border-radius:10px; padding:12px 14px; margin-bottom:12px;">
                <div style="color:#6ee7b7; font-weight:600; font-size:0.85rem;">✅ Resume Loaded</div>
                <div style="color:#94a3b8; font-size:0.78rem; margin-top:4px;">
                    {skill_count} skills extracted
                </div>
            </div>
            """, unsafe_allow_html=True)
        else:
            st.markdown("""
            <div style="background:rgba(245,158,11,0.1); border:1px solid rgba(245,158,11,0.3);
                        border-radius:10px; padding:12px 14px; margin-bottom:12px;">
                <div style="color:#fcd34d; font-weight:600; font-size:0.85rem;">⚠️ No Resume</div>
                <div style="color:#94a3b8; font-size:0.78rem; margin-top:4px;">
                    Upload on the Analysis page
                </div>
            </div>
            """, unsafe_allow_html=True)

        st.markdown("---")
        st.markdown("""
        <div style="color:#64748b; font-size:0.76rem; line-height:1.7;">
            <b style="color:#94a3b8;">Navigation</b><br>
            📄 <b>Resume Analysis</b> — Upload & parse<br>
            🎯 <b>Skill Gap</b> — Market comparison<br>
            📈 <b>Forecasting</b> — Future trends
        </div>
        """, unsafe_allow_html=True)

        st.markdown("---")
        st.markdown("""
        <div style="color:#64748b; font-size:0.72rem; text-align:center; padding-top:0.5rem;">
            Powered by JSearch API &<br>LinkedIn Job Postings Dataset
        </div>
        """, unsafe_allow_html=True)
