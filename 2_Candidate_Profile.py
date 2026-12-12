"""
Page 2 — Candidate Profile: full input form for background, skills, experience.
"""
import streamlit as st
from utils.state import init_state, persist
import json

init_state()

st.title("👤 Candidate Profile")
st.caption("Fill in your background. This data drives every resume, score, and report.")

profile = st.session_state["candidate_profile"]

tab_basic, tab_exp, tab_edu, tab_skills, tab_extra = st.tabs([
    "📋 Basic Info",
    "💼 Experience",
    "🎓 Education",
    "🛠️ Skills",
    "🏆 Extras",
])

# ── Tab 1: Basic Info ──────────────────────────────────────────────────────
with tab_basic:
    with st.form("basic_form"):
        c1, c2 = st.columns(2)
        full_name    = c1.text_input("Full Name *",        value=profile.get("full_name", ""))
        email        = c2.text_input("Email *",            value=profile.get("email", ""))
        phone        = c1.text_input("Phone",              value=profile.get("phone", ""))
        location     = c2.text_input("City, State, Country", value=profile.get("location", ""))
        linkedin     = c1.text_input("LinkedIn URL",       value=profile.get("linkedin", ""))
        portfolio    = c2.text_input("Portfolio URL",      value=profile.get("portfolio", ""))
        github       = c1.text_input("GitHub URL",         value=profile.get("github", ""))
        target_role  = c2.text_input("Target Role",        value=profile.get("target_role", ""))
        years_exp    = c1.text_input("Years of Experience", value=profile.get("years_experience", ""))
        domain       = c2.text_input("Domain / Industry",  value=profile.get("domain", ""))
        career_obj   = st.text_area("Career Objective",    value=profile.get("career_objective", ""), height=100)
        top_skills   = st.text_input("Top 3–5 Skills (comma-separated)",
                                     value=", ".join(profile.get("top_skills", [])) if isinstance(profile.get("top_skills"), list) else profile.get("top_skills", ""))

        submitted = st.form_submit_button("💾 Save Basic Info", type="primary")
        if submitted:
            profile.update({
                "full_name":        full_name,
                "email":            email,
                "phone":            phone,
                "location":         location,
                "linkedin":         linkedin,
                "portfolio":        portfolio,
                "github":           github,
                "target_role":      target_role,
                "years_experience": years_exp,
                "domain":           domain,
                "career_objective": career_obj,
                "top_skills":       [s.strip() for s in top_skills.split(",") if s.strip()],
            })
            st.session_state["candidate_profile"] = profile
            persist()
            st.success("✅ Basic info saved.")

# ── Tab 2: Experience ──────────────────────────────────────────────────────
with tab_exp:
    st.markdown("Enter work experience as free-form text **or** as a JSON list of `{title, company, dates, bullets[]}` objects.")

    raw_exp = profile.get("work_experience", "")
    if isinstance(raw_exp, list):
        raw_exp = json.dumps(raw_exp, indent=2)

    exp_text = st.text_area(
        "Work Experience",
        value=raw_exp,
        height=350,
        placeholder=(
            "Option A — Plain text (one block per role):\n"
            "Senior Analyst\nAcme Corp\nJan 2022 – Present\n"
            "- Led reconciliation of 500+ daily transactions\n"
            "- Automated MIS reports saving 5 hours/week\n\n"
            "Option B — JSON:\n"
            '[{"title":"Analyst","company":"Acme","dates":"2022–2024","bullets":["Built dashboards"]}]'
        ),
    )
    if st.button("💾 Save Experience"):
        profile["work_experience"] = exp_text
        st.session_state["candidate_profile"] = profile
        persist()
        st.success("✅ Experience saved.")

# ── Tab 3: Education ───────────────────────────────────────────────────────
with tab_edu:
    raw_edu = profile.get("education", "")
    if isinstance(raw_edu, list):
        raw_edu = json.dumps(raw_edu, indent=2)

    edu_text = st.text_area(
        "Education",
        value=raw_edu,
        height=200,
        placeholder=(
            "MBA — Finance & Marketing\nDayananda Sagar College\n2024 – 2026 (Expected)\n\n"
            "B.Com — Accounting\nSurana College\n2020 – 2023 | GPA 9.03"
        ),
    )
    if st.button("💾 Save Education"):
        profile["education"] = edu_text
        st.session_state["candidate_profile"] = profile
        persist()
        st.success("✅ Education saved.")

# ── Tab 4: Skills ──────────────────────────────────────────────────────────
with tab_skills:
    raw_skills = profile.get("technical_skills", "")
    if isinstance(raw_skills, list):
        raw_skills = ", ".join(raw_skills)

    skills_text = st.text_area(
        "Technical Skills (comma-separated)",
        value=raw_skills,
        height=120,
        placeholder="SQL, Python, Excel, Tableau, Power BI, SAP FICO, Stakeholder Management, ...",
    )
    soft_skills = st.text_area(
        "Soft Skills (comma-separated)",
        value=profile.get("soft_skills", ""),
        height=80,
        placeholder="Communication, Leadership, Problem Solving, ...",
    )
    if st.button("💾 Save Skills"):
        profile["technical_skills"] = [s.strip() for s in skills_text.split(",") if s.strip()]
        profile["soft_skills"]      = soft_skills
        st.session_state["candidate_profile"] = profile
        persist()
        st.success("✅ Skills saved.")

# ── Tab 5: Extras ──────────────────────────────────────────────────────────
with tab_extra:
    raw_certs = profile.get("certifications", "")
    if isinstance(raw_certs, list):
        raw_certs = "\n".join(raw_certs)

    certs_text = st.text_area(
        "Certifications (one per line)",
        value=raw_certs,
        height=100,
        placeholder="AWS Certified Solutions Architect\nGoogle Analytics Certified",
    )

    raw_ach = profile.get("achievements", "")
    if isinstance(raw_ach, list):
        raw_ach = "\n".join(raw_ach)

    ach_text = st.text_area(
        "Achievements (one per line)",
        value=raw_ach,
        height=80,
        placeholder="Best Performer Award — Infosys BPM (2024)",
    )

    raw_proj = profile.get("projects", "")
    if isinstance(raw_proj, list):
        raw_proj = json.dumps(raw_proj, indent=2)

    proj_text = st.text_area(
        "Projects (plain text or JSON)",
        value=raw_proj,
        height=150,
        placeholder="AI Financial Dashboard (2024)\nPython, Streamlit, ML\nAutomated KPI reporting, reducing manual effort by 60%.",
    )

    if st.button("💾 Save Extras"):
        profile["certifications"] = [c.strip() for c in certs_text.split("\n") if c.strip()]
        profile["achievements"]   = [a.strip() for a in ach_text.split("\n") if a.strip()]
        profile["projects"]       = proj_text
        st.session_state["candidate_profile"] = profile
        persist()
        st.success("✅ Extras saved.")

st.divider()
st.caption(
    "⚠️ Only enter information that is accurate and verifiable. "
    "This tool will never invent, fabricate, or inflate any claim."
)
