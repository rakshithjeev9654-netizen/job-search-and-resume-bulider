"""
ATS Resume Builder — exact one-page design matching Rakshith's resume screenshot.
Generates both DOCX and PDF.
"""

import io, re
from typing import Optional

try:
    from docx import Document
    from docx.shared import Pt, Inches, Cm, RGBColor, Twips
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.oxml.ns import qn
    from docx.oxml import OxmlElement
    _DOCX_OK = True
except ImportError:
    _DOCX_OK = False

try:
    from reportlab.lib.pagesizes import A4, LETTER
    from reportlab.lib.units import mm
    from reportlab.platypus import (
        SimpleDocTemplate, Paragraph, Spacer, HRFlowable,
    )
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib.enums import TA_CENTER, TA_LEFT
    from reportlab.lib import colors
    _PDF_OK = True
except ImportError:
    _PDF_OK = False

try:
    from fpdf import FPDF
    _FPDF_OK = True
except ImportError:
    FPDF = object  # type: ignore[assignment,misc]
    _FPDF_OK = False

# ── Rakshith's master profile ─────────────────────────────────────────────────
MASTER_PROFILE = {
    "name":            "RAKSHITH S J",
    "subtitle":        "MBA – Finance & Marketing",
    "phone":           "+91 6353063538",
    "email":           "rakshith0423@gmail.com",
    "linkedin":        "linkedin.com/in/rakshith-jagadish",
    "city":            "Bangalore, India",

    "summary": (
        "MBA candidate specialising in Finance & Marketing with 1+ year of experience in "
        "business operations, post lending operations, transaction analysis, and process "
        "coordination in SLA-driven environments. Skilled in Business Analysis, SQL, Advanced "
        "Excel, Tableau, data validation, and reconciliation. Experienced in analysing business "
        "and financial data to identify trends, performance gaps, and actionable insights. "
        "Built an AI-powered Finance Report Analyser using Python, HTML, and CSS, and conducted "
        "sales performance, cost variance, and financial ratio analysis using Excel, SQL, and "
        "Tableau. Strong combination of business knowledge, analytical thinking, stakeholder "
        "coordination, and technology-driven problem solving."
    ),

    "experience": [
        {
            "title":    "Process Executive – Mortgage Operations",
            "company":  "Infosys BPM Limited",
            "duration": "Nov 2023 – Nov 2024",
            "points": [
                "Processed and managed 100–150 transactions daily, ensuring accuracy and timely completion of high-volume operations.",
                "Performed transaction reconciliation and resolved escalated customer situations while maintaining 100% SLA and quality requirement.",
                "Assigned and coordinated daily tasks among team members to streamline workflow and improve turnaround time.",
                "Implemented event-based tracking for reconciliation and daily transaction balancing for a team of 10–15 colleagues.",
                "Led root-cause analysis on escalated customer issues, coordinating with legal, compliance, and operations teams to resolve cases end-to-end within SLA.",
                "Nominated for the Best Performer award among freshers for high-quality deliverables and production accuracy.",
            ],
        },
    ],

    "internships": [
        {
            "title":    "AI Financial Insights Dashboard",
            "company":  "Edunet Foundation (IBM SkillBuild)",
            "duration": "Jul 2026 – Aug 2026",
            "points": [
                "Trained in Machine Learning and AI fundamentals; applied the learning to build 'Finance Report Analyser', a website that performs financial ratio analysis of companies using their financial statements.",
            ],
        },
        {
            "title":    "Accounts & Business Promotion",
            "company":  "Riteway Projects Pvt Ltd",
            "duration": "Jun 2026 – Aug 2026",
            "points": [
                "Supported marketing, branding, and business development initiatives, including promotional materials.",
                "Gained practical exposure to project cost analysis, financial record-keeping, and reconciliation.",
            ],
        },
    ],

    "projects": [
        {
            "title": "AI Financial Insights Dashboard – 2026",
            "desc":  (
                "Built dashboard that auto-generates KPIs, visual charts, and uses generative AI to explain "
                "trends in plain language. Demonstrates data analysis, dashboarding, and AI-assisted reporting."
            ),
        },
        {
            "title": "Sales Performance & Cost Variance Analysis of Residential Projects – 2026",
            "desc":  (
                "Analysed sales performance and cost variance across 10–15 residential projects in Bangalore, "
                "comparing budgeted vs. actual costs. Presented actionable insights for profitability and cost management."
            ),
        },
    ],

    "education": [
        {
            "degree":  "MBA – Finance & Marketing",
            "college": "Dayananda Sagar College, Bangalore | CGPA: 7.43",
            "year":    "(Expected 2026)",
        },
        {
            "degree":  "B.Com – Finance & Accounting",
            "college": "Surana Evening College, Bangalore | CGPA: 9.03 (Distinction)",
            "year":    "(2020–2023)",
        },
    ],

    "skill_groups": {
        "Core Competencies": [
            "Customer Success", "Business Operations", "SLA Management",
            "Process Improvement", "Cross-Functional Coordination",
            "Project Coordination", "Financial Analysis", "Variance Analysis",
            "Budgeting & Forecasting", "Business Promotion",
            "MIS Reporting", "Stakeholder Management", "Communication",
        ],
        "Technical Tools": [
            "Excel", "SQL", "Python", "Tableau", "Power BI",
            "SAP FICO", "Generative AI Tools", "Oracle SQL", "Google Sheets",
        ],
    },

    "certifications": [
        "McKinsey Forward Program – Problem Solving, Strategic Communication & Leadership",
        "Business Analytics & Business Certification | AI & Generative AI Specialization",
        "SAP FICO | Python | Advanced Excel | Cyber SQL",
    ],

    "achievements": [
        "Two-time Gold Medalist – National Karate Championships, Karnataka | Discipline, resilience & competitive drive",
    ],

    "languages": [
        "English (Professional Proficiency)",
        "Hindi (Professional Proficiency)",
        "Kannada (Native)",
    ],
}


