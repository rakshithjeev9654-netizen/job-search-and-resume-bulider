"""
Application Tracker Module — full CRUD with follow-ups, all statuses, notes.
Stores data in CSV via pandas for persistence.
"""

import pandas as pd
import os
import datetime

TRACKER_FILE = os.path.join(os.path.dirname(__file__), "..", "data", "applications.csv")

COLUMNS = [
    "ID", "Job Title", "Company", "Location", "Job Platform",
    "Apply Link", "Job Description", "Date Saved", "Date Applied",
    "Deadline", "Status", "Resume Version", "Recruiter Name",
    "Recruiter Email", "Interview Date", "Follow Up Date",
    "Notes", "Next Action", "Salary Range", "Work Arrangement",
    "Job Type",   # "Regular" | "Walk-in Drive"
]

STATUS_OPTIONS = [
    "Interested",
    "Saved",
    "Ready to Apply",
    "Applied",
    "Assessment",
    "Interview Scheduled",
    "Interview Completed",
    "Offer Received",
    "Rejected",
    "Withdrawn",
    "Position Closed",
]

STATUS_COLORS = {
    "Interested":          "#6b7280",
    "Saved":               "#9ca3af",
    "Ready to Apply":      "#3b82f6",
    "Applied":             "#8b5cf6",
    "Assessment":          "#f59e0b",
    "Interview Scheduled": "#06b6d4",
    "Interview Completed": "#f97316",
    "Offer Received":      "#22c55e",
    "Rejected":            "#ef4444",
    "Withdrawn":           "#9ca3af",
    "Position Closed":     "#374151",
}


def _load() -> pd.DataFrame:
    if os.path.exists(TRACKER_FILE):
        try:
            df = pd.read_csv(TRACKER_FILE)
            for col in COLUMNS:
                if col not in df.columns:
                    df[col] = ""
            return df[COLUMNS]
        except Exception:
            pass
    return pd.DataFrame(columns=COLUMNS)


def _save(df: pd.DataFrame):
    os.makedirs(os.path.dirname(TRACKER_FILE), exist_ok=True)
    df.to_csv(TRACKER_FILE, index=False)


def get_all_applications() -> pd.DataFrame:
    return _load()


def add_application(job: dict) -> bool:
    """Add a new job application. Returns True if added, False if duplicate."""
    df = _load()
    if not df.empty:
        dupe = df[
            (df["Job Title"].str.lower() == job.get("title", "").lower()) &
            (df["Company"].str.lower() == job.get("company", "").lower())
        ]
        if not dupe.empty:
            return False
    new_id = int(df["ID"].max()) + 1 if not df.empty and df["ID"].notna().any() else 1
    new_row = {
        "ID":               new_id,
        "Job Title":        job.get("title", ""),
        "Company":          job.get("company", ""),
        "Location":         job.get("location", ""),
        "Job Platform":     job.get("source", ""),
        "Apply Link":       job.get("apply_link", ""),
        "Job Description":  job.get("description", ""),
        "Date Saved":       datetime.date.today().strftime("%d %b %Y"),
        "Date Applied":     "",
        "Deadline":         job.get("deadline", ""),
        "Status":           "Saved",
        "Resume Version":   "",
        "Recruiter Name":   "",
        "Recruiter Email":  "",
        "Interview Date":   "",
        "Follow Up Date":   "",
        "Notes":            job.get("notes", ""),
        "Next Action":      "",
        "Salary Range":     job.get("salary", ""),
        "Work Arrangement": job.get("work_arrangement", ""),
        "Job Type":         job.get("job_type", "Regular"),
    }
    df = pd.concat([df, pd.DataFrame([new_row])], ignore_index=True)
    _save(df)
    return True


def update_application(app_id: int, updates: dict):
    """Update any fields of an application."""
    df = _load()
    mask = df["ID"] == app_id
    if mask.any():
        for col, val in updates.items():
            if col in df.columns:
                df.loc[mask, col] = val
        _save(df)


def update_status(app_id: int, new_status: str, notes: str = ""):
    updates = {"Status": new_status}
    if notes:
        updates["Notes"] = notes
    if new_status == "Applied":
        updates["Date Applied"] = datetime.date.today().strftime("%d %b %Y")
    update_application(app_id, updates)


def delete_application(app_id: int):
    df = _load()
    df = df[df["ID"] != app_id]
    _save(df)


def get_stats() -> dict:
    df = _load()
    if df.empty:
        return {
            "total": 0, "applied": 0, "interviews": 0,
            "offers": 0, "rejected": 0, "assessments": 0,
            "upcoming_interviews": [], "overdue_followups": [],
        }
    today = datetime.date.today()

    def _parse_date(s):
        for fmt in ("%d %b %Y", "%Y-%m-%d", "%d/%m/%Y"):
            try:
                return datetime.datetime.strptime(str(s).strip(), fmt).date()
            except Exception:
                pass
        return None

    upcoming_interviews = []
    overdue_followups   = []

    for _, row in df.iterrows():
        iv_date = _parse_date(row.get("Interview Date", ""))
        fu_date = _parse_date(row.get("Follow Up Date", ""))
        if iv_date and iv_date >= today:
            upcoming_interviews.append({
                "title":   row["Job Title"],
                "company": row["Company"],
                "date":    str(iv_date),
            })
        if fu_date and fu_date < today and row.get("Status") not in ("Rejected", "Withdrawn", "Position Closed", "Offer Received"):
            overdue_followups.append({
                "title":   row["Job Title"],
                "company": row["Company"],
                "date":    str(fu_date),
            })

    return {
        "total":                len(df),
        "applied":              len(df[df["Status"] == "Applied"]),
        "assessments":          len(df[df["Status"] == "Assessment"]),
        "interviews":           len(df[df["Status"].isin(["Interview Scheduled", "Interview Completed"])]),
        "offers":               len(df[df["Status"] == "Offer Received"]),
        "rejected":             len(df[df["Status"] == "Rejected"]),
        "upcoming_interviews":  sorted(upcoming_interviews, key=lambda x: x["date"]),
        "overdue_followups":    sorted(overdue_followups,   key=lambda x: x["date"]),
    }
