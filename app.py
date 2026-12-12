"""
MBA Job Application Hub — 4 independent modules in one app.
  Tab 1: Job Search & Discovery (live search + browse by role + saved)
  Tab 2: Job Filter & JD Analysis (full extraction, requirement table, gap report)
  Tab 3: ATS Resume Builder (master profile pre-loaded, tailored per JD)
  Tab 4: Application Tracker (full CRUD, follow-ups, interview dates, export)
"""

import streamlit as st
import datetime
import copy
import re
import sys, os

sys.path.insert(0, os.path.dirname(__file__))

from utils.job_search import fetch_all_jobs, ROLE_CATEGORIES, TARGET_ROLES
from utils.resume_builder import (
    MASTER_PROFILE, build_docx, build_pdf,
    extract_jd_keywords, compute_match_score, _role_summary,
    tailor_profile_for_jd,
)
from utils.tracker import (
    get_all_applications, add_application, update_status, update_application,
    delete_application, get_stats, STATUS_OPTIONS, STATUS_COLORS,
)

# ── Cached wrappers so analysis never re-runs for the same inputs ─────────────
@st.cache_data(show_spinner=False)
def _cached_keywords(jd: str) -> dict:
    return extract_jd_keywords(jd)

def _profile_blob(profile: dict) -> str:
    """Stable string fingerprint of the profile for use as a cache key."""
    parts = [
        profile.get("summary",""),
        " ".join(s for sg in profile.get("skill_groups",{}).values() for s in sg),
        " ".join(e.get("title","") for e in profile.get("experience",[])),
        " ".join(e.get("title","") for e in profile.get("internships",[])),
        " ".join(p.get("title","") for p in profile.get("projects",[])),
        " ".join(e.get("degree","") for e in profile.get("education",[])),
        " ".join(profile.get("certifications",[])),
    ]
    return " ".join(parts)

@st.cache_data(show_spinner=False)
def _match_score_cached(profile_blob: str, jd: str) -> dict:
    """True st.cache_data cache: re-runs only when profile text or JD changes."""
    from utils.resume_builder import _build_profile_blob as _blob_fn
    # Reconstruct a minimal profile dict that compute_match_score can use.
    # We pass the full blob as the summary so keyword matching works correctly.
    dummy = {"summary": profile_blob}
    return compute_match_score(dummy, jd)

def _match_score_fast(profile: dict, jd: str) -> dict:
    """
    Cached match score. Returns instantly for the same (profile, jd) pair.
    Uses st.cache_data keyed on (profile_blob, jd) — no stale session state.
    """
    if not jd.strip():
        return {"score": 0, "matched": [], "missing": [], "total": 0}
    from utils.resume_builder import _build_profile_blob
    blob = _build_profile_blob(profile)
    return _match_score_cached(blob, jd)

# ── Page config ───────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="MBA Job Hub — Rakshith S J",
    page_icon="💼",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# ── CSS ───────────────────────────────────────────────────────────────────────
st.markdown("""
<style>
html, body, [class*="css"] {
    font-size:16px !important;
    font-family:'Segoe UI','Inter',Arial,sans-serif !important;
}
.stTabs [data-baseweb="tab-list"] {
    gap:6px; background:#eef2ff; border-radius:12px; padding:5px 7px;
}
.stTabs [data-baseweb="tab"] {
    font-size:17px !important; font-weight:700 !important;
    padding:11px 26px !important; border-radius:8px !important; color:#374151 !important;
}
.stTabs [aria-selected="true"] { background:#3b82f6 !important; color:white !important; }
h1  { font-size:2.1rem !important; font-weight:800 !important; color:#111827 !important; }
h2  { font-size:1.6rem !important; font-weight:700 !important; color:#1f2937 !important; }
h3  { font-size:1.25rem !important; font-weight:700 !important; color:#374151 !important; }
.stButton>button {
    font-size:15px !important; padding:10px 22px !important;
    border-radius:8px !important; font-weight:700 !important;
}
.job-card {
    background:#fff; border:1px solid #e5e7eb; border-left:5px solid #3b82f6;
    border-radius:10px; padding:15px 18px; margin-bottom:12px;
}
.job-card-muted {
    background:#f9fafb; border:1px solid #e5e7eb; border-left:5px solid #9ca3af;
    border-radius:10px; padding:12px 16px; margin-bottom:10px; opacity:0.6;
}
.kw-yes { background:#dcfce7; color:#166534; border-radius:5px; padding:2px 8px;
          font-size:12px; font-weight:600; display:inline-block; margin:2px; }
.kw-no  { background:#fee2e2; color:#991b1b; border-radius:5px; padding:2px 8px;
          font-size:12px; font-weight:600; display:inline-block; margin:2px; }
.req-row { border-bottom:1px solid #f3f4f6; padding:6px 0; }
.score-box { border-radius:12px; padding:18px 24px; text-align:center;
             font-weight:800; font-size:2.8rem; margin-bottom:6px; }
[data-testid="metric-container"] {
    background:#f8faff; border:1px solid #dbeafe;
    border-radius:10px; padding:14px !important;
}
section[data-testid="stSidebar"] { display:none; }
.block-container { padding-top:1.2rem !important; }
</style>
""", unsafe_allow_html=True)

# ── Session state ─────────────────────────────────────────────────────────────
_DEFAULTS = [
    ("jobs",             []),
    ("jobs_loaded",      False),
    ("jobs_fetch_time",  None),
    ("jobs_not_relevant",set()),   # set of (title, company) tuples
    ("jd_text",          ""),
    ("jd_title",         ""),
    ("jd_company",       ""),
    ("jd_url",           ""),
    ("jd_keywords",      {}),
    ("jd_requirements",  []),
    ("match_result",     {}),
    ("profile",          copy.deepcopy(MASTER_PROFILE)),
    ("docx_bytes",       None),
    ("pdf_bytes",        None),
    ("resume_versions",  {}),
    ("ats_result",       None),
    ("build_log",        None),
]
for _k, _v in _DEFAULTS:
    if _k not in st.session_state:
        st.session_state[_k] = _v

