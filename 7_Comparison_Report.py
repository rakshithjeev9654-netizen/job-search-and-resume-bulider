"""
Page 7 — Comparison Report: JD vs resume side-by-side gap analysis.
"""
import streamlit as st
from utils.state import init_state, get_job, get_resume
from utils.jd_analyser import (
    extract_requirements, build_keyword_map, match_keywords_to_profile, score_job_match,
)

init_state()

st.title("🆚 JD vs Resume Comparison Report")
st.caption(
    "Side-by-side analysis of job requirements against your resume evidence. "
    "Every gap is reported honestly — no unsupported claims are added."
)

profile       = st.session_state["candidate_profile"]
active_job_id = st.session_state.get("active_job_id")
active_job    = get_job(active_job_id) if active_job_id else None
jd_text       = (
    st.session_state.get("_last_jd_text") or
    (active_job.get("jd_text") if active_job else "")
)
requirements  = None
keywords      = None

if not jd_text:
    st.info("No job description loaded. Go to **Analyse Job** first.")
    st.page_link("pages/4_Analyse_Job.py", label="🔍 Analyse Job →")
    st.stop()

# ── Build data ──────────────────────────────────────────────────────────────
cached_reqs = st.session_state.get("_last_requirements")
cached_kws  = st.session_state.get("_last_keywords")

if cached_reqs and cached_kws:
    requirements = cached_reqs
    keywords     = cached_kws
else:
    with st.spinner("Running analysis…"):
        reqs  = extract_requirements(jd_text)
        kws   = build_keyword_map(jd_text)
        kws   = match_keywords_to_profile(kws, profile)
        requirements = [r.to_dict() for r in reqs]
        keywords     = [{"keyword": k.keyword, "category": k.category,
                         "frequency": k.frequency, "importance": k.importance,
                         "candidate_has": k.candidate_has} for k in kws]

score_data = st.session_state.get("_last_score_data") or score_job_match(
    [], [type("K", (), k)() for k in keywords]
)

# ── Summary stats ────────────────────────────────────────────────────────────
total_req  = len([r for r in requirements if r["status"] == "Required"])
total_pref = len([r for r in requirements if r["status"] == "Preferred"])
total_kw   = len(keywords)
kw_matched = sum(1 for k in keywords if k["candidate_has"])
kw_missing = total_kw - kw_matched

c1, c2, c3, c4 = st.columns(4)
c1.metric("Required Items",       total_req)
c2.metric("Preferred Items",      total_pref)
c3.metric("Keywords Matched",     kw_matched)
c4.metric("Keywords Missing",     kw_missing)

st.divider()

# ── Comparison table ──────────────────────────────────────────────────────────
st.subheader("Requirement-by-Requirement Analysis")
st.caption("Match status is based on keyword presence in your profile text. Verify each match manually.")

MATCH_COLOR = {
    "Demonstrated": "#22c55e",
    "Supported":    "#3b82f6",
    "Partial":      "#f59e0b",
    "Missing":      "#ef4444",
    "Uncertain":    "#9ca3af",
}
STATUS_ICON = {"Required": "🔴", "Preferred": "🟡", "Inferred": "🔵"}

filter_status = st.multiselect(
    "Filter by requirement status",
    ["Required", "Preferred", "Inferred"],
    default=["Required"],
)
filter_match = st.multiselect(
    "Filter by match status",
    ["Demonstrated", "Supported", "Partial", "Missing", "Uncertain"],
    default=[],
)

shown = requirements
if filter_status:
    shown = [r for r in shown if r["status"] in filter_status]
if filter_match:
    shown = [r for r in shown if r["match_status"] in filter_match]

# Display table
header_cols = st.columns([3, 1, 1, 2, 2])
header_cols[0].markdown("**Requirement**")
header_cols[1].markdown("**Status**")
header_cols[2].markdown("**Importance**")
header_cols[3].markdown("**Category**")
header_cols[4].markdown("**Match**")
st.markdown("---")

for req in shown[:50]:
    cols = st.columns([3, 1, 1, 2, 2])
    cols[0].markdown(req["original"][:100])
    cols[1].markdown(STATUS_ICON.get(req["status"], "⚪") + f" {req['status']}")
    cols[2].markdown(req["importance"])
    cols[3].markdown(req["category"])
    match_color = MATCH_COLOR.get(req["match_status"], "#9ca3af")
    cols[4].markdown(
        f'<span style="color:{match_color};font-weight:700;">{req["match_status"]}</span>',
        unsafe_allow_html=True,
    )

if len(shown) > 50:
    st.caption(f"Showing 50 of {len(shown)}. Use filters to narrow results.")

st.divider()

# ── Keyword lists ──────────────────────────────────────────────────────────────
left, right = st.columns(2)

with left:
    st.subheader("✅ Keywords Found in Your Profile")
    matched_kws = [k for k in keywords if k["candidate_has"]]
    if matched_kws:
        for k in matched_kws:
            st.markdown(
                f'<span style="background:#dcfce7;color:#166534;padding:2px 8px;'
                f'border-radius:4px;font-size:12px;margin:2px;display:inline-block;">'
                f'{k["keyword"]} ({k["category"]})</span>',
                unsafe_allow_html=True,
            )
    else:
        st.caption("No matching keywords found.")

with right:
    st.subheader("❌ Keywords Missing from Your Profile")
    missing_kws = [k for k in keywords if not k["candidate_has"]]
    if missing_kws:
        for k in missing_kws:
            st.markdown(
                f'<span style="background:#fee2e2;color:#991b1b;padding:2px 8px;'
                f'border-radius:4px;font-size:12px;margin:2px;display:inline-block;">'
                f'{k["keyword"]} ({k["category"]})</span>',
                unsafe_allow_html=True,
            )
        st.caption(
            "💡 Recommendation: if you genuinely have these skills, add them to your profile. "
            "If not, consider targeted training or a relevant project before applying."
        )
    else:
        st.caption("All extracted keywords are present in your profile.")

st.divider()

# ── Recommendations ────────────────────────────────────────────────────────────
st.subheader("Recommended Actions")

missing_required = [r for r in requirements if r["status"] == "Required" and r["match_status"] in ("Missing", "Uncertain")]
if missing_required:
    st.markdown("**🔴 Missing Required Qualifications**")
    for r in missing_required[:10]:
        st.markdown(f"- **{r['category']}**: {r['original'][:100]}")
    st.caption(
        "These are stated as required in the JD but not evidenced in your profile. "
        "Address these in your cover letter, acquire the skill, or reconsider the application."
    )

if missing_kws:
    st.markdown("**🔧 Suggested Profile Updates**")
    for k in missing_kws[:8]:
        st.markdown(
            f"- Add **{k['keyword']}** ({k['category']}) to your profile if you genuinely have this skill."
        )

st.divider()

# ── Factual accuracy confirmation ──────────────────────────────────────────────
st.markdown(
    """
    **✅ Factual Accuracy Confirmation**

    This report was generated entirely from the text you provided in your candidate profile.
    No employment history, qualifications, certifications, or skills were invented or exaggerated.
    All match assessments are based on keyword presence in your profile text — they do not
    constitute a guarantee of employment suitability.

    If any match is marked **Uncertain** or **Missing**, do not fabricate evidence to address it.
    Either demonstrate the skill genuinely or acknowledge the gap honestly.
    """
)
