"""
Page 4 — Analyse Job: extract requirements, keywords, and gaps from a JD.
"""
import streamlit as st
from datetime import datetime
from utils.state import init_state, persist, new_job_id, upsert_job, get_job
from utils.jd_analyser import (
    extract_requirements, build_keyword_map, match_keywords_to_profile,
    score_job_match, CATEGORIES, KEYWORD_CATEGORIES,
)

init_state()

st.title("🔍 Analyse Job Description")
st.caption(
    "Paste a complete job description. The engine reads every sentence, extracts requirements, "
    "builds a keyword map, and shows you gaps against your profile."
)

profile = st.session_state["candidate_profile"]
active_job_id = st.session_state.get("active_job_id")
existing_job  = get_job(active_job_id) if active_job_id else None

# ── Job metadata ────────────────────────────────────────────────────────────
with st.expander("📋 Job Information", expanded=True):
    c1, c2 = st.columns(2)
    jd_title   = c1.text_input("Job Title",   value=existing_job.get("title", "")   if existing_job else "")
    jd_company = c2.text_input("Company",     value=existing_job.get("company", "") if existing_job else "")
    jd_loc     = c1.text_input("Location",    value=existing_job.get("location", "") if existing_job else "")
    jd_url     = c2.text_input("Posting URL", value=existing_job.get("url", "")     if existing_job else "")

jd_text = st.text_area(
    "Paste Complete Job Description *",
    value=existing_job.get("jd_text", "") if existing_job else "",
    height=300,
    placeholder=(
        "Paste the full job description here — including the role summary, responsibilities, "
        "requirements, and preferred qualifications. The engine reads every word."
    ),
)

col_a, col_b = st.columns(2)
analyse_clicked = col_a.button("🔍 Analyse Job Description", type="primary", use_container_width=True)
save_clicked    = col_b.button("💾 Save to Job Tracker",     use_container_width=True)

if save_clicked and jd_title and jd_company:
    job_record = {
        "id":           active_job_id or new_job_id(),
        "title":        jd_title,
        "company":      jd_company,
        "location":     jd_loc,
        "url":          jd_url,
        "jd_text":      jd_text,
        "status":       existing_job.get("status", "To Review") if existing_job else "To Review",
        "date_saved":   datetime.now().strftime("%Y-%m-%d"),
        "notes":        existing_job.get("notes", "") if existing_job else "",
        "job_match_score": None,
        "ats_score":    None,
        "resume_version_id": None,
    }
    upsert_job(job_record)
    st.session_state["active_job_id"] = job_record["id"]
    st.success("✅ Saved to Job Tracker.")

if not analyse_clicked:
    st.stop()

if not jd_text.strip():
    st.error("Please paste a job description before analysing.")
    st.stop()

# ── Run analysis ────────────────────────────────────────────────────────────
with st.spinner("Analysing job description…"):
    requirements = extract_requirements(jd_text)
    keywords     = build_keyword_map(jd_text)
    keywords     = match_keywords_to_profile(keywords, profile)
    score_data   = score_job_match(requirements, keywords)

# Save scores back to the tracked job
if active_job_id:
    job_record = get_job(active_job_id)
    if job_record:
        job_record["jd_text"]         = jd_text
        job_record["job_match_score"] = score_data["overall"]
        job_record["ats_score"]       = score_data["ats_readability"]
        upsert_job(job_record)

st.session_state["_last_requirements"] = [r.to_dict() for r in requirements]
st.session_state["_last_keywords"]     = [{"keyword": k.keyword, "category": k.category,
                                            "frequency": k.frequency, "importance": k.importance,
                                            "candidate_has": k.candidate_has} for k in keywords]
st.session_state["_last_score_data"]   = score_data
st.session_state["_last_jd_text"]      = jd_text

st.divider()