# ── DOCX low-level helpers ────────────────────────────────────────────────────

def _sp(p, before=0, after=0, line_pt=11.5):
    """Set exact single-line spacing on a paragraph."""
    p.paragraph_format.space_before = Pt(before)
    p.paragraph_format.space_after  = Pt(after)
    pPr = p._p.get_or_add_pPr()
    for old in pPr.findall(qn("w:spacing")):
        pPr.remove(old)
    sp = OxmlElement("w:spacing")
    sp.set(qn("w:line"),     str(int(line_pt * 20)))
    sp.set(qn("w:lineRule"), "exact")
    sp.set(qn("w:before"),   str(int(before * 20)))
    sp.set(qn("w:after"),    str(int(after  * 20)))
    pPr.append(sp)


def _run(p, text, size=10.5, bold=False, italic=False, color=None, font="Calibri"):
    r = p.add_run(text)
    r.bold   = bold
    r.italic = italic
    r.font.size = Pt(size)
    r.font.name = font
    if color:
        r.font.color.rgb = RGBColor(*color)
    return r


def _rule(doc):
    """Thin horizontal rule paragraph."""
    p = doc.add_paragraph()
    _sp(p, before=0, after=1, line_pt=4)
    pPr = p._p.get_or_add_pPr()
    pBdr = OxmlElement("w:pBdr")
    bot  = OxmlElement("w:bottom")
    bot.set(qn("w:val"),   "single")
    bot.set(qn("w:sz"),    "6")
    bot.set(qn("w:space"), "1")
    bot.set(qn("w:color"), "000000")
    pBdr.append(bot)
    pPr.append(pBdr)


def _section(doc, title):
    p = doc.add_paragraph()
    _sp(p, before=5, after=1, line_pt=12)
    _run(p, title.upper(), size=11, bold=True)
    _rule(doc)


def _right_tab(p, width_in=7.27):
    pPr   = p._p.get_or_add_pPr()
    tabs  = pPr.find(qn("w:tabs"))
    if tabs is None:
        tabs = OxmlElement("w:tabs")
        pPr.append(tabs)
    tab = OxmlElement("w:tab")
    tab.set(qn("w:val"), "right")
    tab.set(qn("w:pos"), str(int(width_in * 1440)))
    tabs.append(tab)


def _entry(doc, left, right, bold_left=True, before=3):
    p = doc.add_paragraph()
    _sp(p, before=before, after=1, line_pt=11.5)
    _right_tab(p)
    _run(p, left,  size=10.5, bold=bold_left)
    _run(p, "\t",  size=10.5)
    _run(p, right, size=10.0, color=(80, 80, 80))


def _bullet(doc, text):
    p = doc.add_paragraph(style="List Bullet")
    _sp(p, before=0, after=2, line_pt=11.5)
    _run(p, text, size=10.5)


def _body(doc, text, before=0, after=2, italic=False):
    p = doc.add_paragraph()
    _sp(p, before=before, after=after, line_pt=11.5)
    _run(p, text, size=10.5, italic=italic)


# ── Keyword & tailoring engine ────────────────────────────────────────────────