# ── Requirement extractor (richer than keyword-only) ─────────────────────────
_REQ_PATTERNS = [
    (re.compile(r'\b(must|required|mandatory|essential|minimum)\b', re.I), "Required"),
    (re.compile(r'\b(preferred|preferable|nice to have|desirable|advantage|plus)\b', re.I), "Preferred"),
]
_CAT_HINTS = {
    "Tool / Software":    re.compile(r'\b(excel|sql|python|tableau|power bi|sap|crm|erp|salesforce|tally|mis|google analytics|looker|aws|azure|jira)\b', re.I),
    "Domain Skill":       re.compile(r'\b(financial analysis|reconciliation|variance|budgeting|forecasting|mis reporting|data analysis|business analysis|stakeholder|sla|kpi|process improvement|root cause|digital marketing|seo|sem)\b', re.I),
    "Education":          re.compile(r'\b(bachelor|master|mba|b\.?com|degree|diploma)\b', re.I),
    "Experience":         re.compile(r'\b(\d+[\+]?\s*(?:-\s*\d+)?\s*years?)\b', re.I),
    "Certification":      re.compile(r'\b(certif|pmp|cpa|cfa|scrum|six sigma)\b', re.I),
    "Soft Skill":         re.compile(r'\b(communication|leadership|teamwork|problem.solving|analytical|interpersonal|presentation|time management)\b', re.I),
}

def _extract_requirements(jd: str) -> list[dict]:
    """Parse JD into structured requirement rows."""
    sentences = re.split(r'[\n\r]+|(?<=[.!?])\s+', jd)
    rows = []
    seen = set()
    for sent in sentences:
        sent = sent.strip()
        if len(sent) < 12:
            continue
        key = sent.lower()[:80]
        if key in seen:
            continue
        seen.add(key)

        status = "Inferred"
        for pat, label in _REQ_PATTERNS:
            if pat.search(sent):
                status = label
                break

        category = "Other"
        for cat, pat in _CAT_HINTS.items():
            if pat.search(sent):
                category = cat
                break

        rows.append({"sentence": sent[:150], "status": status, "category": category})

    # Sort: Required first
    order = {"Required": 0, "Preferred": 1, "Inferred": 2}
    rows.sort(key=lambda r: order[r["status"]])
    return rows[:60]


# ── Header ────────────────────────────────────────────────────────────────────
st.markdown("## 💼 MBA Job Hub — Rakshith S J")
st.caption(
    "Business Analyst · Financial Analyst · Operations · Digital Marketing · Sales · Banking  "
    "|  Bengaluru · Mumbai · Mysuru  |  0-1 Year  |  200+ Companies: MNCs · Indian Conglomerates · Banks · NBFCs · Startups · Unicorns"
)

# ── Job card renderer (shared) — defined BEFORE tabs ─────────────────────────
def _render_job_cards(jobs_list: list, prefix: str):
    import hashlib as _hl
    SRC_COLOR = {
        "LinkedIn": "#0077b5", "Naukri": "#e74c3c",
        "Internshala": "#059669", "Indeed": "#2244ee",
        "Company Portal": "#7c3aed", "Google Jobs": "#ea4335", "Foundit": "#f59e0b",
    }
    EXP_COLOR = {"Internship": "#d97706", "0-1 Year": "#2563eb"}
    nr = st.session_state.jobs_not_relevant

    for job in jobs_list:
        sc       = SRC_COLOR.get(job["source"], "#6b7280")
        ec       = EXP_COLOR.get(job["experience"], "#2563eb")
        job_key  = (job["title"][:30].lower(), job["company"][:20].lower())
        uid      = _hl.md5((job["title"] + job["company"]).encode()).hexdigest()[:10]
        desc     = job.get("description", "")[:120]
        salary   = job.get("salary", "")
        is_walkin = job.get("job_type", "Regular") == "Walk-in Drive"

        with st.container():
            st.markdown(
                f'<div class="job-card">'
                f'<div style="font-size:17px;font-weight:700;color:#111827;margin-bottom:3px;">{job["title"]}'
                + (' <span style="background:#fef3c7;color:#92400e;border-radius:5px;padding:1px 7px;font-size:11px;font-weight:700;vertical-align:middle;">WALK-IN</span>' if is_walkin else "")
                + f'</div>'
                f'<div style="font-size:13px;color:#6b7280;margin-bottom:6px;">'
                f'🏢 {job["company"]} &nbsp;·&nbsp; 📍 {job["location"]} &nbsp;·&nbsp; ⏰ {job["posted"]}'
                f'</div>'
                f'<span style="background:#f0f9ff;color:{sc};border-radius:5px;padding:2px 8px;font-size:12px;font-weight:700;margin-right:4px;">{job["source"]}</span>'
                f'<span style="background:#eff6ff;color:{ec};border-radius:5px;padding:2px 8px;font-size:12px;font-weight:700;margin-right:4px;">{job["experience"]}</span>'
                + ('<span style="background:#fef3c7;color:#92400e;border-radius:5px;padding:2px 8px;font-size:12px;font-weight:700;margin-right:4px;">Walk-in Drive</span>' if is_walkin else "")
                + (f'<span style="background:#f0fdf4;color:#166534;border-radius:5px;padding:2px 8px;font-size:12px;font-weight:600;margin-right:4px;">💰 {salary}</span>' if salary else "")
                + (f'<br><small style="color:#64748b;">{desc}</small>' if desc else "")
                + '</div>',
                unsafe_allow_html=True,
            )
            ca, cb, cc, cd, ce = st.columns(5)
            ca.markdown(f"[🔗 Open Posting ↗]({job['apply_link']})")
            if cb.button("📋 Analyse", key=f"{prefix}_ana_{uid}"):
                st.session_state.jd_text    = desc
                st.session_state.jd_title   = job["title"]
                st.session_state.jd_company = job["company"]
                st.session_state.jd_url     = job["apply_link"]
                st.toast("Loaded to JD Analysis tab ✅")
            if cc.button("📄 Resume", key=f"{prefix}_res_{uid}"):
                st.session_state.jd_text    = desc
                st.session_state.jd_title   = job["title"]
                st.session_state.jd_company = job["company"]
                st.toast("Loaded to Resume Builder tab ✅")
            if cd.button("➕ Track", key=f"{prefix}_trk_{uid}"):
                ok = add_application(job)
                st.toast("Added to tracker! ✅") if ok else st.toast("Already tracked.")
            if ce.button("🚫 Not Relevant", key=f"{prefix}_nr_{uid}"):
                st.session_state.jobs_not_relevant.add(job_key)
                st.rerun()


