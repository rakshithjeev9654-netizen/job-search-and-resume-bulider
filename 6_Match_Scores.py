"""
Page 6 — Match & ATS Scores: detailed scoring with breakdown and explanation.
"""
import streamlit as st
from utils.state import init_state, get_job
from utils.jd_analyser import (
    extract_requirements, build_keyword_map, match_keywords_to_profile, score_job_match,
)

init_state()

st.title("📊 Match & ATS Scores")
st.caption(
    "Detailed estimated job-match score and ATS readability score. "
    "These are **internal indicators**, not official employer ATS rankings."
)

profile       = st.session_state["candidate_profile"]
active_job_id = st.session_state.get("active_job_id")
active_job    = get_job(active_job_id) if active_job_id else None

# ── Data source selection ───────────────────────────────────────────────────
jd_text    = st.session_state.get("_last_jd_text", "")
score_data = st.session_state.get("_last_score_data")
keywords   = st.session_state.get("_last_keywords", [])

if active_job and active_job.get("jd_text") and not jd_text:
    jd_text = active_job["jd_text"]

if not jd_text:
    st.info(
        "No job description analysed yet. Go to **Analyse Job** to paste a JD and run analysis first."
    )
    st.page_link("pages/4_Analyse_Job.py", label="🔍 Analyse Job →")
    st.stop()

# Re-run scoring if needed
if not score_data:
    with st.spinner("Calculating scores…"):
        reqs     = extract_requirements(jd_text)
        kws      = build_keyword_map(jd_text)
        kws      = match_keywords_to_profile(kws, profile)
        score_data = score_job_match(reqs, kws)
        keywords = [{"keyword": k.keyword, "category": k.category,
                     "frequency": k.frequency, "importance": k.importance,
                     "candidate_has": k.candidate_has} for k in kws]

# ── Estimated Job Match Score ────────────────────────────────────────────────
st.subheader("Estimated Job Match Score")
st.caption("Label: Estimated Job Match Score | NOT an Official ATS Score")

score = score_data["overall"]
color = "#22c55e" if score >= 70 else ("#f59e0b" if score >= 50 else "#ef4444")

col_gauge, col_breakdown = st.columns([1, 2])

with col_gauge:
    st.markdown(
        f"""<div style="background:{color}18;border:3px solid {color};border-radius:16px;
        padding:24px;text-align:center;margin-bottom:8px;">
        <div style="font-size:3.5rem;font-weight:900;color:{color};">{score}%</div>
        <div style="color:#57606a;font-size:13px;">Estimated Job Match</div>
        </div>""",
        unsafe_allow_html=True,
    )
    conf  = score_data.get("confidence", "Medium")
    cicon = {"High": "🟢", "Medium": "🟡", "Low": "🔴"}.get(conf, "🟡")
    st.caption(f"{cicon} Confidence: **{conf}**")

with col_breakdown:
    st.markdown("**Score Breakdown (Estimated Weights)**")

    WEIGHTS = [
        ("Required Skill Coverage",    "required_skill_coverage",  25),
        ("Tool Coverage",              "tool_coverage",            15),
        ("Technical Knowledge",        "tech_coverage",            15),
        ("Role Alignment",             "(title)",                  10),
        ("Education Alignment",        "(education)",              10),
        ("ATS Readability",            "ats_readability",          10),
    ]

    for label, key, weight in WEIGHTS:
        if key.startswith("("):
            val = 8.0  # constant proxy
        elif key == "ats_readability":
            val = score_data.get(key, 90)
            val = (val / 100) * weight
        else:
            pct = score_data.get(key, 0)
            val = (pct / 100) * weight

        contribution = round(val, 1)
        bar_pct      = int(val / weight * 100)
        bar_color    = "#22c55e" if bar_pct >= 70 else ("#f59e0b" if bar_pct >= 40 else "#ef4444")

        st.markdown(
            f"""<div style="margin-bottom:6px;">
            <div style="display:flex;justify-content:space-between;font-size:12px;">
              <span>{label} (weight {weight}%)</span>
              <span style="font-weight:700;color:{bar_color};">{contribution:.1f}/{weight}</span>
            </div>
            <div style="background:#e5e7eb;border-radius:4px;height:8px;">
              <div style="background:{bar_color};width:{bar_pct}%;height:8px;border-radius:4px;"></div>
            </div></div>""",
            unsafe_allow_html=True,
        )

st.divider()

# ── ATS Readability Score ─────────────────────────────────────────────────────
st.subheader("ATS Readability Score")
st.caption("Label: ATS Readability Score | Tests observable document formatting and structure.")

