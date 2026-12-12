"""
Page 5 — Resume Generator: build, preview, and download tailored resume.
"""
import streamlit as st
from datetime import datetime
from utils.state import init_state, persist, new_resume_id, upsert_resume, get_job
from utils.resume_builder import assemble_resume, export_docx, export_pdf

init_state()

st.title("📝 Resume Generator")
st.caption(
    "Generate a tailored, ATS-ready resume based on your profile and a job description. "
    "Every claim reflects only your verified background."
)

profile  = st.session_state["candidate_profile"]
settings = st.session_state["settings"]
active_job_id = st.session_state.get("active_job_id")
active_job    = get_job(active_job_id) if active_job_id else None

# ── Job selection ────────────────────────────────────────────────────────────
st.subheader("1. Select a Job")
apps = st.session_state["job_applications"]

if apps:
    app_options = {f"{a.get('title','?')} @ {a.get('company','?')} ({a.get('id','')})" : a["id"] for a in apps}
    default_label = next(
        (label for label, jid in app_options.items() if jid == active_job_id), None
    )
    selected_label = st.selectbox(
        "Choose a saved job (or use the manual JD below)",
        options=["(Manual — paste JD below)"] + list(app_options.keys()),
        index=0 if default_label is None else list(app_options.keys()).index(default_label) + 1,
    )
    if selected_label != "(Manual — paste JD below)":
        active_job_id = app_options[selected_label]
        active_job    = get_job(active_job_id)
        st.session_state["active_job_id"] = active_job_id

# ── JD input ─────────────────────────────────────────────────────────────────
st.subheader("2. Job Description")
jd_text = st.text_area(
    "Paste Job Description",
    value=active_job.get("jd_text", "") if active_job else "",
    height=200,
    placeholder="Paste the full JD here if not already saved in the tracker.",
)
job_title   = st.text_input("Job Title",  value=active_job.get("title", "") if active_job else "")
job_company = st.text_input("Company",    value=active_job.get("company", "") if active_job else "")

# ── Settings ──────────────────────────────────────────────────────────────────
st.subheader("3. Output Settings")
sc1, sc2 = st.columns(2)
page_size = sc1.selectbox("Page Size",  ["A4", "Letter"], index=0 if settings.get("page_size", "A4") == "A4" else 1)
font_pref = sc2.selectbox("Font",       ["Calibri", "Arial", "Aptos"], index=0)

# ── Profile check ──────────────────────────────────────────────────────────────
if not profile.get("full_name"):
    st.warning("⚠️ Your candidate profile is incomplete. Please go to **Candidate Profile** first.")
    st.page_link("pages/2_Candidate_Profile.py", label="👤 Complete Profile →")
    st.stop()

st.divider()

# ── Generate ──────────────────────────────────────────────────────────────────
generate = st.button("⚡ Generate Tailored Resume", type="primary", use_container_width=True)

if generate:
    job_info = {"title": job_title, "company": job_company}
    with st.spinner("Building ATS-ready resume…"):
        resume_data = assemble_resume(profile, jd_text, job_info)

    st.session_state["_last_resume"] = resume_data
    st.success("✅ Resume generated.")

# ── Preview & Download ────────────────────────────────────────────────────────
resume_data = st.session_state.get("_last_resume")

if resume_data:
    st.divider()
    st.subheader("Resume Preview")

    # Render as formatted markdown
    c = resume_data.get("contact", {})
    contact_line = "  |  ".join(filter(None, [
        c.get("email"), c.get("phone"), c.get("location"),
        c.get("linkedin"), c.get("portfolio"), c.get("github"),
    ]))

    st.markdown(f"## {resume_data['name']}")
    if contact_line:
        st.markdown(f"_{contact_line}_")
    st.markdown("---")

    if resume_data.get("summary"):
        st.markdown("**PROFESSIONAL SUMMARY**")
        st.markdown("---")
        st.markdown(resume_data["summary"])

    if resume_data.get("skills"):
        st.markdown("**TECHNICAL SKILLS & CORE COMPETENCIES**")
        st.markdown("---")
        st.markdown("  •  ".join(resume_data["skills"]))

    if resume_data.get("experience"):
        st.markdown("**PROFESSIONAL EXPERIENCE**")
        st.markdown("---")
        for exp in resume_data["experience"]:
            title   = exp.get("title", "")
            company = exp.get("company", "")
            dates   = exp.get("dates", "")
            line    = "  —  ".join(filter(None, [title, company, dates]))
            st.markdown(f"**{line}**")
            for b in exp.get("bullets", []):
                if b:
                    st.markdown(f"- {b}")

    if resume_data.get("projects"):
        st.markdown("**RELEVANT PROJECTS**")
        st.markdown("---")
        for proj in resume_data["projects"]:
            st.markdown(f"**{proj.get('title', '')}**")
            desc = proj.get("description", "")
            if desc:
                st.markdown(f"- {desc[:300]}")

    if resume_data.get("education"):
        st.markdown("**EDUCATION**")
        st.markdown("---")
        for edu in resume_data["education"]:
            parts = "  —  ".join(filter(None, [edu.get("degree"), edu.get("institution"), edu.get("year")]))
            st.markdown(parts)

    if resume_data.get("certifications"):
        st.markdown("**CERTIFICATIONS**")
        st.markdown("---")
        for cert in resume_data["certifications"]:
            st.markdown(f"- {cert}")

    if resume_data.get("achievements"):
        st.markdown("**ADDITIONAL ACHIEVEMENTS**")
        st.markdown("---")
        for ach in resume_data["achievements"]:
            st.markdown(f"- {ach}")

    st.divider()

    # ── Export ──────────────────────────────────────────────────────────────
    st.subheader("Download")
    fname_base = resume_data["name"].replace(" ", "_")
    if job_title:
        fname_base += f"_{job_title.replace(' ', '_')[:30]}"

    dcol, pcol = st.columns(2)

    docx_bytes = export_docx(resume_data)
    if docx_bytes:
        dcol.download_button(
            "⬇️ Download DOCX (Word)",
            data=docx_bytes,
            file_name=f"{fname_base}_Resume.docx",
            mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            type="primary",
            use_container_width=True,
        )
    else:
        dcol.warning("python-docx not installed — DOCX export unavailable.")

    pdf_bytes = export_pdf(resume_data, page_size=page_size)
    if pdf_bytes:
        pcol.download_button(
            "⬇️ Download PDF",
            data=pdf_bytes,
            file_name=f"{fname_base}_Resume.pdf",
            mime="application/pdf",
            use_container_width=True,
        )
    else:
        pcol.warning("fpdf2 not installed — PDF export unavailable.")

    # ── Save version ─────────────────────────────────────────────────────────
    if st.button("💾 Save this Resume Version"):
        rv_id = new_resume_id()
        rv = {
            "id":       rv_id,
            "job_id":   active_job_id,
            "job_title": job_title,
            "company":  job_company,
            "resume":   resume_data,
            "created_at": datetime.now().isoformat(),
        }
        upsert_resume(rv)
        if active_job:
            active_job["resume_version_id"] = rv_id
            from utils.state import upsert_job
            upsert_job(active_job)
        st.success(f"✅ Resume version saved: `{rv_id}`")

    st.divider()
    st.caption(
        "⚠️ **Accuracy reminder**: This resume contains only information you provided. "
        "Do not submit it if any section contains inaccurate or unverifiable claims."
    )