tab1, tab2, tab3, tab4 = st.tabs([
    "🔍  Job Search",
    "📋  JD Analysis",
    "📄  Resume Builder",
    "📊  Application Tracker",
])

# ══════════════════════════════════════════════════════════════════════════════
# TAB 1 — JOB SEARCH & DISCOVERY
# ══════════════════════════════════════════════════════════════════════════════
with tab1:
    st.markdown("### 🔍 Live Job Search — Last 24 Hours")
    st.caption("LinkedIn · Naukri · Internshala · Indeed · Google Jobs · Foundit · Walk-in Drives · 200+ companies: Indian IT · MNCs · Banks · NBFCs · Startups · Unicorns · Conglomerates")

    # ── Search controls ───────────────────────────────────────────────────────
    c_btn, c_info = st.columns([2, 5])
    with c_btn:
        search_clicked = st.button("🚀 Search Jobs Now", type="primary", use_container_width=True)

    if search_clicked:
        import time as _t
        t0 = _t.time()
        with st.spinner("Fetching from all sources in parallel… (15–45 s)"):
            jobs = fetch_all_jobs()
            st.session_state.jobs            = jobs
            st.session_state.jobs_loaded     = True
            st.session_state.jobs_fetch_time = round(_t.time() - t0, 1)

    if st.session_state.jobs_loaded:
        with c_info:
            st.success(
                f"✅ **{len(st.session_state.jobs)} jobs** found in "
                f"{st.session_state.jobs_fetch_time}s "
                f"— refreshed {datetime.datetime.now().strftime('%I:%M %p')}"
            )

    sub_s1, sub_s2, sub_s3 = st.tabs(["📋 All Results", "🎯 Browse by Role", "💾 Saved Jobs"])

    # ── Sub-tab: All Results ──────────────────────────────────────────────────
    with sub_s1:
        if st.session_state.jobs_loaded and st.session_state.jobs:
            jobs = st.session_state.jobs
            nr   = st.session_state.jobs_not_relevant

            with st.expander("🎛️ Filters", expanded=True):
                f1, f2, f3, f4, f5 = st.columns(5)
                all_sources   = ["All"] + sorted({j["source"]   for j in jobs})
                all_exp_types = ["All", "Regular", "Walk-in Drive", "Internship"]
                all_locs      = ["All"] + sorted({j["location"].split(",")[0].strip() for j in jobs if j.get("location")})
                cat_opts      = ["All Categories"] + list(ROLE_CATEGORIES.keys())
                cat_sel   = f1.selectbox("Category",  cat_opts,    key="s1_cat")
                src_sel   = f2.selectbox("Platform",  all_sources, key="s1_src")
                exp_sel   = f3.selectbox("Type",      all_exp_types, key="s1_exp")
                loc_sel   = f4.selectbox("City",      all_locs,    key="s1_loc")
                search_kw = f5.text_input("Search",   placeholder="e.g. Analyst", key="s1_kw")
                show_nr   = st.checkbox("Show 'Not Relevant' jobs", value=False, key="s1_nr")

            filtered = jobs[:]
            if not show_nr:
                filtered = [j for j in filtered if (j["title"][:30].lower(), j["company"][:20].lower()) not in nr]
            if cat_sel != "All Categories":
                pool = [r.lower() for r in ROLE_CATEGORIES.get(cat_sel, TARGET_ROLES)]
                filtered = [j for j in filtered if any(r in j["title"].lower() for r in pool)]
            if src_sel != "All":
                filtered = [j for j in filtered if j["source"] == src_sel]
            if exp_sel == "Walk-in Drive":
                filtered = [j for j in filtered if j.get("job_type") == "Walk-in Drive"]
            elif exp_sel == "Regular":
                filtered = [j for j in filtered if j.get("job_type", "Regular") == "Regular" and j.get("experience") != "Internship"]
            elif exp_sel == "Internship":
                filtered = [j for j in filtered if j.get("experience") == "Internship"]
            if loc_sel != "All":
                filtered = [j for j in filtered if loc_sel.lower() in j["location"].lower()]
            if search_kw:
                q = search_kw.lower()
                filtered = [j for j in filtered if q in j["title"].lower() or q in j["company"].lower()]

            sort_opt = st.selectbox("Sort by", ["Relevance", "Company A–Z", "Platform"], key="s1_sort")
            if sort_opt == "Company A–Z":
                filtered = sorted(filtered, key=lambda j: j["company"].lower())
            elif sort_opt == "Platform":
                filtered = sorted(filtered, key=lambda j: j["source"])

            st.markdown(f"**{len(filtered)} openings**")
            _render_job_cards(filtered, prefix="s1")
        elif st.session_state.jobs_loaded:
            st.warning("No results. Job sites may be rate-limiting — retry in a few minutes.")
        else:
            st.info("👆 Click **Search Jobs Now** above.")

    # ── Sub-tab: Browse by Role ───────────────────────────────────────────────
    with sub_s2:
        if not st.session_state.jobs_loaded or not st.session_state.jobs:
            st.info("Search jobs first, then browse by category here.")
        else:
            jobs = st.session_state.jobs
            nr   = st.session_state.jobs_not_relevant

            cat_choice = st.radio(
                "Select Category", ["🔎 All"] + list(ROLE_CATEGORIES.keys()),
                horizontal=True, key="br_cat",
            )
            type_f = st.selectbox("Type", ["All", "Full-time (0-1 Yr)", "Walk-in Drive", "Internship"], key="br_type")

            pool = TARGET_ROLES if cat_choice == "🔎 All" else ROLE_CATEGORIES.get(cat_choice, TARGET_ROLES)
            browse = [j for j in jobs if any(r.lower() in j["title"].lower() for r in pool)
                      and (j["title"][:30].lower(), j["company"][:20].lower()) not in nr]
            if type_f == "Full-time (0-1 Yr)":
                browse = [j for j in browse if j.get("experience") != "Internship" and j.get("job_type","Regular") == "Regular"]
            elif type_f == "Walk-in Drive":
                browse = [j for j in browse if j.get("job_type") == "Walk-in Drive"]
            elif type_f == "Internship":
                browse = [j for j in browse if j.get("experience") == "Internship"]

            b1, b2, b3, b4, b5 = st.columns(5)
            b1.metric("Total",        len(browse))
            b2.metric("Full-time",    sum(1 for j in browse if j.get("experience") != "Internship" and j.get("job_type","Regular") == "Regular"))
            b3.metric("Internships",  sum(1 for j in browse if j.get("experience") == "Internship"))
            b4.metric("Walk-in Drives", sum(1 for j in browse if j.get("job_type") == "Walk-in Drive"))
            b5.metric("Company Portal", sum(1 for j in browse if j.get("source") == "Company Portal"))

            st.markdown(f"**{len(browse)} openings**")
            _render_job_cards(browse, prefix="br")

    # ── Sub-tab: Saved Jobs ───────────────────────────────────────────────────
    with sub_s3:
        df = get_all_applications()
        if df.empty:
            st.info("No saved applications yet.")
        else:
            st.markdown(f"**{len(df)} applications in tracker**")
            for _, row in df.head(20).iterrows():
                status = str(row.get("Status", "Saved"))
                color  = STATUS_COLORS.get(status, "#6b7280")
                st.markdown(
                    f"<div style='border-left:4px solid {color};padding:6px 12px;margin:4px 0;"
                    f"background:#f7f8fa;border-radius:4px;'>"
                    f"<b>{row['Job Title']}</b> @ {row['Company']}  "
                    f"<span style='color:{color};font-weight:600;font-size:12px;'>{status}</span>"
                    f"</div>",
                    unsafe_allow_html=True,
                )

