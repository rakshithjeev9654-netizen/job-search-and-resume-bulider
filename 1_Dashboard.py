"""
Page 1 — Dashboard: snapshot of all activity.
"""
import streamlit as st
from utils.state import init_state, STATUS_COLORS

init_state()

st.title("🏠 Dashboard")
st.caption("A real-time snapshot of your job search activity.")

apps    = st.session_state.get("job_applications", [])
rvs     = st.session_state.get("resume_versions", {})
profile = st.session_state.get("candidate_profile", {})

# ── KPI row ────────────────────────────────────────────────────────────────
c1, c2, c3, c4, c5 = st.columns(5)
c1.metric("Total Jobs Saved",    len(apps))
c2.metric("Resume Versions",     len(rvs))
c3.metric("Interviews",          sum(1 for a in apps if a.get("status") == "Interview"))
c4.metric("Offers",              sum(1 for a in apps if a.get("status") == "Offer"))
c5.metric("Rejections",          sum(1 for a in apps if a.get("status") == "Rejected"))

st.divider()

# ── Status breakdown ────────────────────────────────────────────────────────
if apps:
    st.subheader("Application Pipeline")
    from collections import Counter
    status_counts = Counter(a.get("status", "Saved") for a in apps)
    ordered_statuses = list(STATUS_COLORS.keys())

    cols = st.columns(len(ordered_statuses))
    for col, status in zip(cols, ordered_statuses):
        count = status_counts.get(status, 0)
        color = STATUS_COLORS[status]
        col.markdown(
            f"""<div style="background:{color}18;border:1px solid {color};
            border-radius:8px;padding:10px;text-align:center;">
            <div style="font-weight:700;font-size:1.4rem;color:{color};">{count}</div>
            <div style="font-size:11px;color:#57606a;">{status}</div></div>""",
            unsafe_allow_html=True,
        )

    st.divider()

    # ── Recent applications ──────────────────────────────────────────────────
    st.subheader("Recent Applications")
    recent = sorted(apps, key=lambda a: a.get("date_saved", ""), reverse=True)[:5]
    for app in recent:
        status = app.get("status", "Saved")
        color  = STATUS_COLORS.get(status, "#6b7280")
        jm     = app.get("job_match_score")
        score_badge = f"Match: **{jm:.0f}%**" if jm else ""
        st.markdown(
            f"""<div style="border-left:4px solid {color};padding:8px 14px;margin:6px 0;
            background:#f7f8fa;border-radius:4px;">
            <strong>{app.get('title','—')}</strong> @ {app.get('company','—')}
            &nbsp;&nbsp;<span style="color:{color};font-weight:600;font-size:12px;">{status}</span>
            &nbsp;&nbsp;{score_badge}
            </div>""",
            unsafe_allow_html=True,
        )
else:
    st.info("No applications saved yet. Go to **Job Tracker** to add your first job.")

st.divider()

# ── Profile completeness ────────────────────────────────────────────────────
st.subheader("Profile Completeness")
FIELDS = [
    ("full_name",        "Full Name"),
    ("email",            "Email"),
    ("phone",            "Phone"),
    ("location",         "Location"),
    ("target_role",      "Target Role"),
    ("technical_skills", "Technical Skills"),
    ("work_experience",  "Work Experience"),
    ("education",        "Education"),
    ("certifications",   "Certifications"),
    ("career_objective", "Career Objective"),
]
filled = [label for key, label in FIELDS if profile.get(key)]
pct    = int(len(filled) / len(FIELDS) * 100)

st.progress(pct / 100, text=f"{pct}% complete")
if pct < 100:
    missing = [label for key, label in FIELDS if not profile.get(key)]
    st.caption(f"Missing: {', '.join(missing)}")
    st.page_link("pages/2_Candidate_Profile.py", label="👤 Complete your profile →")