# ── Score banner ────────────────────────────────────────────────────────────
score = score_data["overall"]
color = "#22c55e" if score >= 70 else ("#f59e0b" if score >= 50 else "#ef4444")
st.markdown(
    f"""<div style="background:{color}18;border:2px solid {color};border-radius:10px;
    padding:16px 24px;text-align:center;">
    <div style="font-size:2.5rem;font-weight:800;color:{color};">{score}%</div>
    <div style="color:#57606a;font-size:13px;">Estimated Job Match Score</div>
    </div>""",
    unsafe_allow_html=True,
)
st.caption(
    "⚠️ This is an **estimated internal score** based on keyword and qualification coverage. "
    "It is NOT an official ATS ranking and does not guarantee recruitment outcomes."
)

st.divider()

# ── Score breakdown ─────────────────────────────────────────────────────────
st.subheader("Score Breakdown")
b1, b2, b3, b4 = st.columns(4)
b1.metric("Required Skill Coverage",  f"{score_data['required_skill_coverage']:.0f}%")
b2.metric("Tool Coverage",            f"{score_data['tool_coverage']:.0f}%")
b3.metric("Tech Coverage",            f"{score_data['tech_coverage']:.0f}%")
b4.metric("ATS Readability",          f"{score_data['ats_readability']}/100")

st.divider()

# ── Keyword map ──────────────────────────────────────────────────────────────
st.subheader("Keyword Map")
tab_all, tab_matched, tab_missing = st.tabs(["All Keywords", "✅ Candidate Has", "❌ Missing"])

def _render_keywords(kws):
    if not kws:
        st.caption("None found.")
        return
    for kw in kws:
        has   = kw["candidate_has"]
        color = "#22c55e" if has else "#ef4444"
        bg    = "#dcfce7" if has else "#fee2e2"
        st.markdown(
            f'<span style="background:{bg};color:{color};padding:3px 8px;border-radius:5px;'
            f'font-size:12px;font-weight:600;margin:2px;display:inline-block;">'
            f'{kw["keyword"]} ({kw["category"]})</span>',
            unsafe_allow_html=True,
        )

with tab_all:
    _render_keywords(st.session_state["_last_keywords"])
with tab_matched:
    _render_keywords([k for k in st.session_state["_last_keywords"] if k["candidate_has"]])
with tab_missing:
    _render_keywords([k for k in st.session_state["_last_keywords"] if not k["candidate_has"]])

st.divider()

# ── Requirements table ──────────────────────────────────────────────────────
st.subheader("Extracted Requirements")
st.caption(f"{len(requirements)} requirements extracted (capped at 80 for performance).")

STATUS_ICON = {"Required": "🔴", "Preferred": "🟡", "Inferred": "🔵"}
IMP_ICON    = {"High": "⬆️", "Medium": "➡️", "Low": "⬇️"}

filter_status = st.multiselect(
    "Filter by status",
    ["Required", "Preferred", "Inferred"],
    default=["Required", "Preferred"],
)
filter_cat = st.multiselect("Filter by category", CATEGORIES, default=[])

shown = requirements
if filter_status:
    shown = [r for r in shown if r.status in filter_status]
if filter_cat:
    shown = [r for r in shown if r.category in filter_cat]

for req in shown[:40]:
    sicon = STATUS_ICON.get(req.status, "⚪")
    iicon = IMP_ICON.get(req.importance, "")
    with st.container():
        c_l, c_r = st.columns([5, 2])
        c_l.markdown(f"{sicon} **[{req.category}]** {req.original[:120]}")
        c_r.caption(f"{iicon} {req.status} · {req.importance} importance")
    st.divider()

if len(shown) > 40:
    st.caption(f"Showing 40 of {len(shown)} requirements. Refine filters to see more.")

# ── Missing critical requirements ───────────────────────────────────────────
if score_data.get("missing_required"):
    st.divider()
    st.subheader("⚠️ Missing Required Qualifications")
    for m in score_data["missing_required"][:10]:
        st.markdown(f"- {m}")
    st.caption("Address these gaps in your profile or cover letter before applying.")

st.divider()
st.page_link("pages/5_Resume_Generator.py", label="📝 Generate tailored resume →")