# ══════════════════════════════════════════════════════════════════════════════
# TAB 2 — JD ANALYSIS
# ══════════════════════════════════════════════════════════════════════════════
with tab2:
    st.markdown("### 📋 Job Description Analysis")
    st.caption("Full requirement extraction · keyword map · gap analysis · comparison report")

    jd_col, meta_col = st.columns([3, 1])
    with jd_col:
        jd_input = st.text_area(
            "Paste Complete Job Description *",
            value=st.session_state.get("jd_text", ""),
            height=240,
            placeholder="Paste the full JD here — responsibilities, qualifications, tools, and any other text.",
            key="jd_textarea",
        )
    with meta_col:
        jd_title_in   = st.text_input("Job Title",   value=st.session_state.get("jd_title", ""),   key="jd_title_in")
        jd_company_in = st.text_input("Company",     value=st.session_state.get("jd_company", ""), key="jd_company_in")
        jd_url_in     = st.text_input("Posting URL", value=st.session_state.get("jd_url", ""),     key="jd_url_in",
                                      placeholder="https://...")

    ca2, cb2, cc2 = st.columns(3)
    do_analyse = ca2.button("🔍 Analyse Now", type="primary", use_container_width=True)
    do_save    = cb2.button("💾 Save to Tracker", use_container_width=True)
    do_resume  = cc2.button("📄 Build Resume for This Job", use_container_width=True)

    if do_save and jd_title_in and jd_company_in:
        ok = add_application({
            "title": jd_title_in, "company": jd_company_in,
            "source": "Manual", "apply_link": jd_url_in,
            "description": jd_input,
        })
        st.toast("Saved to tracker ✅") if ok else st.toast("Already in tracker.")

    if do_resume:
        st.session_state.jd_text    = jd_input
        st.session_state.jd_title   = jd_title_in
        st.session_state.jd_company = jd_company_in
        st.toast("Loaded to Resume Builder tab ✅")

    if do_analyse:
        if not jd_input.strip():
            st.error("Paste a job description first.")
        else:
            st.session_state.jd_text         = jd_input
            st.session_state.jd_title        = jd_title_in
            st.session_state.jd_company      = jd_company_in
            st.session_state.jd_url          = jd_url_in
            st.session_state.jd_keywords     = extract_jd_keywords(jd_input)
            st.session_state.jd_requirements = _extract_requirements(jd_input)
            st.session_state.match_result    = _match_score_fast(st.session_state.profile, jd_input)

    # ── Results ───────────────────────────────────────────────────────────────
    kw_data = st.session_state.get("jd_keywords", {})
    mr      = st.session_state.get("match_result", {})
    reqs    = st.session_state.get("jd_requirements", [])

    if kw_data or reqs:
        st.divider()
        score = mr.get("score", 0)
        col   = "#22c55e" if score >= 70 else ("#f59e0b" if score >= 50 else "#ef4444")

        # Score banner
        sc1, sc2 = st.columns([1, 3])
        with sc1:
            st.markdown(
                f'<div class="score-box" style="background:{col}18;color:{col};border:2px solid {col};">'
                f'{score}%</div>'
                f'<p style="text-align:center;color:{col};font-weight:600;font-size:13px;">Estimated Match</p>',
                unsafe_allow_html=True,
            )
            st.caption("Internal estimate · not an official ATS score.")
        with sc2:
            m_c = len(mr.get("matched", []))
            t_c = mr.get("total", 0)
            st.markdown(f"**{m_c} / {t_c} keywords matched**")
            st.progress(score / 100)
            if mr.get("matched"):
                st.markdown(
                    "**✅ Matched:** " +
                    " ".join(f'<span class="kw-yes">{k}</span>' for k in mr["matched"][:22]),
                    unsafe_allow_html=True,
                )
            if mr.get("missing"):
                st.markdown(
                    "**❌ Missing:** " +
                    " ".join(f'<span class="kw-no">{k}</span>' for k in mr["missing"][:22]),
                    unsafe_allow_html=True,
                )

        # Sub-tabs inside analysis
        at1, at2, at3 = st.tabs(["🗂️ Keyword Map", "📝 Requirements", "🆚 Gap Report"])

        with at1:
            CAT_ICONS = {
                "tools": ("🛠️", "Software & Tools"), "domain": ("📊", "Domain Skills"),
                "experience": ("📅", "Experience"),   "education": ("🎓", "Education"),
                "certs": ("🏆", "Certifications"),
            }
            matched_set = {k.lower() for k in mr.get("matched", [])}
            for cat_key, (icon, label) in CAT_ICONS.items():
                kws = kw_data.get(cat_key, [])
                if not kws:
                    continue
                pills = " ".join(
                    f'<span class="kw-{"yes" if k.lower() in matched_set else "no"}">{k}</span>'
                    for k in kws
                )
                st.markdown(
                    f'<div style="margin:8px 0;">'
                    f'<span style="font-weight:700;font-size:14px;">{icon} {label}</span><br>'
                    f'<div style="margin-top:4px;">{pills}</div></div>',
                    unsafe_allow_html=True,
                )

        with at2:
            if reqs:
                STATUS_ICON = {"Required": "🔴", "Preferred": "🟡", "Inferred": "🔵"}
                filt_s  = st.multiselect("Filter status", ["Required","Preferred","Inferred"],
                                         default=["Required","Preferred"], key="req_filt")
                filt_c  = st.multiselect("Filter category",
                                         list({r["category"] for r in reqs}), default=[], key="req_cat")
                shown   = [r for r in reqs if r["status"] in (filt_s or ["Required","Preferred","Inferred"])]
                if filt_c:
                    shown = [r for r in shown if r["category"] in filt_c]
                st.markdown(f"**{len(shown)} requirements shown**")

                # Table header
                hc1, hc2, hc3 = st.columns([5, 1, 1])
                hc1.markdown("**Requirement**")
                hc2.markdown("**Status**")
                hc3.markdown("**Category**")
                st.divider()
                for r in shown[:40]:
                    rc1, rc2, rc3 = st.columns([5, 1, 1])
                    rc1.markdown(r["sentence"])
                    rc2.markdown(STATUS_ICON.get(r["status"], "⚪") + f" {r['status']}")
                    rc3.markdown(f"_{r['category']}_")
                    st.markdown('<div class="req-row"></div>', unsafe_allow_html=True)
            else:
                st.info("Run analysis to see extracted requirements.")

        with at3:
            st.markdown("#### 🆚 Gap Report — JD vs Your Profile")
            if mr.get("matched"):
                st.success(f"**{len(mr['matched'])} keywords confirmed in your profile:**")
                st.markdown(" ".join(f'<span class="kw-yes">{k}</span>' for k in mr["matched"]),
                            unsafe_allow_html=True)
            if mr.get("missing"):
                st.error(f"**{len(mr['missing'])} keywords not found in your profile:**")
                st.markdown(" ".join(f'<span class="kw-no">{k}</span>' for k in mr["missing"]),
                            unsafe_allow_html=True)
                st.markdown("---")
                st.markdown("**Recommended actions:**")
                for kw in mr["missing"]:
                    st.markdown(
                        f"- **{kw}** — add to your Skills or Experience section in the Resume Builder "
                        "if you genuinely have this skill."
                    )
            required_missing = [r for r in reqs if r["status"] == "Required"
                                 and not any(kw in r["sentence"].lower()
                                             for kw in mr.get("matched", []))]
            if required_missing:
                st.warning(f"**{len(required_missing)} required items may not be addressed:**")
                for r in required_missing[:8]:
                    st.markdown(f"- {r['sentence'][:120]}")

            st.markdown("---")
            st.caption(
                "⚠️ Match assessment is based on keyword detection in your stored profile text. "
                "Manually review each gap — do not add skills you don't actually have."
            )
    elif not jd_input.strip():
        st.info("👆 Paste a job description and click **Analyse Now**.")

