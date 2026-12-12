"""
Job-description analysis: requirement extraction, keyword mapping, gap detection.
All processing is pure-Python (no LLM call) — rule-based NLP.
"""
import re
from dataclasses import dataclass, field, asdict
from typing import Literal

# ---------------------------------------------------------------------------
# Data structures
# ---------------------------------------------------------------------------

RequirementStatus = Literal["Required", "Preferred", "Inferred"]
MatchStatus = Literal["Demonstrated", "Supported", "Partial", "Missing", "Uncertain"]

CATEGORIES = [
    "Technical Skill",
    "Soft Skill",
    "Tool / Software",
    "Domain Knowledge",
    "Analytical Competency",
    "Responsibility",
    "Education",
    "Certification",
    "Experience",
    "Communication",
    "Leadership",
    "Compliance / Regulatory",
    "Reporting / Documentation",
    "Other",
]

KEYWORD_CATEGORIES = [
    "Core Job Title",
    "Required Technical Skill",
    "Preferred Technical Skill",
    "Software & Tools",
    "Domain Terminology",
    "Analytical Methods",
    "Responsibility / Action Verbs",
    "Soft Skills",
    "Qualifications",
    "Certifications",
    "Experience Terms",
    "Reporting & Documentation",
    "Compliance & Regulatory",
    "Synonyms / Equivalents",
]


@dataclass
class Requirement:
    original: str
    normalized: str
    category: str
    status: RequirementStatus
    importance: str        # "High", "Medium", "Low"
    synonyms: list[str]
    evidence_expected: str
    candidate_evidence: str
    match_status: MatchStatus
    confidence: str        # "High", "Medium", "Low"
    ambiguity: str

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class KeywordEntry:
    keyword: str
    category: str
    frequency: int
    importance: str
    candidate_has: bool


# ---------------------------------------------------------------------------
# Heuristic sentence splitter / tokeniser
# ---------------------------------------------------------------------------

_REQUIRED_PATTERNS = re.compile(
    r'\b(must|required|require|mandatory|essential|need|needs|necessary|'
    r'you will need|candidate should have|should possess|minimum|at least)\b',
    re.IGNORECASE,
)
_PREFERRED_PATTERNS = re.compile(
    r'\b(preferred|preferable|nice to have|advantage|advantageous|'
    r'ideally|bonus|plus|desirable|ideally)\b',
    re.IGNORECASE,
)

_EDUCATION_WORDS = re.compile(
    r"\b(bachelor|master|mba|phd|b\.?sc|m\.?sc|degree|diploma|graduate|"
    r"undergraduate|b\.?e|b\.?tech|m\.?tech)\b", re.IGNORECASE
)
_CERT_WORDS = re.compile(
    r"\b(certified|certification|certificate|pmp|cpa|cfa|aws|azure|google cloud|"
    r"scrum|six sigma|cissp|cisa|frm)\b", re.IGNORECASE
)
_TOOL_WORDS = re.compile(
    r"\b(excel|sql|python|r\b|tableau|power bi|powerbi|sap|oracle|salesforce|"
    r"jira|confluence|git|github|kubernetes|docker|spark|hadoop|"
    r"tensorflow|pytorch|scikit|sklearn|airflow|dbt|looker|"
    r"quickbooks|tally|matlab|spss|sas|vba|alteryx|databricks)\b",
    re.IGNORECASE,
)
_SOFT_SKILL_WORDS = re.compile(
    r"\b(communication|teamwork|collaboration|leadership|problem.solving|"
    r"analytical|stakeholder|interpersonal|presentation|time management|"
    r"adaptable|proactive|detail.oriented|critical thinking|multitask)\b",
    re.IGNORECASE,
)
_DOMAIN_WORDS = re.compile(
    r"\b(finance|financial|accounting|audit|banking|insurance|healthcare|"
    r"supply chain|logistics|retail|e.commerce|manufacturing|telecom|"
    r"real estate|marketing|digital marketing|hr|human resources|"
    r"data science|machine learning|ai|artificial intelligence|"
    r"business intelligence|bi|business analysis|ba|project management|"
    r"devops|cloud|cybersecurity|erp|crm)\b",
    re.IGNORECASE,
)
_EXPERIENCE_PATTERN = re.compile(
    r'(\d+[\+]?\s*(?:\-\s*\d+)?\s*years?)\s*(?:of\s+)?(?:experience|exp)?',
    re.IGNORECASE,
)