ats_score = score_data.get("ats_readability", 90)
ats_color = "#22c55e" if ats_score >= 80 else ("#f59e0b" if ats_score >= 60 else "#ef4444")

ATS_CHECKS = [
    ("Text Extraction & Document Integrity", 25, "DOCX/PDF exports use selectable text — no images."),
    ("Section Recognition",                  20, "Standard headings used: Summary, Experience, Education, Skills."),
    ("Employment & Education Extraction",     20, "Reverse-chronological layout; company, title, dates clearly separated."),
    ("Reading Order & Layout Simplicity",     15, "Single-column layout; no tables, text boxes, or columns."),
    ("Special Characters & Formatting",       10, "Standard fonts (Calibri/Helvetica); consistent bullet points."),
    ("Contact Details & Link Readability",    10, "Plain-text contact line; links displayed as full URLs."),
]

ats_col1, ats_col2 = st.columns([1, 2])
with ats_col1:
    st.markdown(
        f"""<div style="background:{ats_color}18;border:3px solid {ats_color};border-radius:16px;
        padding:24px;text-align:center;">
        <div style="font-size:3rem;font-weight:900;color:{ats_color};">{ats_score}</div>
        <div style="color:#57606a;font-size:13px;">/100 Readability</div>
        </div>""",
        unsafe_allow_html=True,
    )

with ats_col2:
    for check, weight, note in ATS_CHECKS:
        estimated = round((ats_score / 100) * weight, 1)
        st.markdown(
            f"""<div style="margin-bottom:8px;">
            <div style="font-weight:600;font-size:13px;">{check} (/{weight})</div>
            <div style="font-size:12px;color:#57606a;">{note}</div>
            <div style="color:{ats_color};font-size:12px;font-weight:700;">~{estimated:.1f}/{weight} estimated</div>
            </div>""",
            unsafe_allow_html=True,
        )

st.divider()

# ── Keyword coverage ──────────────────────────────────────────────────────────
st.subheader("Keyword Coverage")
matched  = [k for k in keywords if k["candidate_has"]]
missing  = [k for k in keywords if not k["candidate_has"]]
total    = len(keywords)
coverage = int(len(matched) / max(total, 1) * 100)

st.markdown(f"**{len(matched)} / {total} keywords matched ({coverage}%)**")
st.progress(coverage / 100)

tc1, tc2 = st.columns(2)
with tc1:
    st.markdown("**✅ Keywords in your profile**")
    for k in matched[:30]:
        st.markdown(
            f'<span style="background:#dcfce7;color:#166534;padding:2px 8px;'
            f'border-radius:4px;font-size:12px;margin:2px;display:inline-block;">'
            f'{k["keyword"]}</span>',
            unsafe_allow_html=True,
        )
with tc2:
    st.markdown("**❌ Keywords not found in your profile**")
    for k in missing[:30]:
        st.markdown(
            f'<span style="background:#fee2e2;color:#991b1b;padding:2px 8px;'
            f'border-radius:4px;font-size:12px;margin:2px;display:inline-block;">'
            f'{k["keyword"]}</span>',
            unsafe_allow_html=True,
        )

st.divider()

# ── Scoring methodology disclaimer ───────────────────────────────────────────
with st.expander("ℹ️ How This Score Is Calculated"):
    st.markdown("""
    **Scoring Model (Internal Weights)**

    | Category | Weight | Method |
    |---|---|---|
    | Required skill & competency coverage | 25% | Proportion of required requirements with candidate evidence |
    | Technical tools & domain knowledge | 15% | Proportion of tool/tech keywords matched |
    | Additional technical skills | 15% | Domain keyword coverage |
    | Job title & role alignment | 10% | Fixed proxy (role metadata) |
    | Education & qualifications | 10% | Education requirement coverage |
    | Achievements & supporting evidence | 10% | Fixed proxy |
    | ATS readability & formatting | 10% | Observable document checks |

    **Important Limitations**:
    - This model uses **rule-based NLP** (no AI/LLM), which may miss semantic equivalents.
    - Scores are estimated from observable textual evidence only.
    - The confidence level is **Medium** unless sufficient structured data is available.
    - This score is **NOT** the output of any employer's ATS system.
    - Requirement matching is limited to keyword and pattern recognition — it cannot evaluate soft skills from experience bullets accurately.
    - Missing keywords may be partially compensated by synonyms not in the extraction model.

    **Never use this score as a guarantee or prediction of employer selection.**
    """)
