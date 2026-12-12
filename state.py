"""
Session-state initialisation and JSON-based persistence for the Job App.
"""
import json
import os
import streamlit as st
from datetime import datetime

DATA_FILE = os.path.join(os.path.dirname(__file__), "..", "data", "app_data.json")


def _load_disk() -> dict:
    try:
        with open(DATA_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return {}


def _save_disk(data: dict):
    os.makedirs(os.path.dirname(DATA_FILE), exist_ok=True)
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, default=str)


def init_state():
    """Initialise all session-state keys once per session."""
    disk = _load_disk()

    defaults = {
        "candidate_profile": {},
        "job_applications": [],   # list of dicts
        "resume_versions": {},    # keyed by version_id
        "active_job_id": None,
        "active_resume_id": None,
        "settings": {
            "page_size": "A4",
            "font": "Calibri",
            "color_accent": "#3b82d4",
            "default_ats_profile": "General",
        },
    }

    for key, default in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = disk.get(key, default)


def persist():
    """Write mutable session state back to disk."""
    keys = ["candidate_profile", "job_applications", "resume_versions", "settings"]
    _save_disk({k: st.session_state[k] for k in keys})


def new_job_id() -> str:
    return f"job_{datetime.now().strftime('%Y%m%d%H%M%S%f')}"


def new_resume_id() -> str:
    return f"rv_{datetime.now().strftime('%Y%m%d%H%M%S%f')}"


APPLICATION_STATUSES = [
    "Saved",
    "To Review",
    "Resume Ready",
    "Ready to Apply",
    "Applied",
    "Assessment",
    "Interview",
    "Offer",
    "Rejected",
    "Withdrawn",
    "Closed",
]

STATUS_COLORS = {
    "Saved":          "#6b7280",
    "To Review":      "#f59e0b",
    "Resume Ready":   "#3b82f6",
    "Ready to Apply": "#06b6d4",
    "Applied":        "#8b5cf6",
    "Assessment":     "#ec4899",
    "Interview":      "#f97316",
    "Offer":          "#22c55e",
    "Rejected":       "#ef4444",
    "Withdrawn":      "#9ca3af",
    "Closed":         "#374151",
}


def get_job(job_id: str) -> dict | None:
    for j in st.session_state["job_applications"]:
        if j.get("id") == job_id:
            return j
    return None


def upsert_job(job: dict):
    apps = st.session_state["job_applications"]
    for i, j in enumerate(apps):
        if j.get("id") == job["id"]:
            apps[i] = job
            persist()
            return
    apps.append(job)
    persist()


def delete_job(job_id: str):
    st.session_state["job_applications"] = [
        j for j in st.session_state["job_applications"] if j.get("id") != job_id
    ]
    persist()


def get_resume(version_id: str) -> dict | None:
    return st.session_state["resume_versions"].get(version_id)


def upsert_resume(rv: dict):
    st.session_state["resume_versions"][rv["id"]] = rv
    persist()