# ══════════════════════════════════════════════════════════════════════════════
# TAB 3 — ATS RESUME BUILDER
# ══════════════════════════════════════════════════════════════════════════════
with tab3:
    st.markdown("### 📄 ATS Resume Builder")
    st.caption(
        "Paste a JD → missing verified keywords auto-injected into Skills → "
        "summary tailored to the role → download DOCX + PDF."
    )

    p = st.session_state.profile

    # ── Step 1 — Job Details ──────────────────────────────────────────────────
    st.markdown("#### Step 1 — Job Details")
    r1a, r1b = st.columns(2)
    job_title_rb   = r1a.text_input("Job Title",  value=st.session_state.get("jd_title", ""),   key="rb_title")
    job_company_rb = r1b.text_input("Company",    value=st.session_state.get("jd_company", ""), key="rb_company")
    jd_rb = st.text_area(
        "Job Description (paste here or loaded from JD Analysis tab)",
        value=st.session_state.get("jd_text", ""),
        height=150, key="rb_jd",
    )

    # ── Live pre-build match bar ──────────────────────────────────────────────
    if jd_rb.strip():
        lmr = _match_score_fast(p, jd_rb)
        lsc = lmr["score"]
        lc  = "#22c55e" if lsc >= 70 else ("#f59e0b" if lsc >= 50 else "#ef4444")
        st.markdown(
            f'<div style="background:{lc}18;border:1px solid {lc};border-radius:8px;'
            f'padding:8px 14px;margin:6px 0;">'
            f'<b style="color:{lc};font-size:17px;">Current profile match: {lsc}%</b>'
            f'&nbsp;<span style="font-size:13px;color:#57606a;">'
            f'{len(lmr["matched"])}/{lmr["total"]} keywords matched — '
            f'build will auto-inject verified missing keywords</span></div>',
            unsafe_allow_html=True,
        )
        if lmr["missing"]:
            st.markdown(
                "**JD keywords not yet in profile:** " +
                " ".join(f'<span class="kw-no">{k}</span>' for k in lmr["missing"][:20]),
                unsafe_allow_html=True,
            )

    st.divider()

    # ── Step 2 — Review / Edit Profile ───────────────────────────────────────
    st.markdown("#### Step 2 — Review / Edit Profile  *(optional)*")

    with st.expander("👤 Personal Details"):
        c1, c2 = st.columns(2)
        p["name"]     = c1.text_input("Full Name",  value=p.get("name",""))
        p["subtitle"] = c2.text_input("Subtitle",   value=p.get("subtitle",""))
        p["phone"]    = c1.text_input("Phone",      value=p.get("phone",""))
        p["email"]    = c2.text_input("Email",      value=p.get("email",""))
        p["linkedin"] = c1.text_input("LinkedIn",   value=p.get("linkedin",""))
        p["city"]     = c2.text_input("City",       value=p.get("city",""))

    with st.expander("✍️ Professional Summary  *(auto-tailored on build)*"):
        p["summary"] = st.text_area(
            "Base summary (will be replaced by role-specific summary on build)",
            value=p.get("summary",""), height=100, key="master_sum",
        )
        if job_title_rb or jd_rb.strip():
            preview_sum = _role_summary(job_title_rb, jd_rb)
            st.info(f"**Summary that will go into the resume for '{job_title_rb or 'this role'}':**\n\n{preview_sum}")

    with st.expander("💼 Professional Experience"):
        for i, exp in enumerate(p.get("experience", [])):
            st.markdown(f"**Position {i+1}**")
            c1, c2 = st.columns([2,1])
            exp["title"]    = c1.text_input("Title",    value=exp.get("title",""),    key=f"et{i}")
            exp["company"]  = c1.text_input("Company",  value=exp.get("company",""),  key=f"ec{i}")
            exp["duration"] = c2.text_input("Duration", value=exp.get("duration",""), key=f"ed{i}")
            pts = st.text_area("Bullets (one per line)", value="\n".join(exp.get("points",[])), height=110, key=f"ep{i}")
            exp["points"] = [x.strip() for x in pts.split("\n") if x.strip()]

    with st.expander("🏢 Internships"):
        for i, intern in enumerate(p.get("internships", [])):
            st.markdown(f"**Internship {i+1}**")
            c1, c2 = st.columns([2,1])
            intern["title"]    = c1.text_input("Title",    value=intern.get("title",""),    key=f"it{i}")
            intern["company"]  = c1.text_input("Company",  value=intern.get("company",""),  key=f"ic{i}")
            intern["duration"] = c2.text_input("Duration", value=intern.get("duration",""), key=f"id{i}")
            pts = st.text_area("Bullets", value="\n".join(intern.get("points",[])), height=80, key=f"ip{i}")
            intern["points"] = [x.strip() for x in pts.split("\n") if x.strip()]

    with st.expander("🚀 Projects"):
        for i, proj in enumerate(p.get("projects",[])):
            c1, c2 = st.columns([1,2])
            proj["title"] = c1.text_input("Title", value=proj.get("title",""), key=f"prt{i}")
            proj["desc"]  = c2.text_area("Description", value=proj.get("desc",""), height=80, key=f"prd{i}")

    with st.expander("🛠️ Skills  *(missing verified keywords auto-added on build)*"):
        for group in list(p.get("skill_groups",{}).keys()):
            raw = st.text_input(group, value=" | ".join(p["skill_groups"][group]), key=f"sg_{group}")
            p["skill_groups"][group] = [s.strip() for s in raw.split("|") if s.strip()]

    with st.expander("🎓 Education"):
        for i, edu in enumerate(p.get("education",[])):
            c1, c2, c3 = st.columns([2,2,1])
            edu["degree"]  = c1.text_input("Degree",  value=edu.get("degree",""),  key=f"edud{i}")
            edu["college"] = c2.text_input("College", value=edu.get("college",""), key=f"educ{i}")
            edu["year"]    = c3.text_input("Year",    value=edu.get("year",""),    key=f"eduy{i}")

    with st.expander("🏆 Certifications, Achievements & Languages"):
        certs_raw = st.text_area("Certifications (one per line)", value="\n".join(p.get("certifications",[])), height=80, key="certs_in")
        ach_raw   = st.text_area("Achievements (one per line)",   value="\n".join(p.get("achievements",[])),   height=60, key="ach_in")
        lang_raw  = st.text_input("Languages (pipe-separated)",   value=" | ".join(p.get("languages",[])),     key="lang_in")
        p["certifications"] = [c.strip() for c in certs_raw.split("\n") if c.strip()]
        p["achievements"]   = [a.strip() for a in ach_raw.split("\n")   if a.strip()]
        p["languages"]      = [l.strip() for l in lang_raw.split("|")   if l.strip()]

    st.session_state.profile = p
    st.divider()

    # ── Step 3 — Build & Download ─────────────────────────────────────────────
    st.markdown("#### Step 3 — Build & Download")
    rb_c1, rb_c2 = st.columns([2,1])
    page_size = rb_c2.selectbox("Page Size", ["A4","Letter"], key="rb_ps")
    build_btn = rb_c1.button("⚡ Build Tailored Resume", type="primary", use_container_width=True)

    if build_btn:
        if not p.get("name"):
            st.error("Name is required.")
        else:
            with st.spinner("Tailoring profile and building resume…"):
                # 1. Tailor: inject missing verified keywords + role summary
                tailored_p, change_log = tailor_profile_for_jd(p, job_title_rb, jd_rb)
                # 2. Build files from the TAILORED profile
                docx_b = build_docx(tailored_p, job_title_rb, jd_rb)
                pdf_b  = build_pdf(tailored_p,  job_title_rb, jd_rb, page_size=page_size)
                # 3. Score against the tailored profile
                fsc = compute_match_score(tailored_p, jd_rb) if jd_rb.strip() else {"score":0,"matched":[],"missing":[],"total":0}

            st.session_state.docx_bytes   = docx_b
            st.session_state.pdf_bytes    = pdf_b
            st.session_state.ats_result   = fsc
            st.session_state.build_log    = change_log

            import datetime as _dt
            vid  = _dt.datetime.now().strftime("%Y%m%d_%H%M%S")
            vkey = f"{job_title_rb or 'General'} @ {job_company_rb or 'N/A'} ({vid})"
            st.session_state.resume_versions[vkey] = {
                "job_title": job_title_rb, "company": job_company_rb,
                "created":   _dt.datetime.now().strftime("%d %b %Y %H:%M"),
                "score":     fsc.get("score", 0),
                "docx":      docx_b, "pdf": pdf_b,
            }
            st.rerun()

    # ── Results panel (shown after build) ────────────────────────────────────
    if st.session_state.get("docx_bytes"):
        fname = p.get("name","Resume").replace(" ","_")
        if job_title_rb:
            fname += "_" + job_title_rb.replace(" ","_")[:25]

        ats = st.session_state.ats_result or {}
        sc  = ats.get("score", 0)
        c   = "#22c55e" if sc >= 70 else ("#f59e0b" if sc >= 50 else "#ef4444")

        # ── What changed banner ──────────────────────────────────────────────
        log = st.session_state.get("build_log", {})
        if log:
            # Summary
            if log.get("summary_changed"):
                st.success(f"✅ **Summary rewritten** for **{job_title_rb or 'this role'}** using JD Tier-1 keywords.")
                with st.expander("📝 View tailored summary"):
                    st.write(log["new_summary"])

            # Skills injected (Bucket A)
            all_added = [s for grp in log.get("skills_added", {}).values() for s in grp]
            if all_added:
                pills = " ".join(
                    f'<span class="kw-yes" style="font-size:13px">+ {s}</span>'
                    for s in all_added
                )
                st.success(f"✅ **{len(all_added)} JD keyword(s) injected into Skills** (Bucket A — fully supported):")
                st.markdown(pills, unsafe_allow_html=True)
                for grp, items in log["skills_added"].items():
                    st.caption(f"  Added to **{grp}**: {', '.join(items)}")
            else:
                st.info("ℹ️ All Bucket A keywords already present — Skills section already covers this JD.")

            # Bridge sentences added (Bucket B)
            b_added = log.get("bucket_b_added", [])
            if b_added:
                st.info(
                    f"ℹ️ **{len(b_added)} adjacent keyword(s) covered via bridge sentences** "
                    f"(Bucket B — truthful context added to Experience bullets): "
                    + ", ".join(f"`{k}`" for k in b_added)
                )

            # Genuine gaps (Bucket C)
            not_added = log.get("keywords_not_added", [])
            if not_added:
                with st.expander(f"⚠️ {len(not_added)} JD keyword(s) not in verified background (Bucket C — Gaps)"):
                    st.warning(
                        "These JD keywords have no truthful basis in Rakshith's master resume. "
                        "Not added. Add manually only if you genuinely have this skill."
                    )
                    for kw in not_added:
                        st.markdown(f"- `{kw}`")

        # ── ATS score ────────────────────────────────────────────────────────
        if jd_rb.strip():
            st.markdown(
                f"**ATS Match Score (after tailoring):** "
                f"<span style='color:{c};font-size:22px;font-weight:900;'>{sc}%</span>"
                f" &nbsp;<span style='font-size:13px;color:#6b7280;'>"
                f"{ats.get('total',0)} JD keywords detected</span>",
                unsafe_allow_html=True,
            )
            if ats.get("matched"):
                st.markdown(
                    "**In resume:** " +
                    " ".join(f'<span class="kw-yes">{k}</span>' for k in ats["matched"][:25]),
                    unsafe_allow_html=True,
                )
            if ats.get("missing"):
                st.markdown(
                    "**Still missing (not in verified background):** " +
                    " ".join(f'<span class="kw-no">{k}</span>' for k in ats["missing"][:15]),
                    unsafe_allow_html=True,
                )

        st.divider()

        # ── Download buttons ─────────────────────────────────────────────────
        d1, d2 = st.columns(2)
        if st.session_state.get("docx_bytes"):
            d1.download_button(
                "⬇️ Download DOCX",
                data=st.session_state.docx_bytes,
                file_name=f"{fname}_ATS_Resume.docx",
                mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                type="primary", use_container_width=True,
            )
        else:
            d1.warning("DOCX not available (python-docx not installed).")
        if st.session_state.get("pdf_bytes"):
            d2.download_button(
                "⬇️ Download PDF",
                data=st.session_state.pdf_bytes,
                file_name=f"{fname}_ATS_Resume.pdf",
                mime="application/pdf",
                use_container_width=True,
            )
        else:
            d2.warning("PDF not available (fpdf2 not installed).")
        st.caption(
            "✅ ATS-safe · single column · Calibri · no tables · selectable PDF text · "
            "Summary → Skills → Education → Experience → Internships → Projects → Certs → Languages"
        )

    # ── Version history ───────────────────────────────────────────────────────
    if st.session_state.resume_versions:
        st.divider()
        st.markdown("#### 📂 Resume Version History (this session)")
        for vk, vv in sorted(st.session_state.resume_versions.items(), reverse=True):
            vc1, vc2, vc3, vc4 = st.columns([3,1,1,1])
            vc1.markdown(f"**{vk}**  \n_{vv['created']}_")
            vsc = vv.get("score",0)
            vc2.markdown(
                f'<span style="color:{"#22c55e" if vsc>=70 else "#f59e0b" if vsc>=50 else "#ef4444"};'
                f'font-weight:700;">{vsc}%</span>',
                unsafe_allow_html=True,
            )
            if vv.get("docx"):
                vc3.download_button("DOCX", data=vv["docx"],
                    file_name=f"{vk[:25]}_Resume.docx",
                    mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                    key=f"dlx_{vk[:15]}")
            if vv.get("pdf"):
                vc4.download_button("PDF", data=vv["pdf"],
                    file_name=f"{vk[:25]}_Resume.pdf",
                    mime="application/pdf", key=f"dlp_{vk[:15]}")

    st.caption("⚠️ Only verified information is included. Master profile is never overwritten — each build creates a fresh tailored copy.")