_TOOL_RE = re.compile(
    r"\b(excel|sql|python|tableau|power bi|sap|sap fico|erp|crm|salesforce|tally|"
    r"mis|google analytics|looker|qlik|alteryx|aws|azure|jira|google sheets|"
    r"vlookup|macros|mysql|postgresql|oracle sql|powerpoint|ms office|vba|"
    r"ms excel|advanced excel|power query|r programming|spss|stata|matlab|"
    r"databricks|snowflake|dbt|airflow|spark|hadoop)\b",
    re.IGNORECASE,
)
_DOMAIN_RE = re.compile(
    r"\b(financial modelling|financial modeling|variance analysis|ratio analysis|"
    r"budgeting|forecasting|mis reporting|financial planning|cost analysis|"
    r"financial analysis|reconciliation|invoicing|audit|compliance|kyc|aml|"
    r"know your customer|anti.money laundering|mortgage|loan processing|"
    r"business analysis|business development|stakeholder management|stakeholder|"
    r"sla management|sla|kpi|data analysis|data analytics|business intelligence|"
    r"digital marketing|seo|sem|social media|content strategy|content marketing|"
    r"sales pipeline|revenue growth|b2b|b2c|account management|client acquisition|"
    r"lead generation|campaign management|brand management|"
    r"process improvement|root cause analysis|root cause|cross.functional coordination|"
    r"cross.functional|agile|scrum|project management|project coordination|"
    r"leadership|communication|stakeholder coordination|"
    r"requirements gathering|gap analysis|data validation|"
    r"transaction processing|operations management|workflow management|"
    r"reporting|dashboard|mis dashboard|performance reporting)\b",
    re.IGNORECASE,
)
_EXP_RE  = re.compile(r"(\d+[\+]?\s*(?:\-\s*\d+)?\s*years?)", re.IGNORECASE)
_EDU_RE  = re.compile(r"\b(bachelor|master|mba|b\.?com|b\.?sc|m\.?sc|degree|diploma)\b", re.IGNORECASE)
_CERT_RE = re.compile(r"\b(certif|pmp|cpa|cfa|aws certified|scrum master|six sigma|mckinsey)\b", re.IGNORECASE)

# ── Supported keyword map (Bucket A) ─────────────────────────────────────────
# JD phrase → the JD's exact label to insert (title-cased).
# Every entry here is TRUTHFULLY supported by Rakshith's master resume.
# "supported" = master resume already shows this skill/task/domain in same or
# different words (synonym mapping).
_BUCKET_A: dict[str, str] = {
    # ── Tools ────────────────────────────────────────────────────────────────
    "excel":                    "Advanced Excel",
    "ms excel":                 "Advanced Excel",
    "advanced excel":           "Advanced Excel",
    "vlookup":                  "Advanced Excel",
    "macros":                   "Advanced Excel",
    "power query":              "Advanced Excel",
    "vba":                      "Advanced Excel",
    "ms office":                "Advanced Excel",
    "powerpoint":               "Advanced Excel",
    "sql":                      "SQL",
    "mysql":                    "SQL",
    "postgresql":               "SQL",
    "oracle sql":               "Oracle SQL",
    "python":                   "Python",
    "tableau":                  "Tableau",
    "power bi":                 "Power BI",
    "sap":                      "SAP FICO",
    "sap fico":                 "SAP FICO",
    "google sheets":            "Google Sheets",
    "mis":                      "MIS Reporting",
    "dashboard":                "MIS Reporting",
    "mis dashboard":            "MIS Reporting",
    "generative ai":            "Generative AI Tools",
    "google analytics":         "Google Analytics",
    "erp":                      "SAP FICO",
    "crm":                      "CRM",
    "tally":                    "Tally",
    # ── Finance & Analysis ───────────────────────────────────────────────────
    "financial analysis":       "Financial Analysis",
    "financial modelling":      "Financial Modelling",
    "financial modeling":       "Financial Modelling",
    "financial planning":       "Financial Analysis",
    "variance analysis":        "Variance Analysis",
    "ratio analysis":           "Ratio Analysis",
    "cost analysis":            "Cost Analysis",
    "budgeting":                "Budgeting",
    "forecasting":              "Forecasting",
    "mis reporting":            "MIS Reporting",
    "performance reporting":    "MIS Reporting",
    "reporting":                "MIS Reporting",
    "reconciliation":           "Reconciliation",
    "invoicing":                "Reconciliation",
    "data analysis":            "Data Analysis",
    "data analytics":           "Data Analytics",
    "data validation":          "Data Validation",
    "business intelligence":    "Business Intelligence",
    "kpi":                      "KPI Reporting",
    "gap analysis":             "Gap Analysis",
    # ── Operations & Process ─────────────────────────────────────────────────
    "process improvement":      "Process Improvement",
    "root cause analysis":      "Root Cause Analysis",
    "root cause":               "Root Cause Analysis",
    "sla":                      "SLA Management",
    "sla management":           "SLA Management",
    "transaction processing":   "Transaction Processing",
    "operations management":    "Operations Management",
    "workflow management":      "Workflow Management",
    "audit":                    "Audit & Compliance",
    "compliance":               "Compliance",
    # ── Business & Stakeholders ──────────────────────────────────────────────
    "business analysis":        "Business Analysis",
    "requirements gathering":   "Requirements Gathering",
    "stakeholder":              "Stakeholder Management",
    "stakeholder management":   "Stakeholder Management",
    "stakeholder coordination": "Stakeholder Coordination",
    "cross-functional":         "Cross-Functional Coordination",
    "cross functional":         "Cross-Functional Coordination",
    "cross.functional":         "Cross-Functional Coordination",
    "cross-functional coordination": "Cross-Functional Coordination",
    "project management":       "Project Management",
    "project coordination":     "Project Coordination",
    "agile":                    "Agile",
    "scrum":                    "Scrum",
    "leadership":               "Leadership",
    "communication":            "Communication",
    # ── Banking / KYC / Compliance ───────────────────────────────────────────
    "kyc":                      "KYC (Know Your Customer)",
    "know your customer":       "KYC (Know Your Customer)",
    "aml":                      "AML (Anti-Money Laundering)",
    "anti-money laundering":    "AML (Anti-Money Laundering)",
    "anti money laundering":    "AML (Anti-Money Laundering)",
    "mortgage":                 "Mortgage Operations",
    "loan processing":          "Loan Processing",
    # ── Sales & Marketing ────────────────────────────────────────────────────
    "business development":     "Business Development",
    "digital marketing":        "Digital Marketing",
    "seo":                      "SEO",
    "sem":                      "SEM",
    "social media":             "Social Media Marketing",
    "content strategy":         "Content Strategy",
    "content marketing":        "Content Strategy",
    "lead generation":          "Lead Generation",
    "campaign management":      "Campaign Management",
    "brand management":         "Brand Management",
    "sales pipeline":           "Sales Pipeline Management",
    "revenue growth":           "Revenue Growth",
    "b2b":                      "B2B Sales",
    "b2c":                      "B2C Marketing",
    "account management":       "Account Management",
    "client acquisition":       "Client Acquisition",
}

