"""
Page 8 — Settings: preferences for output format, ATS profile, and appearance.
"""
import streamlit as st
from utils.state import init_state, persist

init_state()

st.title("⚙️ Settings")
st.caption("Configure your output preferences. Changes are saved automatically.")

settings = st.session_state["settings"]

st.subheader("Document Output")
c1, c2 = st.columns(2)
page_size = c1.selectbox(
    "Default Page Size",
    ["A4", "Letter"],
    index=0 if settings.get("page_size", "A4") == "A4" else 1,
    help="A4 for India/UK/Europe; Letter for US/Canada",
)
font = c2.selectbox(
    "Default Font",
    ["Calibri", "Arial", "Aptos"],
    index=["Calibri", "Arial", "Aptos"].index(settings.get("font", "Calibri")),
    help="All are ATS-safe conventional fonts",
)

st.subheader("ATS Compatibility Profile")
ats_profile = st.selectbox(
    "Target ATS Platform",
    [
        "General (Unknown ATS)",
        "Workday",
        "Greenhouse",
        "Lever",
        "iCIMS",
        "Oracle Recruiting",
        "SAP SuccessFactors",
        "SmartRecruiters",
        "Taleo",
        "Ashby",
        "Jobvite",
    ],
    index=0,
    help=(
        "Applies general ATS best practices for the selected platform. "
        "Note: this tool does not claim to reproduce any platform's proprietary ranking algorithm."
    ),
)

ATS_NOTES = {
    "Workday":            "Prefer plain text. Avoid special characters in bullets. Use standard section headings.",
    "Greenhouse":         "Clean single-column layout. Dates in MM/YYYY format preferred.",
    "Lever":              "Accepts DOCX and PDF. Avoid tables. Standard headings recommended.",
    "iCIMS":              "Plain text with standard section names. Avoid graphics.",
    "Oracle Recruiting":  "DOCX preferred. Avoid footers/headers with contact info.",
    "SAP SuccessFactors": "PDF or DOCX. Keep formatting minimal. Avoid non-standard fonts.",
    "SmartRecruiters":    "DOCX works well. Clear job title and company name separation.",
    "Taleo":              "Strict parser. Use simple formatting, no tables, no columns.",
    "Ashby":              "Modern parser. Standard headings. DOCX and PDF supported.",
    "Jobvite":            "Avoid headers/footers for key info. Standard section names.",
    "General (Unknown ATS)": "Apply universal best practices: single column, standard headings, no tables, selectable text.",
}

if ats_profile:
    st.info(f"**{ats_profile}**: {ATS_NOTES.get(ats_profile, '')}")

st.caption(
    "⚠️ Platform notes are based on publicly documented general guidance. "
    "This tool does not claim to reproduce any platform's internal parsing or ranking algorithms."
)

st.divider()
st.subheader("Data Management")

col_export, col_clear = st.columns(2)

import json

with col_export:
    if st.button("📤 Export All Data (JSON)", use_container_width=True):
        data = {
            "candidate_profile": st.session_state["candidate_profile"],
            "job_applications":  st.session_state["job_applications"],
            "resume_versions":   st.session_state["resume_versions"],
        }
        st.download_button(
            "⬇️ Download backup.json",
            data=json.dumps(data, indent=2, default=str),
            file_name="ats_optimizer_backup.json",
            mime="application/json",
        )

with col_clear:
    if st.button("🗑️ Clear All Data", type="secondary", use_container_width=True):
        st.session_state["candidate_profile"]  = {}
        st.session_state["job_applications"]   = []
        st.session_state["resume_versions"]    = {}
        persist()
        st.success("All data cleared.")
        st.rerun()

st.divider()

# Save settings
if st.button("💾 Save Settings", type="primary"):
    settings.update({
        "page_size":          page_size,
        "font":               font,
        "default_ats_profile": ats_profile,
    })
    st.session_state["settings"] = settings
    persist()
    st.success("✅ Settings saved.")

st.divider()

st.subheader("About")
st.markdown(
    """
    **ATS Resume Optimization Engine** · Version 1.0

    This application helps you:
    - Build truthful, evidence-based resumes tailored to specific job descriptions
    - Extract and understand job requirements in full
    - Identify genuine skill gaps with actionable guidance
    - Track every application with status, scores, and notes
    - Export ATS-ready DOCX and PDF documents

    **What this tool does NOT do:**
    - Fabricate employment history, qualifications, or achievements
    - Guarantee selection by any ATS or employer
    - Reproduce the proprietary ranking algorithms of any external system
    - Add unsupported keywords or inflate experience levels

    **Transparency**: all scores are **estimated internal indicators** only.
    The job-match score and ATS readability score reflect observable keyword coverage
    and document formatting checks — not the official output of any recruitment platform.
    """
)