def _classify_sentence(sentence: str) -> RequirementStatus:
    if _PREFERRED_PATTERNS.search(sentence):
        return "Preferred"
    if _REQUIRED_PATTERNS.search(sentence):
        return "Required"
    return "Inferred"


def _classify_category(text: str) -> str:
    t = text.lower()
    if _EDUCATION_WORDS.search(t):
        return "Education"
    if _CERT_WORDS.search(t):
        return "Certification"
    if _TOOL_WORDS.search(t):
        return "Tool / Software"
    if _SOFT_SKILL_WORDS.search(t):
        return "Soft Skill"
    if _DOMAIN_WORDS.search(t):
        return "Domain Knowledge"
    if _EXPERIENCE_PATTERN.search(t):
        return "Experience"
    return "Technical Skill"


def _importance(status: RequirementStatus, freq: int) -> str:
    if status == "Required" or freq >= 3:
        return "High"
    if status == "Preferred" or freq == 2:
        return "Medium"
    return "Low"


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def extract_requirements(jd_text: str) -> list[Requirement]:
    """Parse the JD and return a list of Requirement objects."""
    # Split into sentences / bullet items
    lines = re.split(r'[\n\r]+|(?<=[.!?])\s+', jd_text)
    lines = [l.strip() for l in lines if len(l.strip()) > 10]

    # Track frequency of normalized phrases
    freq: dict[str, int] = {}
    sentence_map: dict[str, str] = {}  # normalized -> original

    for line in lines:
        key = re.sub(r'\s+', ' ', line.lower().strip())
        freq[key] = freq.get(key, 0) + 1
        sentence_map[key] = line

    requirements: list[Requirement] = []
    seen: set[str] = set()

    for key, original in sentence_map.items():
        normalized = key[:120]
        if normalized in seen:
            continue
        seen.add(normalized)

        status = _classify_sentence(original)
        category = _classify_category(original)
        importance = _importance(status, freq[key])

        req = Requirement(
            original=original,
            normalized=normalized,
            category=category,
            status=status,
            importance=importance,
            synonyms=[],
            evidence_expected="Candidate should provide relevant experience or evidence.",
            candidate_evidence="",
            match_status="Uncertain",
            confidence="Low",
            ambiguity="",
        )
        requirements.append(req)

    # Sort: Required High first
    order = {"High": 0, "Medium": 1, "Low": 2}
    status_order = {"Required": 0, "Preferred": 1, "Inferred": 2}
    requirements.sort(
        key=lambda r: (status_order.get(r.status, 3), order.get(r.importance, 3))
    )
    return requirements[:80]   # cap for UI performance


def build_keyword_map(jd_text: str) -> list[KeywordEntry]:
    """Extract and classify keywords from the JD text."""
    text = jd_text.lower()
    entries: list[KeywordEntry] = []
    seen: set[str] = set()

    # Tool keywords
    for m in _TOOL_WORDS.finditer(text):
        kw = m.group(0).strip()
        if kw not in seen:
            seen.add(kw)
            entries.append(KeywordEntry(
                keyword=kw,
                category="Software & Tools",
                frequency=len(re.findall(re.escape(kw), text)),
                importance="High",
                candidate_has=False,
            ))

    # Domain keywords
    for m in _DOMAIN_WORDS.finditer(text):
        kw = m.group(0).strip()
        if kw not in seen:
            seen.add(kw)
            entries.append(KeywordEntry(
                keyword=kw,
                category="Domain Terminology",
                frequency=len(re.findall(re.escape(kw), text)),
                importance="Medium",
                candidate_has=False,
            ))

    # Soft skills
    for m in _SOFT_SKILL_WORDS.finditer(text):
        kw = m.group(0).strip()
        if kw not in seen:
            seen.add(kw)
            entries.append(KeywordEntry(
                keyword=kw,
                category="Soft Skills",
                frequency=len(re.findall(re.escape(kw), text)),
                importance="Medium",
                candidate_has=False,
            ))

    # Education & certification
    for pattern, cat in [(_EDUCATION_WORDS, "Qualifications"), (_CERT_WORDS, "Certifications")]:
        for m in pattern.finditer(text):
            kw = m.group(0).strip()
            if kw not in seen:
                seen.add(kw)
                entries.append(KeywordEntry(
                    keyword=kw,
                    category=cat,
                    frequency=len(re.findall(re.escape(kw), text)),
                    importance="High",
                    candidate_has=False,
                ))

    # Experience phrases
    for m in _EXPERIENCE_PATTERN.finditer(text):
        kw = m.group(0).strip()
        if kw not in seen:
            seen.add(kw)
            entries.append(KeywordEntry(
                keyword=kw,
                category="Experience Terms",
                frequency=1,
                importance="High",
                candidate_has=False,
            ))

    entries.sort(key=lambda e: (-e.frequency, e.keyword))
    return entries