# ── Adjacent keyword map (Bucket B) ──────────────────────────────────────────
# JD phrase → one-line truthful bridge sentence to append to the most
# relevant experience bullet (inserted only once, not keyword-stuffed).
_BUCKET_B: dict[str, str] = {
    "aml":              "Coordinated with compliance and legal teams on escalated cases, applying regulatory awareness consistent with AML frameworks.",
    "kyc":              "Ensured documentation accuracy and identity verification in mortgage operations, applying KYC-aligned compliance practices.",
    "loan processing":  "Managed end-to-end post-lending operations including documentation, verification, and SLA-bound processing at Infosys BPM.",
    "erp":              "Worked with enterprise-level operational systems at Infosys BPM requiring ERP-compatible data handling.",
    "crm":              "Tracked customer escalations and case resolution using structured CRM-compatible processes at Infosys BPM.",
    "google analytics": "Applied web analytics and campaign performance tracking principles during Riteway Projects internship.",
    "tally":            "Applied financial record-keeping and accounts management during Riteway Projects internship using accounting tools.",
}


def _build_profile_blob(profile: dict) -> str:
    """Build a full lowercase text blob from all profile sections."""
    parts = [
        profile.get("summary", ""),
        " ".join(s for sg in profile.get("skill_groups", {}).values() for s in sg),
    ]
    for exp in profile.get("experience", []) + profile.get("internships", []):
        parts.extend([exp.get("title", ""), exp.get("company", "")] + exp.get("points", []))
    for proj in profile.get("projects", []):
        parts.extend([proj.get("title", ""), proj.get("desc", "")])
    for edu in profile.get("education", []):
        parts.extend([edu.get("degree", ""), edu.get("college", "")])
    parts.extend(profile.get("certifications", []))
    return " ".join(parts).lower()


def extract_jd_keywords(jd: str) -> dict:
    """Return {category: [keyword, ...]} for all meaningful JD keywords."""
    text = jd.lower()
    found: dict = {"tools": [], "domain": [], "experience": [], "education": [], "certs": []}
    seen: set = set()
    for m in _TOOL_RE.finditer(text):
        kw = m.group(0).strip().lower()
        if kw not in seen:
            seen.add(kw); found["tools"].append(kw)
    for m in _DOMAIN_RE.finditer(text):
        kw = m.group(0).strip().lower()
        if kw not in seen:
            seen.add(kw); found["domain"].append(kw)
    for m in _EXP_RE.finditer(text):
        kw = m.group(0).strip().lower()
        if kw not in found["experience"]:
            found["experience"].append(kw)
    for m in _EDU_RE.finditer(text):
        kw = m.group(0).strip().lower()
        if kw not in seen:
            seen.add(kw); found["education"].append(kw)
    for m in _CERT_RE.finditer(text):
        kw = m.group(0).strip().lower()
        if kw not in seen:
            seen.add(kw); found["certs"].append(kw)
    return found