# ══════════════════════════════════════════════════════════════════════════════
# TAB 4 — APPLICATION TRACKER
# ══════════════════════════════════════════════════════════════════════════════
with tab4:
    st.markdown("### 📊 Application Tracker")
    st.caption("Track every application · status · interview dates · follow-ups · recruiter info · export CSV")

    stats = get_stats()
    m1,m2,m3,m4,m5,m6 = st.columns(6)
    m1.metric("📨 Total",      stats["total"])
    m2.metric("✉️ Applied",     stats["applied"])
    m3.metric("📝 Assessment",  stats["assessments"])
    m4.metric("🗓️ Interviews",  stats["interviews"])
    m5.metric("✅ Offers",       stats["offers"])
    m6.metric("❌ Rejected",     stats["rejected"])

    if stats["upcoming_interviews"]:
        st.success("📅 **Upcoming Interviews:** " + " · ".join(
            f"{i['title']} @ {i['company']} ({i['date']})" for i in stats["upcoming_interviews"]))
    if stats["overdue_followups"]:
        st.warning("⏰ **Overdue Follow-ups:** " + " · ".join(
            f"{f['title']} @ {f['company']} (due {f['date']})" for f in stats["overdue_followups"]))

    st.divider()

    with st.expander("➕ Add Application Manually"):
        with st.form("add_job_form"):
            f1, f2 = st.columns(2)
            m_title    = f1.text_input("Job Title *",     placeholder="Business Analyst")
            m_company  = f2.text_input("Company *",       placeholder="HDFC Bank")
            m_loc      = f1.text_input("Location",        placeholder="Bengaluru")
            m_src      = f2.text_input("Job Platform",    placeholder="LinkedIn")
            m_link     = f1.text_input("Job Posting URL", placeholder="https://...")
            m_salary   = f2.text_input("Salary Range",    placeholder="₹8–10 LPA")
            m_dead     = f1.date_input("Application Deadline", value=None)
            m_arr      = f2.selectbox("Work Arrangement", ["On-site","Hybrid","Remote"])
            m_jtype    = f1.selectbox("Job Type", ["Regular", "Walk-in Drive"])
            m_rec_name = f2.text_input("Recruiter Name",  placeholder="Optional")
            m_rec_mail = f1.text_input("Recruiter Email", placeholder="Optional")
            m_status   = st.selectbox("Initial Status", STATUS_OPTIONS)
            m_notes    = st.text_area("Notes / Next Action", height=60)

            if st.form_submit_button("➕ Add Application", type="primary"):
                if m_title and m_company:
                    ok = add_application({
                        "title": m_title, "company": m_company,
                        "location": m_loc, "source": m_src,
                        "apply_link": m_link, "salary": m_salary,
                        "deadline": str(m_dead) if m_dead else "",
                        "work_arrangement": m_arr, "notes": m_notes,
                        "job_type": m_jtype,
                        "description": st.session_state.get("jd_text",""),
                    })
                    if ok:
                        all_df = get_all_applications()
                        new_id = int(all_df.iloc[-1]["ID"])
                        update_status(new_id, m_status)
                        from utils.tracker import update_application as _ua
                        _ua(new_id, {"Recruiter Name": m_rec_name, "Recruiter Email": m_rec_mail})
                        st.success("✅ Added!")
                        st.rerun()
                    else:
                        st.info("Already in tracker.")
                else:
                    st.error("Job Title and Company are required.")

    df = get_all_applications()
    if df.empty:
        st.info("No applications yet. Search jobs and click ➕ Track, or add manually above.")
    else:
        tf1, tf2, tf3, tf4 = st.columns(4)
        status_f  = tf1.selectbox("Filter Status",   ["All"]+STATUS_OPTIONS, key="tr_sf")
        jtype_f   = tf2.selectbox("Job Type",        ["All","Regular","Walk-in Drive"], key="tr_jt")
        search_f  = tf3.text_input("Search",  key="tr_search", placeholder="title / company")
        sort_f    = tf4.selectbox("Sort by",  ["Date Saved ↓","Status","Company"], key="tr_sort")

        view = df.copy()
        if status_f != "All":
            view = view[view["Status"] == status_f]
        if jtype_f != "All" and "Job Type" in view.columns:
            view = view[view["Job Type"].fillna("Regular") == jtype_f]
        if search_f:
            q    = search_f.lower()
            mask = view["Job Title"].str.lower().str.contains(q, na=False) | view["Company"].str.lower().str.contains(q, na=False)
            view = view[mask]
        if sort_f == "Status":
            ord_map = {s:i for i,s in enumerate(STATUS_OPTIONS)}
            view = view.assign(_o=view["Status"].map(ord_map)).sort_values("_o").drop(columns="_o")
        elif sort_f == "Company":
            view = view.sort_values("Company")
        else:
            view = view.sort_values("Date Saved", ascending=False)

        st.markdown(f"**{len(view)} application{'s' if len(view)!=1 else ''}**")

        for _, row in view.iterrows():
            app_id   = int(row["ID"])
            status   = str(row.get("Status","Saved"))
            color    = STATUS_COLORS.get(status, "#6b7280")
            is_walkin = str(row.get("Job Type","Regular")) == "Walk-in Drive"

            with st.container():
                ha, hb, hc, hd = st.columns([3,2,2,1])
                with ha:
                    walkin_badge = ' <span style="background:#fef3c7;color:#92400e;border-radius:4px;padding:1px 6px;font-size:11px;font-weight:700;">WALK-IN</span>' if is_walkin else ""
                    st.markdown(f"**{row['Job Title']}** @ {row['Company']}" + walkin_badge, unsafe_allow_html=True)
                    meta = " · ".join(filter(None,[
                        str(row.get("Location","")),
                        str(row.get("Work Arrangement","")),
                        f"💰 {row['Salary Range']}" if str(row.get("Salary Range","")) not in ("","nan") else "",
                        f"Saved: {row.get('Date Saved','')}",
                    ]))
                    st.caption(meta)
                    link = str(row.get("Apply Link",""))
                    if link not in ("","nan"):
                        st.markdown(f"[🔗 Job Posting]({link})")
                    rec = str(row.get("Recruiter Name",""))
                    if rec not in ("","nan"):
                        rec_email = str(row.get("Recruiter Email",""))
                        st.caption(f"👤 Recruiter: {rec}" + (f" · {rec_email}" if rec_email not in ("","nan") else ""))

                with hb:
                    cur_idx = STATUS_OPTIONS.index(status) if status in STATUS_OPTIONS else 0
                    new_st  = st.selectbox("Status", STATUS_OPTIONS, index=cur_idx,
                                           key=f"stat_{app_id}", label_visibility="collapsed")
                    if new_st != status:
                        update_status(app_id, new_st); st.rerun()

                with hc:
                    fu_val = str(row.get("Follow Up Date",""))
                    iv_val = str(row.get("Interview Date",""))
                    nv_val = str(row.get("Notes",""))
                    with st.expander("📝 Details"):
                        nfu = st.text_input("Follow-up Date", value=fu_val if fu_val!="nan" else "", key=f"fu_{app_id}", placeholder="YYYY-MM-DD")
                        niv = st.text_input("Interview Date",  value=iv_val if iv_val!="nan" else "", key=f"iv_{app_id}", placeholder="YYYY-MM-DD")
                        nnt = st.text_area("Notes",            value=nv_val if nv_val!="nan" else "", key=f"nt_{app_id}", height=60)
                        nr_nm = st.text_input("Recruiter Name",  value=str(row.get("Recruiter Name","")) if str(row.get("Recruiter Name",""))!="nan" else "", key=f"rn_{app_id}")
                        nr_em = st.text_input("Recruiter Email", value=str(row.get("Recruiter Email","")) if str(row.get("Recruiter Email",""))!="nan" else "", key=f"re_{app_id}")
                        if st.button("💾 Save Details", key=f"sv_{app_id}"):
                            from utils.tracker import update_application as _ua2
                            _ua2(app_id, {
                                "Follow Up Date": nfu, "Interview Date": niv,
                                "Notes": nnt, "Recruiter Name": nr_nm, "Recruiter Email": nr_em,
                            })
                            st.toast("Saved ✅")

                with hd:
                    if st.button("🗑️", key=f"del_{app_id}", help="Delete"):
                        delete_application(app_id); st.rerun()
                st.divider()

        csv_data = df.to_csv(index=False).encode("utf-8")
        st.download_button("📤 Export CSV", data=csv_data,
            file_name="job_applications.csv", mime="text/csv")