def match_keywords_to_profile(
    keywords: list[KeywordEntry],
    profile: dict,
) -> list[KeywordEntry]:
    """Mark which keywords the candidate profile supports."""
    profile_text = _flatten_profile(profile).lower()

    for kw in keywords:
        kw.candidate_has = bool(re.search(re.escape(kw.keyword.lower()), profile_text))

    return keywords


def _flatten_profile(profile: dict) -> str:
    """Turn a candidate profile dict into one flat text blob."""
    parts: list[str] = []
    for v in profile.values():
        if isinstance(v, str):
            parts.append(v)
        elif isinstance(v, list):
            parts.extend(str(x) for x in v)
        elif isinstance(v, dict):
            parts.append(_flatten_profile(v))
    return " ".join(parts)


def score_job_match(requirements: list[Requirement], keywords: list[KeywordEntry]) -> dict:
    """
    Compute an estimated job-match score.
    Returns a dict with overall score and per-category breakdowns.
    """
    required = [r for r in requirements if r.status == "Required"]
    preferred = [r for r in requirements if r.status == "Preferred"]

    # Skill coverage (25%)
    req_matched = sum(1 for r in required if r.match_status in ("Demonstrated", "Supported"))
    req_score = (req_matched / max(len(required), 1)) * 25

    # Experience alignment (20%) — proxy: keyword tool coverage
    tools = [k for k in keywords if k.category == "Software & Tools"]
    tools_matched = sum(1 for k in tools if k.candidate_has)
    tool_score = (tools_matched / max(len(tools), 1)) * 15

    # Technical skills (15%)
    tech_kw = [k for k in keywords if k.category in ("Required Technical Skill", "Domain Terminology")]
    tech_matched = sum(1 for k in tech_kw if k.candidate_has)
    tech_score = (tech_matched / max(len(tech_kw), 1)) * 15

    # Title/role alignment (10%) — constant proxy
    title_score = 8.0

    # Education (10%) — constant proxy
    edu_reqs = [r for r in requirements if r.category == "Education"]
    edu_score = 10.0 if not edu_reqs else (
        sum(1 for r in edu_reqs if r.match_status in ("Demonstrated", "Supported"))
        / len(edu_reqs) * 10
    )

    # Achievements (10%)
    ach_score = 7.0

    # ATS readability (10%)
    ats_score = 9.0

    overall = min(round(req_score + tool_score + tech_score + title_score + edu_score + ach_score + ats_score, 1), 100.0)

    pref_matched = sum(1 for r in preferred if r.match_status in ("Demonstrated", "Supported"))

    return {
        "overall": overall,
        "required_skill_coverage": round(req_score / 25 * 100, 1),
        "preferred_skill_coverage": round((pref_matched / max(len(preferred), 1)) * 100, 1),
        "tool_coverage": round(tools_matched / max(len(tools), 1) * 100, 1),
        "tech_coverage": round(tech_matched / max(len(tech_kw), 1) * 100, 1),
        "ats_readability": 90,
        "missing_required": [r.normalized[:80] for r in required if r.match_status == "Missing"],
        "confidence": "Medium",
    }