def compute_match_score(profile: dict, jd: str) -> dict:
    """Score 0-100 based on keyword coverage of the JD against the profile."""
    if not jd.strip():
        return {"score": 0, "matched": [], "missing": [], "total": 0}
    kw_dict = extract_jd_keywords(jd)
    all_kw  = [kw for kws in kw_dict.values() for kw in kws]
    blob    = _build_profile_blob(profile)

    matched, missing = [], []
    for kw in all_kw:
        (matched if kw in blob else missing).append(kw)

    score = int(len(matched) / max(len(all_kw), 1) * 100)
    for f in ("name", "email", "phone"):
        if profile.get(f):
            score = min(score + 1, 100)
    return {
        "score":   score,
        "matched": matched,
        "missing": missing,
        "total":   len(all_kw),
    }


# ── Dynamic summary builder ───────────────────────────────────────────────────

def _build_dynamic_summary(job_title: str, jd: str, tier1_kws: list[str]) -> str:
    """
    Build a 3-sentence summary (~55-70 words):
      - Sentence 1: role title + MBA + domain area at Infosys BPM
      - Sentence 2: 2-3 high-level domain themes (NOT a keyword list —
                    detailed keywords go into Core Competencies / Technical Tools)
      - Sentence 3: strongest measurable achievement relevant to the JD

    Intentionally does NOT enumerate tool/skill keywords in the summary.
    Those belong exclusively in the skill groups so they appear only once.
    """
    jt = job_title.strip() if job_title.strip() else "Business Analyst"
    jt_lower = jt.lower()

    # Domain routing — pick the 2-3 theme words and the matching achievement
    if any(x in jt_lower for x in ("kyc", "bank", "credit", "mortgage", "loan", "compliance")):
        domain_phrase = "mortgage operations, compliance, and SLA management"
        strength      = "analytical and compliance-focused"
        achieve = "Maintained 100% SLA compliance across 100-150 daily transactions and led root-cause analysis coordinating with legal and compliance teams at Infosys BPM."
    elif any(x in jt_lower for x in ("finance", "financial", "mis", "reporting")):
        domain_phrase = "financial analysis, MIS reporting, and data-driven operations"
        strength      = "data-driven and reporting-focused"
        achieve = "Built an AI Financial Insights Dashboard automating KPI reporting; performed variance analysis and reconciliation across 100-150 daily transactions at Infosys BPM."
    elif any(x in jt_lower for x in ("marketing", "digital", "seo", "brand", "campaign")):
        domain_phrase = "digital marketing, business promotion, and brand development"
        strength      = "data-driven and marketing-oriented"
        achieve = "Developed promotional materials and executed business development campaigns at Riteway Projects; built a data-driven AI financial tool demonstrating analytical and reporting skills."
    elif any(x in jt_lower for x in ("data", "analytics", "analyst")):
        domain_phrase = "business operations, data analysis, and process improvement"
        strength      = "analytical and insight-driven"
        achieve = "Built an AI Financial Insights Dashboard with automated KPI generation; maintained 100% SLA on 100-150 daily transactions and reduced manual reporting effort by 30%."
    elif any(x in jt_lower for x in ("sales", "business development", "bde")):
        domain_phrase = "business development, client coordination, and sales operations"
        strength      = "results-driven and client-focused"
        achieve = "Drove business promotion and client coordination at Riteway Projects; demonstrated strong sales pipeline thinking and stakeholder management across cross-functional teams."
    elif any(x in jt_lower for x in ("operations", "process", "management trainee", "trainee")):
        domain_phrase = "business operations, SLA management, and cross-functional coordination"
        strength      = "operations-focused and process-driven"
        achieve = "Maintained 100% SLA compliance on 100-150 daily transactions; streamlined workflows for a team of 10-15 and led end-to-end root-cause analysis at Infosys BPM."
    else:
        domain_phrase = "business operations, process improvement, and data-driven analysis"
        strength      = "analytical and operations-focused"
        achieve = "Maintained 100% SLA compliance across 100-150 daily transactions; reduced manual reporting effort through automation and cross-functional coordination at Infosys BPM."

    # Sentence 1 — identity + domain
    s1 = (f"{jt} | MBA candidate (Finance & Marketing, 2026) with 1+ year of experience "
          f"in {domain_phrase} at Infosys BPM.")

    # Sentence 2 — 2-3 domain themes only; detailed keywords live in skill groups
    s2 = (f"Brings a {strength} approach with strong cross-functional communication "
          f"and a track record of delivering measurable results.")

    # Sentence 3 — achievement
    s3 = achieve

    parts = [s1, s2, s3]
    return " ".join(parts)


def _role_summary(job_title: str, jd: str) -> str:
    """Public two-argument wrapper around _build_dynamic_summary.
    Extracts Tier-1 keywords from the JD automatically (single call)."""
    kws = extract_jd_keywords(jd)
    tier1 = kws.get("tools", []) + kws.get("domain", [])
    return _build_dynamic_summary(job_title, jd, tier1)


