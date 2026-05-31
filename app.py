"""
app.py
------
AI Job Agent — Phase 1 + Phase 2
Resume parsing + Job search + AI matching in one Streamlit UI.
"""

import json
import os
import tempfile
from pathlib import Path

import streamlit as st

st.set_page_config(
    page_title="AI Job Agent",
    page_icon="🎯",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown("""
<style>
    .stApp { background-color: #0f1117; }
    .skill-badge {
        display: inline-block;
        background: #1e2433;
        border: 1px solid #2d3550;
        color: #a8b4d8;
        padding: 3px 10px;
        border-radius: 20px;
        font-size: 0.78rem;
        margin: 2px;
    }
    .job-card {
        background: #161b28;
        border: 1px solid #2d3550;
        border-radius: 10px;
        padding: 16px 20px;
        margin-bottom: 12px;
    }
    .score-high { color: #4fc7a4; font-weight: 700; font-size: 1.3rem; }
    .score-mid  { color: #f7c94f; font-weight: 700; font-size: 1.3rem; }
    .score-low  { color: #f76f6f; font-weight: 700; font-size: 1.3rem; }
    .source-badge {
        display: inline-block;
        padding: 2px 10px;
        border-radius: 20px;
        font-size: 0.72rem;
        font-weight: 600;
        margin-left: 8px;
    }
    .src-linkedin { background: #1e3a5f; color: #5ba3f5; }
    .src-indeed   { background: #2d2147; color: #a07cff; }
    .src-naukri   { background: #1f3323; color: #5ec97a; }
    .src-adzuna   { background: #3d2020; color: #f78a6f; }
</style>
""", unsafe_allow_html=True)

# ── Sidebar ───────────────────────────────────────────────────────────────────

with st.sidebar:
    st.markdown("## 🎯 AI Job Agent")
    st.divider()

    api_key = st.text_input("Anthropic API Key", type="password",
                             placeholder="sk-ant-...",
                             value=os.environ.get("ANTHROPIC_API_KEY", ""))
    if api_key:
        os.environ["ANTHROPIC_API_KEY"] = api_key

    st.divider()
    st.markdown("**Optional: Job Board API Keys**")
    st.caption("Free tiers available for all")

    adzuna_id  = st.text_input("Adzuna App ID",  placeholder="developer.adzuna.com")
    adzuna_key = st.text_input("Adzuna API Key", type="password")
    rapidapi   = st.text_input("RapidAPI Key (LinkedIn/Indeed)", type="password",
                                placeholder="rapidapi.com/jsearch")
    if adzuna_id:  os.environ["ADZUNA_APP_ID"]  = adzuna_id
    if adzuna_key: os.environ["ADZUNA_API_KEY"] = adzuna_key
    if rapidapi:   os.environ["RAPIDAPI_KEY"]   = rapidapi

    st.divider()
    st.markdown("✅ Phase 1 — Resume Parser")
    st.markdown("✅ Phase 2 — Job Search *(current)*")
    st.markdown("🔒 Phase 3 — AI Matching")
    st.markdown("🔒 Phase 4 — Auto Apply")

# ── Tabs ──────────────────────────────────────────────────────────────────────

tab1, tab2 = st.tabs(["📄 Phase 1 — Resume", "🔍 Phase 2 — Job Search"])

# ════════════════════════════════════════════════════════════════════════════
# TAB 1
# ════════════════════════════════════════════════════════════════════════════

with tab1:
    st.markdown("# Resume Parser")
    uploaded_file = st.file_uploader("Drop your resume", type=["pdf", "docx", "txt"])

    if uploaded_file:
        col1, col2 = st.columns([2, 1])
        with col1:
            st.success(f"✓ {uploaded_file.name} ({uploaded_file.size/1024:.1f} KB)")
        with col2:
            parse_btn = st.button("🚀 Parse Resume", type="primary", use_container_width=True)

        with tempfile.NamedTemporaryFile(delete=False, suffix=Path(uploaded_file.name).suffix) as tmp:
            tmp.write(uploaded_file.read())
            tmp_path = tmp.name

        if parse_btn:
            if not os.environ.get("ANTHROPIC_API_KEY"):
                st.error("Enter your Anthropic API key in the sidebar.")
            else:
                with st.spinner("Extracting with Claude..."):
                    try:
                        from resume_parser import parse_resume
                        profile = parse_resume(tmp_path, save_output=False)
                        st.session_state["profile"] = profile
                        st.success("✅ Done! Switch to the Job Search tab.")
                    except Exception as e:
                        st.error(f"Failed: {e}")

    if "profile" in st.session_state:
        p = st.session_state["profile"]
        personal = p.get("personal", {})
        st.divider()
        col1, col2 = st.columns([3, 1])
        with col1:
            st.markdown(f"## {personal.get('name','Unknown')}")
            st.markdown(f"**{p.get('current_title','')}** · {personal.get('location','')}")
            if personal.get("email"): st.markdown(f"📧 {personal['email']}")
        with col2:
            st.metric("Years Exp.", p.get("years_of_experience", 0))
            st.metric("Seniority", p.get("job_preferences",{}).get("seniority_level","—"))

        if p.get("summary"):
            st.info(p["summary"])

        skills = p.get("skills", {})
        if skills.get("technical"):
            st.markdown("**Technical Skills**")
            st.markdown(" ".join([f'<span class="skill-badge">{s}</span>' for s in skills["technical"]]),
                        unsafe_allow_html=True)

        with st.expander("Full JSON profile"):
            st.json(p)
            st.download_button("⬇️ Download", json.dumps(p, indent=2),
                               "resume_profile.json", "application/json")
    else:
        st.info("👆 Upload a resume above to get started.")

# ════════════════════════════════════════════════════════════════════════════
# TAB 2
# ════════════════════════════════════════════════════════════════════════════

with tab2:
    st.markdown("# Job Search")
    st.markdown("Searches LinkedIn, Indeed & Naukri — ranked by Claude AI match score.")
    st.divider()

    if "profile" not in st.session_state:
        st.warning("Parse your resume in the **Phase 1** tab first.")
    else:
        profile = st.session_state["profile"]
        preferred = profile.get("job_preferences", {}).get("preferred_roles", [])
        default_kw = preferred[0] if preferred else profile.get("current_title", "")

        col1, col2, col3 = st.columns([2, 2, 1])
        with col1:
            keywords = st.text_input("Job title / keywords", value=default_kw)
        with col2:
            location = st.text_input("Location", value="India")
        with col3:
            max_res = st.selectbox("Per source", [10, 15, 20, 30], index=1)

        col4, col5 = st.columns(2)
        with col4:
            ai_rank = st.toggle("🤖 AI ranking", value=True)
        with col5:
            search_btn = st.button("🔍 Search Jobs", type="primary", use_container_width=True)

        # Source status
        with st.expander("📡 API source status"):
            st.markdown("✅ Adzuna (Indeed)" if os.environ.get("ADZUNA_APP_ID") else "⚪ Adzuna — add App ID + Key in sidebar → [Get free key](https://developer.adzuna.com)")
            st.markdown("✅ JSearch (LinkedIn+Indeed)" if os.environ.get("RAPIDAPI_KEY") else "⚪ JSearch — add RapidAPI key in sidebar → [Get free key](https://rapidapi.com/letscrape-6bRBa3QguO5/api/jsearch)")
            try:
                import playwright  # noqa
                st.markdown("✅ Naukri (Playwright ready)")
            except ImportError:
                st.markdown("⚪ Naukri — run in terminal: `pip install playwright && playwright install chromium`")

        if search_btn:
            if not keywords:
                st.error("Enter keywords.")
            else:
                with st.spinner(f"Searching '{keywords}' in {location}..."):
                    try:
                        from job_search import search_jobs
                        jobs = search_jobs(
                            profile=profile,
                            extra_keywords=keywords,
                            location=location,
                            max_per_source=max_res,
                            rank_with_ai=ai_rank and bool(os.environ.get("ANTHROPIC_API_KEY")),
                        )
                        st.session_state["jobs"] = jobs
                    except Exception as e:
                        st.error(f"Search failed: {e}")

        if "jobs" in st.session_state:
            jobs = st.session_state["jobs"]

            if not jobs:
                st.warning("No jobs found. Add API keys in the sidebar for more results.")
            else:
                st.divider()
                sources = {}
                for j in jobs:
                    sources[j.source] = sources.get(j.source, 0) + 1

                m1, m2, m3, m4 = st.columns(4)
                m1.metric("Total jobs", len(jobs))
                m2.metric("Avg score", f"{sum(j.match_score for j in jobs)/len(jobs):.0f}%" if ai_rank else "—")
                m3.metric("Top score", f"{jobs[0].match_score:.0f}%" if ai_rank and jobs else "—")
                m4.metric("Sources", len(sources))

                fc1, fc2, fc3 = st.columns(3)
                with fc1:
                    min_score = st.slider("Min score", 0, 100, 0) if ai_rank else 0
                with fc2:
                    src_filter = st.multiselect("Sources", list(sources.keys()), default=list(sources.keys()))
                with fc3:
                    remote_only = st.checkbox("Remote only")

                filtered = [j for j in jobs
                            if j.match_score >= min_score
                            and j.source in src_filter
                            and (not remote_only or j.remote)]

                st.markdown(f"Showing **{len(filtered)}** of {len(jobs)} jobs")
                st.divider()

                for job in filtered:
                    score = job.match_score
                    sc = "score-high" if score >= 70 else "score-mid" if score >= 40 else "score-low"
                    score_html = f'<span class="{sc}">{score:.0f}%</span>' if score else ""
                    src = job.source.split("_")[-1]
                    src_cls = f"src-{src}" if src in ["linkedin","indeed","naukri","adzuna"] else "src-adzuna"
                    meta = " · ".join(filter(None, [
                        f"💰 {job.salary}" if job.salary else "",
                        "🌐 Remote" if job.remote else "",
                        f"📅 {job.posted_date}" if job.posted_date else "",
                        job.job_type,
                    ]))
                    short_url = job.url[:60] + ("..." if len(job.url) > 60 else "")

                    st.markdown(f"""
                    <div class="job-card">
                        <div style="display:flex;justify-content:space-between;align-items:flex-start">
                            <div>
                                <strong style="font-size:1rem">{job.title}</strong>
                                <span class="source-badge {src_cls}">{job.source}</span><br/>
                                <span style="color:#6b7a9d;font-size:0.88rem">{job.company} · {job.location}</span>
                            </div>
                            <div>{score_html}</div>
                        </div>
                        {f'<div style="margin-top:6px;font-size:0.8rem;color:#5a8f7b">✦ {job.match_reason}</div>' if job.match_reason else ""}
                        {f'<div style="margin-top:4px;font-size:0.8rem;color:#6b7a9d">{meta}</div>' if meta else ""}
                        {f'<div style="margin-top:8px;font-size:0.83rem;color:#8899bb">{job.description[:200]}…</div>' if job.description else ""}
                        <div style="margin-top:10px">
                            <a href="{job.url}" target="_blank" style="color:#4f6ef7;font-size:0.83rem">Apply → {short_url}</a>
                        </div>
                    </div>
                    """, unsafe_allow_html=True)

                st.divider()
                st.download_button("⬇️ Export as JSON",
                                   json.dumps([j.to_dict() for j in filtered], indent=2),
                                   "job_results.json", "application/json")
