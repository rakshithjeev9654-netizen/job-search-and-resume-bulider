"""
Page 3 — Job Tracker: save, status-track, and manage all applications.
"""
import streamlit as st
from datetime import datetime
from utils.state import (
    init_state, persist, new_job_id, upsert_job, delete_job,
    APPLICATION_STATUSES, STATUS_COLORS,
)

init_state()

st.title("💼 Job Tracker")
st.caption("Save every job, track status, and attach scores and notes.")

apps = st.session_state["job_applications"]

# ── Add / Edit form ────────────────────────────────────────────────────────
with st.expander("➕ Add a New Job Application", expanded=not apps):
    with st.form("add_job_form"):
        c1, c2 = st.columns(2)
        title       = c1.text_input("Job Title *",    placeholder="Business Analyst")
        company     = c2.text_input("Company *",      placeholder="HDFC Bank")
        location    = c1.text_input("Location",       placeholder="Bengaluru, India")
        work_arr    = c2.selectbox("Work Arrangement", ["On-site", "Hybrid", "Remote"])
        url         = c1.text_input("Job Posting URL", placeholder="https://...")
        salary      = c2.text_input("Salary Range",   placeholder="₹8–12 LPA")
        deadline    = c1.date_input("Application Deadline", value=None)
        emp_type    = c2.selectbox("Employment Type",  ["Full-time", "Internship", "Contract", "Part-time"])
        status      = st.selectbox("Status", APPLICATION_STATUSES)
        notes       = st.text_area("Notes", height=80)

        submitted = st.form_submit_button("➕ Save Job", type="primary")
        if submitted:
            if not title or not company:
                st.error("Job Title and Company are required.")
            else:
                job = {
                    "id":           new_job_id(),
                    "title":        title,
                    "company":      company,
                    "location":     location,
                    "work_arrangement": work_arr,
                    "url":          url,
                    "salary":       salary,
                    "deadline":     str(deadline) if deadline else "",
                    "employment_type": emp_type,
                    "status":       status,
                    "notes":        notes,
                    "date_saved":   datetime.now().strftime("%Y-%m-%d"),
                    "jd_text":      "",
                    "job_match_score": None,
                    "ats_score":    None,
                    "resume_version_id": None,
                }
                upsert_job(job)
                st.success(f"✅ '{title}' at {company} saved.")
                st.rerun()

st.divider()

# ── Filter bar ─────────────────────────────────────────────────────────────
if apps:
    fc1, fc2, fc3 = st.columns(3)
    status_filter   = fc1.selectbox("Filter by Status",  ["All"] + APPLICATION_STATUSES)
    search_query    = fc2.text_input("Search by title / company", placeholder="e.g. Analyst")
    sort_by         = fc3.selectbox("Sort by", ["Date Saved ↓", "Status", "Company"])

    filtered = apps
    if status_filter != "All":
        filtered = [a for a in filtered if a.get("status") == status_filter]
    if search_query:
        q = search_query.lower()
        filtered = [a for a in filtered if q in a.get("title", "").lower() or q in a.get("company", "").lower()]

    if sort_by == "Status":
        filtered = sorted(filtered, key=lambda a: APPLICATION_STATUSES.index(a.get("status", "Saved")))
    elif sort_by == "Company":
        filtered = sorted(filtered, key=lambda a: a.get("company", "").lower())
    else:
        filtered = sorted(filtered, key=lambda a: a.get("date_saved", ""), reverse=True)

    st.markdown(f"### {len(filtered)} Application{'s' if len(filtered) != 1 else ''}")

    for app in filtered:
        status = app.get("status", "Saved")
        color  = STATUS_COLORS.get(status, "#6b7280")
        jm     = app.get("job_match_score")
        ats    = app.get("ats_score")

        with st.container():
            col_info, col_status, col_scores, col_actions = st.columns([3, 2, 2, 1])

            with col_info:
                st.markdown(
                    f"**{app.get('title','—')}** @ {app.get('company','—')}"
                )
                meta = "  ·  ".join(filter(None, [
                    app.get("location"),
                    app.get("employment_type"),
                    app.get("date_saved"),
                ]))
                st.caption(meta)
                if app.get("url"):
                    st.markdown(f"[🔗 Job Posting]({app['url']})")

            with col_status:
                new_status = st.selectbox(
                    "Status",
                    APPLICATION_STATUSES,
                    index=APPLICATION_STATUSES.index(status) if status in APPLICATION_STATUSES else 0,
                    key=f"status_{app['id']}",
                    label_visibility="collapsed",
                )
                if new_status != status:
                    app["status"] = new_status
                    upsert_job(app)
                    st.rerun()

            with col_scores:
                if jm is not None:
                    st.markdown(
                        f"Match: <span style='color:#3b82f6;font-weight:700;'>{jm:.0f}%</span>",
                        unsafe_allow_html=True,
                    )
                if ats is not None:
                    st.markdown(
                        f"ATS: <span style='color:#22c55e;font-weight:700;'>{ats}</span>/100",
                        unsafe_allow_html=True,
                    )

            with col_actions:
                if st.button("🗑️", key=f"del_{app['id']}", help="Delete this application"):
                    delete_job(app["id"])
                    st.rerun()
                if st.button("🔍", key=f"analyse_{app['id']}", help="Analyse this JD"):
                    st.session_state["active_job_id"] = app["id"]
                    st.switch_page("pages/4_Analyse_Job.py")

            if app.get("notes"):
                st.caption(f"📝 {app['notes']}")

            st.divider()
else:
    st.info(
        "No applications tracked yet. Use the form above to add your first job, "
        "or go to **Analyse Job** to paste a job description and save it automatically."
    )