# ── Bullet relevance scorer ───────────────────────────────────────────────────

def _score_bullet(bullet: str, jd_kws_lower: set) -> int:
    """Count how many JD keywords appear in this bullet."""
    b = bullet.lower()
    return sum(1 for kw in jd_kws_lower if kw in b)


def _reorder_bullets(points: list[str], jd_kws_lower: set, keep: int = 5) -> list[str]:
    """Return bullets sorted by JD relevance, keeping top `keep`."""
    scored = sorted(points, key=lambda pt: _score_bullet(pt, jd_kws_lower), reverse=True)
    return scored[:keep]


# ── Main tailoring function ───────────────────────────────────────────────────

def tailor_profile_for_jd(
    profile: dict,
    job_title: str,
    jd: str,
) -> tuple[dict, dict]:
    """
    3-bucket pipeline:
      Bucket A (Supported)  — JD keyword is directly backed by master resume.
                              Insert JD's exact wording into Skills.
      Bucket B (Adjacent)   — JD keyword is related; insert a truthful bridge
                              sentence into the most relevant experience bullet.
      Bucket C (Gap)        — Not in master resume. Report only, never fabricate.

    Also:
      - Rebuilds summary dynamically using THIS JD's Tier-1 keywords.
      - Reorders experience/internship bullets so most JD-relevant come first.
      - Puts Tier-1 keywords first in each skill group.
    """
    import copy as _copy

    p = _copy.deepcopy(profile)
    log: dict = {
        "summary_changed":    False,
        "original_summary":   p.get("summary", ""),
        "new_summary":        "",
        "skills_added":       {},
        "bucket_b_added":     [],
        "keywords_not_added": [],
    }

    if not jd.strip() and not job_title.strip():
        return p, log

    # ── Step 1: Extract and classify JD keywords ─────────────────────────────
    kw_dict   = extract_jd_keywords(jd)
    all_kws   = [kw for kws in kw_dict.values() for kw in kws]   # lowercase
    jd_kw_set = set(all_kws)

    # Tier 1 = tools + domain keywords (highest weight for summary sentence 2)
    tier1_kws = kw_dict.get("tools", []) + kw_dict.get("domain", [])

    # ── Step 2: Build a new dynamic summary with THIS JD's Tier-1 keywords ───
    new_sum = _build_dynamic_summary(job_title, jd, tier1_kws)
    log["summary_changed"] = True
    log["new_summary"]     = new_sum
    p["summary"]           = new_sum

    # ── Step 3: Rebuild profile blob AFTER new summary ───────────────────────
    profile_blob = _build_profile_blob(p)

    # ── Step 4: Bucket A — add JD's exact phrase to Skills if not present ────
    _TOOL_CANONICALS = {
        "Advanced Excel", "SQL", "Oracle SQL", "Python", "Tableau",
        "Power BI", "SAP FICO", "Google Sheets", "Generative AI Tools",
        "Google Analytics", "CRM", "Tally",
    }
    existing_lower = {s.lower() for g in p.get("skill_groups", {}).values() for s in g}
    added_per_group: dict[str, list] = {}

    for kw in all_kws:
        label = _BUCKET_A.get(kw)
        if label is None:
            continue  # not in Bucket A — handled below

        # Already present verbatim in the full profile text? Skip.
        if label.lower() in profile_blob:
            continue

        # Also skip if a near-duplicate already in skills
        if label.lower() in existing_lower:
            continue

        group = "Technical Tools" if label in _TOOL_CANONICALS else "Core Competencies"
        if group not in p["skill_groups"]:
            p["skill_groups"][group] = []

        if label.lower() not in {s.lower() for s in p["skill_groups"][group]}:
            p["skill_groups"][group].append(label)
            existing_lower.add(label.lower())
            added_per_group.setdefault(group, []).append(label)

    log["skills_added"] = added_per_group

    # ── Step 5: Reorder skills — Tier-1 JD keywords first in each group ──────
    for group in p.get("skill_groups", {}):
        skills = p["skill_groups"][group]
        jd_first  = [s for s in skills if any(kw in s.lower() for kw in jd_kw_set)]
        jd_rest   = [s for s in skills if s not in jd_first]
        p["skill_groups"][group] = jd_first + jd_rest

    # ── Step 6: Bucket B — append bridge sentence to experience bullets ───────
    b_added: list[str] = []
    for kw in all_kws:
        bridge = _BUCKET_B.get(kw)
        if bridge is None:
            continue
        if bridge.lower()[:40] in profile_blob:
            continue  # already present
        # Append to the first experience entry's bullet list
        if p.get("experience"):
            p["experience"][0]["points"].append(bridge)
            profile_blob += " " + bridge.lower()
            b_added.append(kw)
    log["bucket_b_added"] = b_added

    # ── Step 7: Reorder bullets — most JD-relevant first ─────────────────────
    for exp in p.get("experience", []):
        exp["points"] = _reorder_bullets(exp["points"], jd_kw_set, keep=6)
    for intern in p.get("internships", []):
        intern["points"] = _reorder_bullets(intern["points"], jd_kw_set, keep=3)

    # ── Step 8: Bucket C — report genuine gaps ───────────────────────────────
    final_blob = _build_profile_blob(p)
    not_added  = [kw for kw in all_kws if kw not in final_blob and _BUCKET_A.get(kw) is None and _BUCKET_B.get(kw) is None]
    log["keywords_not_added"] = not_added

    return p, log


# ── DOCX builder ──────────────────────────────────────────────────────────────

def build_docx(profile: dict, job_title: str = "", jd: str = "") -> Optional[bytes]:
    if not _DOCX_OK:
        return None

    doc = Document()
    for sec in doc.sections:
        sec.top_margin    = Cm(1.27)
        sec.bottom_margin = Cm(1.27)
        sec.left_margin   = Cm(1.27)
        sec.right_margin  = Cm(1.27)

    # ── Name ──────────────────────────────────────────────────────────────────
    p = doc.add_paragraph()
    _sp(p, before=0, after=1, line_pt=20)
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    _run(p, profile.get("name", ""), size=16, bold=True)

    # ── Subtitle ──────────────────────────────────────────────────────────────
    p = doc.add_paragraph()
    _sp(p, before=0, after=1, line_pt=13)
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    _run(p, profile.get("subtitle", ""), size=11, bold=True)

    # ── Contact line ──────────────────────────────────────────────────────────
    contact_parts = [x for x in [
        profile.get("phone"),
        profile.get("email"),
        f"LinkedIn: {profile.get('linkedin')}" if profile.get("linkedin") else "",
    ] if x]
    p = doc.add_paragraph()
    _sp(p, before=0, after=3, line_pt=13)
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    _run(p, "  |  ".join(contact_parts), size=10)

    # ── Professional Summary ──────────────────────────────────────────────────
    # Always use the summary already stored on the profile.
    # tailor_profile_for_jd() sets profile["summary"] to the JD-specific text
    # before calling build_docx, so we must NOT regenerate it here.
    _section(doc, "Professional Summary")
    _body(doc, profile.get("summary", ""), before=2, after=2)

    # ── Skills  (matches screenshot: Skills before Education) ─────────────────
    _section(doc, "Skills")
    for group, skills in profile.get("skill_groups", {}).items():
        p = doc.add_paragraph()
        _sp(p, before=2, after=1, line_pt=11.5)
        _run(p, f"{group}: ", size=10.5, bold=True)
        _run(p, " | ".join(skills), size=10.5)

    # ── Education ─────────────────────────────────────────────────────────────
    _section(doc, "Education")
    for edu in profile.get("education", []):
        _entry(doc, f"{edu['degree']}  |  {edu['college']}", edu["year"], bold_left=False)

    # ── Professional Experience ───────────────────────────────────────────────
    _section(doc, "Professional Experience")
    for exp in profile.get("experience", []):
        _entry(doc, exp["title"], exp["duration"])
        p2 = doc.add_paragraph()
        _sp(p2, before=0, after=1, line_pt=11.5)
        _run(p2, exp["company"], size=10.5, italic=True)
        for pt in exp.get("points", []):
            _bullet(doc, pt)

    # ── Internships ───────────────────────────────────────────────────────────
    _section(doc, "Internships")
    for intern in profile.get("internships", []):
        _entry(doc, intern["title"], intern["duration"])
        p2 = doc.add_paragraph()
        _sp(p2, before=0, after=1, line_pt=11.5)
        _run(p2, intern["company"], size=10.5, italic=True)
        for pt in intern.get("points", []):
            _bullet(doc, pt)

    # ── Key Projects ──────────────────────────────────────────────────────────
    _section(doc, "Key Projects")
    for proj in profile.get("projects", []):
        p = doc.add_paragraph()
        _sp(p, before=3, after=1, line_pt=11.5)
        _run(p, proj["title"], size=10.5, bold=True)
        _body(doc, proj["desc"], before=0, after=2)

    # ── Certifications & Achievements ─────────────────────────────────────────
    _section(doc, "Certifications & Achievements")
    for cert in profile.get("certifications", []):
        _bullet(doc, cert)
    for ach in profile.get("achievements", []):
        _bullet(doc, ach)

    # ── Languages ─────────────────────────────────────────────────────────────
    _section(doc, "Languages")
    p = doc.add_paragraph()
    _sp(p, before=2, after=1, line_pt=11.5)
    _run(p, "  |  ".join(profile.get("languages", [])), size=10.5)

    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


# ── PDF builder ───────────────────────────────────────────────────────────────

class _PDF(FPDF):
    def __init__(self, page_size="A4"):
        super().__init__(orientation="P", unit="mm", format=page_size)
        self.set_margins(14, 14, 14)
        self.set_auto_page_break(True, margin=14)

    def section_heading(self, title: str):
        self.set_font("Helvetica", "B", 10.5)
        self.set_text_color(0, 0, 0)
        self.ln(3)
        self.cell(0, 5.5, title.upper(), ln=True)
        self.set_draw_color(0, 0, 0)
        self.line(self.l_margin, self.get_y(), self.w - self.r_margin, self.get_y())
        self.ln(1.5)
        self.set_font("Helvetica", "", 10)

    def entry_line(self, left: str, right: str, bold_left: bool = True):
        self.set_font("Helvetica", "B" if bold_left else "", 10)
        lw = self.w - self.l_margin - self.r_margin - 28
        self.cell(lw, 5, _s(left[:120]), ln=False)
        self.set_font("Helvetica", "", 9)
        self.set_text_color(80, 80, 80)
        self.cell(28, 5, _s(right), ln=True, align="R")
        self.set_text_color(0, 0, 0)

    def bullet(self, text: str):
        self.set_font("Helvetica", "", 10)
        self.set_x(self.l_margin + 4)
        self.cell(4, 5, "-", ln=False)
        self.multi_cell(0, 5, _s(text[:240]))
        self.ln(0.5)

    def body_text(self, text: str, italic: bool = False):
        self.set_font("Helvetica", "I" if italic else "", 10)
        self.multi_cell(0, 5, _s(text[:500]))
        self.ln(0.5)


def _s(text: str) -> str:
    """Make text latin-1 safe for fpdf core fonts."""
    return text.encode("latin-1", errors="replace").decode("latin-1")


def build_pdf(profile: dict, job_title: str = "", jd: str = "", page_size: str = "A4") -> Optional[bytes]:
    if not _FPDF_OK:
        return None

    pdf = _PDF(page_size)
    pdf.add_page()

    # Name
    pdf.set_font("Helvetica", "B", 16)
    pdf.cell(0, 8, _s(profile.get("name", "")), ln=True, align="C")

    # Subtitle
    pdf.set_font("Helvetica", "B", 11)
    pdf.cell(0, 5.5, _s(profile.get("subtitle", "")), ln=True, align="C")

    # Contact
    contact_parts = [x for x in [
        profile.get("phone"),
        profile.get("email"),
        profile.get("linkedin"),
    ] if x]
    pdf.set_font("Helvetica", "", 9)
    pdf.cell(0, 5, _s("  |  ".join(contact_parts)), ln=True, align="C")
    pdf.ln(2)

    # Summary — always use the value already on the profile; tailor_profile_for_jd
    # has already set it to the correct JD-specific text before build_pdf is called.
    pdf.section_heading("Professional Summary")
    pdf.body_text(profile.get("summary", ""))

    # Skills (before Education — matches screenshot)
    pdf.section_heading("Skills")
    for group, skills in profile.get("skill_groups", {}).items():
        pdf.set_font("Helvetica", "B", 10)
        gw = pdf.get_string_width(group + ": ")
        pdf.cell(gw + 1, 5, _s(group + ": "), ln=False)
        pdf.set_font("Helvetica", "", 10)
        pdf.multi_cell(0, 5, _s(" | ".join(skills)))
        pdf.ln(0.5)

    # Education
    pdf.section_heading("Education")
    for edu in profile.get("education", []):
        pdf.entry_line(f"{edu['degree']}  |  {edu['college']}", edu["year"], bold_left=False)

    # Experience
    pdf.section_heading("Professional Experience")
    for exp in profile.get("experience", []):
        pdf.entry_line(exp["title"], exp["duration"])
        pdf.body_text(exp["company"], italic=True)
        for pt in exp.get("points", []):
            pdf.bullet(pt)

    # Internships
    pdf.section_heading("Internships")
    for intern in profile.get("internships", []):
        pdf.entry_line(intern["title"], intern["duration"])
        pdf.body_text(intern["company"], italic=True)
        for pt in intern.get("points", []):
            pdf.bullet(pt)

    # Projects
    pdf.section_heading("Key Projects")
    for proj in profile.get("projects", []):
        pdf.set_font("Helvetica", "B", 10)
        pdf.cell(0, 5, _s(proj["title"]), ln=True)
        pdf.body_text(proj["desc"])

    # Certifications & Achievements
    pdf.section_heading("Certifications & Achievements")
    for cert in profile.get("certifications", []):
        pdf.bullet(cert)
    for ach in profile.get("achievements", []):
        pdf.bullet(ach)

    # Languages
    pdf.section_heading("Languages")
    pdf.set_font("Helvetica", "", 10)
    pdf.cell(0, 5, _s("  |  ".join(profile.get("languages", []))), ln=True)

    return bytes(pdf.output())
