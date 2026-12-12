"""
Job Search Module — MBA + 0-1yr roles in Product companies, MNCs, Banks
Sources: LinkedIn, Naukri, Internshala (jobs + internships), Indeed,
         MNC/Bank/Product career pages (via LinkedIn company IDs), Google Jobs

Speed design:
  - Every task = exactly ONE HTTP request (atomic)
  - ThreadPoolExecutor(40) — no thread waits for siblings
  - TIMEOUT = 6s per request
"""

import requests
from bs4 import BeautifulSoup
import datetime
import re
from concurrent.futures import ThreadPoolExecutor, as_completed

SESSION = requests.Session()
SESSION.headers.update({
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "en-US,en;q=0.9",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
})

TIMEOUT = 4  # seconds

# ── Target roles ──────────────────────────────────────────────────────────────
TARGET_ROLES = [
    # Business & Operations
    "Business Analyst", "Junior Business Analyst", "Associate Business Analyst",
    "Operations Analyst", "Business Operations Analyst", "Process Analyst",
    "Management Trainee", "Graduate Trainee",
    # Finance
    "Financial Analyst", "Finance Analyst", "Junior Financial Analyst",
    "Reporting Analyst", "MIS Analyst",
    # Data
    "Data Analyst", "Junior Data Analyst",
    # Marketing & Sales
    "Digital Marketing Analyst", "Marketing Analyst", "Sales Analyst",
    "Sales Executive", "Business Development Executive",
    # Internships
    "Business Analyst Intern", "Finance Intern", "Marketing Intern",
    "Operations Intern", "MBA Intern",
    # Banking & Customer
    "Customer Support Analyst", "Relationship Manager",
    "Credit Analyst", "KYC Analyst", "Bank Operations",
]

BROAD_ROLES = [
    "Business Analyst", "Financial Analyst", "Marketing Analyst",
    "Sales Executive", "Operations Analyst", "MBA Intern",
    "Data Analyst", "MIS Analyst", "Business Development Executive",
]

# Walk-in specific roles (used for walk-in drive scrapers)
WALKIN_ROLES = [
    "Business Analyst", "Financial Analyst", "Finance Analyst",
    "Operations Analyst", "Sales Executive", "Business Development Executive",
    "Marketing Analyst", "Digital Marketing", "MIS Analyst",
    "Data Analyst", "Management Trainee", "KYC Analyst",
    "Customer Support", "Relationship Manager",
]

# Role categories for Browse-by-Role tab
ROLE_CATEGORIES = {
    "💰 Finance & Banking": [
        "Financial Analyst", "Finance Analyst", "Junior Financial Analyst",
        "Finance Intern", "MIS Analyst", "Reporting Analyst",
        "Credit Analyst", "KYC Analyst", "Bank Operations", "MBA Intern",
    ],
    "📊 Business & Operations": [
        "Business Analyst", "Junior Business Analyst", "Associate Business Analyst",
        "Operations Analyst", "Business Operations Analyst", "Process Analyst",
        "Business Analyst Intern", "Operations Intern",
        "Management Trainee", "Graduate Trainee",
    ],
    "📣 Marketing & Digital": [
        "Digital Marketing Analyst", "Marketing Analyst",
        "Marketing Intern",
    ],
    "🤝 Sales & BD": [
        "Sales Analyst", "Sales Executive", "Business Development Executive",
    ],
    "📈 Data & MIS": [
        "Data Analyst", "Junior Data Analyst",
    ],
    "💬 Banking & Support": [
        "Customer Support Analyst", "Relationship Manager",
        "Retail Banking", "Credit Analyst", "KYC Analyst",
    ],
    "🚶 Walk-in Drives": [
        "Business Analyst", "Financial Analyst", "Sales Executive",
        "Operations Analyst", "Business Development Executive",
        "Marketing Analyst", "MIS Analyst", "KYC Analyst",
        "Data Analyst", "Management Trainee", "Relationship Manager",
    ],
}

# ── Target companies (name, LinkedIn company ID) ──────────────────────────────
# Covers: Indian IT/MNCs · Indian conglomerates · Foreign MNCs in India ·
#         Indian Banks & NBFCs · Insurance · Consulting & Big-4 ·
#         Unicorn & funded Indian startups
TARGET_COMPANIES = [
    # ── Indian IT & Services ──────────────────────────────────────────────────
    ("Infosys",              "1036"),
    ("TCS",                  "13521"),
    ("Wipro",                "1318"),
    ("HCL Technologies",     "2529"),
    ("Tech Mahindra",        "19304"),
    ("Mphasis",              "5218"),
    ("LTIMindtree",          "1513552"),
    ("Cognizant",            "1227"),
    ("Hexaware",             "2545"),
    ("Persistent Systems",   "6599"),
    ("Coforge",              "4561"),
    ("NIIT Technologies",    "35414"),
    ("Mastech Holdings",     "48635"),
    ("Cyient",               "9039"),

    # ── Global MNCs with large India presence ─────────────────────────────────
    ("Accenture",            "1033"),
    ("IBM",                  "1009"),
    ("Capgemini",            "4601"),
    ("Deloitte",             "1038"),
    ("EY",                   "2784"),
    ("KPMG",                 "30922"),
    ("PwC",                  "3149"),
    ("McKinsey",             "1126"),
    ("BCG",                  "3465"),
    ("Bain & Company",       "1790"),
    ("Gartner",              "1442"),
    ("Accenture Strategy",   "1033"),
    ("Oracle",               "1067"),
    ("SAP",                  "1115"),
    ("Microsoft",            "1035"),
    ("Amazon",               "1586"),
    ("Google",               "1441"),
    ("Meta",                 "10667"),
    ("Salesforce",           "2119"),
    ("Adobe",                "1467"),
    ("Cisco",                "1063"),
    ("HP",                   "1093"),
    ("Dell",                 "1093"),
    ("JP Morgan Chase",      "1040"),
    ("Goldman Sachs",        "1038"),
    ("Morgan Stanley",       "1043"),
    ("Citi",                 "1048"),
    ("HSBC",                 "2784"),
    ("Standard Chartered",   "9440"),
    ("Barclays",             "3101"),
    ("Deutsche Bank",        "3212"),
    ("BNY Mellon",           "3262"),
    ("State Street",         "4461"),
    ("UBS",                  "4064"),
    ("Credit Suisse",        "3850"),
    ("American Express",     "1237"),
    ("Mastercard",           "2478"),
    ("Visa",                 "1123"),
    ("PayPal",               "2782"),
    ("Thomson Reuters",      "2696"),
    ("Fidelity Investments", "4723"),
    ("S&P Global",           "6485"),
    ("Moody's",              "2453"),
    ("Genpact",              "3578"),
    ("WNS",                  "9463"),
    ("EXL Service",          "3564"),
    ("Concentrix",           "5624"),
    ("Manulife",             "4524"),
    ("Aon",                  "5477"),
    ("Willis Towers Watson", "1065"),
    ("Marsh McLennan",       "1782"),
    ("3M",                   "1326"),
    ("Siemens",              "1442"),
    ("Honeywell",            "1460"),
    ("Bosch",                "3051"),
    ("ABB",                  "3498"),
    ("Schneider Electric",   "1355"),
    ("Philips",              "1060"),
    ("GE",                   "1282"),
    ("Unilever",             "1700"),
    ("Procter & Gamble",     "10440"),
    ("Nestle",               "3014"),
    ("Johnson & Johnson",    "1798"),
    ("Abbott",               "3100"),
    ("Pfizer",               "1842"),
    ("Novartis",             "3272"),
    ("AstraZeneca",          "3007"),

    # ── Indian Banks ──────────────────────────────────────────────────────────
    ("HDFC Bank",            "15547"),
    ("ICICI Bank",           "1508"),
    ("Axis Bank",            "24405"),
    ("Kotak Mahindra Bank",  "6027"),
    ("Yes Bank",             "78741"),
    ("IndusInd Bank",        "22397"),
    ("Federal Bank",         "39062"),
    ("RBL Bank",             "85426"),
    ("IDFC First Bank",      "13397855"),
    ("Bandhan Bank",         "9228069"),
    ("South Indian Bank",    "82697"),
    ("City Union Bank",      "234087"),
    ("State Bank of India",  "9310"),
    ("Bank of Baroda",       "7698"),
    ("Punjab National Bank", "11740"),
    ("Canara Bank",          "11038"),
    ("Union Bank of India",  "15481"),

    # ── NBFCs & Fintech ───────────────────────────────────────────────────────
    ("Bajaj Finance",        "9321"),
    ("Bajaj Finserv",        "17247"),
    ("Muthoot Finance",      "188098"),
    ("Mahindra Finance",     "166974"),
    ("Shriram Finance",      "162897"),
    ("Aditya Birla Capital", "6734"),
    ("Paytm",                "2282569"),
    ("Razorpay",             "3281547"),
    ("PhonePe",              "6353482"),
    ("BharatPe",             "18189516"),
    ("CRED",                 "18145685"),
    ("Groww",                "18168862"),
    ("Zerodha",              "2879592"),
    ("Upstox",               "3454397"),
    ("Angel One",            "1483"),
    ("Navi Technologies",    "28458888"),
    ("Slice",                "18432374"),
    ("KreditBee",            "13207698"),
    ("MoneyTap",             "9247268"),
    ("Lendingkart",          "4817266"),
    ("Capital Float",        "5059768"),
    ("Zeta",                 "10469879"),
    ("Open Financial",       "18152742"),
    ("Jupiter Money",        "18453793"),
    ("Fi Money",             "18383073"),
    ("INDmoney",             "11102327"),
    ("Scripbox",             "3561726"),

    # ── Insurance ─────────────────────────────────────────────────────────────
    ("LIC",                  "161352"),
    ("HDFC Life",            "5321"),
    ("ICICI Prudential Life","2469"),
    ("SBI Life",             "8012"),
    ("Bajaj Allianz",        "20503"),
    ("Tata AIA Life",        "55406"),
    ("Max Life Insurance",   "27748"),
    ("Aditya Birla Sun Life","6734"),
    ("Policybazaar",         "1483"),

    # ── Indian Conglomerates & Large Corporates ───────────────────────────────
    ("Tata Consultancy",     "13521"),
    ("Tata Motors",          "10953"),
    ("Tata Steel",           "3524"),
    ("Tata Communications",  "3523"),
    ("Mahindra & Mahindra",  "3893"),
    ("Mahindra Group",       "3893"),
    ("Aditya Birla Group",   "6734"),
    ("Reliance Industries",  "1288"),
    ("Reliance Jio",         "8279963"),
    ("Reliance Retail",      "3614"),
    ("Godrej Group",         "3527"),
    ("Larsen & Toubro",      "1284"),
    ("L&T Finance",          "1284"),
    ("ITC Limited",          "7516"),
    ("Hindustan Unilever",   "1700"),
    ("Asian Paints",         "28516"),
    ("Hero MotoCorp",        "19745"),
    ("Maruti Suzuki",        "7695"),
    ("Bajaj Auto",           "4498"),
    ("TVS Motor",            "19751"),
    ("Havells",              "28624"),
    ("Crompton",             "70478"),
    ("Voltas",               "19754"),
    ("Pidilite",             "14787"),
    ("Dabur",                "14718"),
    ("Marico",               "14888"),
    ("Emami",                "14936"),
    ("Patanjali",            "3272424"),
    ("Amul",                 "37990"),
    ("Britannia",            "14707"),
    ("Parle Products",       "49700"),
    ("ITC Hotels",           "7516"),
    ("Oberoi Hotels",        "19763"),
    ("Taj Hotels",           "33521"),
    ("OYO",                  "2413876"),
    ("MakeMyTrip",           "38064"),
    ("Yatra",                "272453"),
    ("Thomas Cook India",    "16490"),

    # ── E-commerce & Consumer Internet ────────────────────────────────────────
    ("Flipkart",             "1482285"),
    ("Swiggy",               "4992264"),
    ("Zomato",               "1513387"),
    ("Meesho",               "13143668"),
    ("Nykaa",                "10559082"),
    ("Myntra",               "1559978"),
    ("BigBasket",            "2483"),
    ("Blinkit",              "6290487"),
    ("Dunzo",                "5047498"),
    ("Udaan",                "13272268"),
    ("IndiaMART",            "82553"),
    ("TradeIndia",           "30388"),
    ("Snapdeal",             "1480671"),
    ("ShopClues",            "1695889"),
    ("Licious",              "10394888"),
    ("Country Delight",      "13264773"),
    ("Milkbasket",           "9251028"),
    ("HealthKart",           "2882968"),
    ("PharmEasy",            "10463753"),
    ("1mg",                  "2893688"),
    ("Netmeds",              "4217818"),
    ("Practo",               "2741714"),
    ("Pristyn Care",         "18168960"),
    ("Mfine",                "9295736"),

    # ── SaaS, Product & Tech Startups ─────────────────────────────────────────
    ("Freshworks",           "2969811"),
    ("Zoho",                 "680714"),
    ("Cleartax",             "2996855"),
    ("Chargebee",            "2869399"),
    ("Postman",              "9494463"),
    ("BrowserStack",         "2817196"),
    ("Druva",                "698804"),
    ("Icertis",              "847535"),
    ("Zenoti",               "2948756"),
    ("Darwinbox",            "10541568"),
    ("GreytHR",              "1441"),
    ("Keka HR",              "5076891"),
    ("Leadsquared",          "3019609"),
    ("Capillary Technologies","2869899"),
    ("Niki.ai",              "10563838"),
    ("Sarvam AI",            "96303093"),
    ("Unacademy",            "10528226"),
    ("Byju's",               "6706660"),
    ("Vedantu",              "10580866"),
    ("upGrad",               "10599030"),
    ("Simplilearn",          "2857890"),
    ("Coursera",             "3033574"),
    ("WhiteHat Jr",          "18189516"),
    ("Physics Wallah",       "77474289"),
    ("Razorpay",             "3281547"),
    ("Sprinklr",             "1397370"),
    ("CleverTap",            "4012562"),
    ("WebEngage",            "2854793"),
    ("MoEngage",             "4296476"),
    ("Sigmoid",              "2916671"),
    ("Scaler",               "18431994"),
    ("Internshala",          "2876697"),

    # ── Logistics & Supply Chain ──────────────────────────────────────────────
    ("Delhivery",            "4782882"),
    ("Ecom Express",         "6705566"),
    ("DTDC",                 "24421"),
    ("Blue Dart",            "9432"),
    ("XpressBees",           "10468588"),
    ("Shadowfax",            "9270788"),
    ("Porter",               "10578272"),
    ("Rivigo",               "4781482"),
    ("BlackBuck",            "5070858"),
    ("Rapido",               "13248768"),
    ("Ola",                  "2380728"),
    ("Uber India",           "1826030"),
    ("Bounce",               "18162592"),

    # ── Real Estate & PropTech ────────────────────────────────────────────────
    ("NoBroker",             "5052368"),
    ("Housing.com",          "2892238"),
    ("MagicBricks",          "2438"),
    ("99acres",              "2429"),
    ("Square Yards",         "3554695"),
    ("Anarock",              "9254698"),
    ("PropTiger",            "3554605"),

    # ── Media, Advertising & Marketing Tech ──────────────────────────────────
    ("Times Internet",       "1523"),
    ("HT Media",             "9423"),
    ("Dentsu India",         "4596"),
    ("Ogilvy India",         "1527"),
    ("WPP India",            "2502"),
    ("Publicis Sapient",     "2185"),
    ("Leo Burnett",          "1514"),
    ("Wunderman Thompson",   "3032"),
    ("iProspect",            "3183"),
    ("Madison World",        "9421"),
    ("InMobi",               "2414"),
    ("Viacom18",             "9419"),
    ("Sony India",           "5060"),
    ("Star India",           "2481"),
    ("Zee Entertainment",    "15420"),
]

# ── Helpers ───────────────────────────────────────────────────────────────────
def _is_within_24hrs(date_text: str) -> bool:
    """Return True only if the posting is from today or within the last 24 hours."""
    if not date_text:
        return True   # no date → include (can't determine age)
    t = date_text.lower().strip()
    # Explicit "just now / today / Xm / Xh / Xs" patterns
    if re.search(r"(just now|today|\d+\s*(min|minute|hr|hour|sec))", t):
        return True
    # "1 day ago" is still within 24 hrs; "2 days ago" or more is not
    if re.search(r"\b1 day ago\b", t):
        return True
    if re.search(r"\b[2-9]\d* days? ago\b", t):
        return False
    # ISO / common date formats — accept only today's date
    today = datetime.date.today()
    for fmt in ("%Y-%m-%d", "%d %b %Y", "%b %d, %Y", "%d/%m/%Y"):
        try:
            d = datetime.datetime.strptime(date_text.strip(), fmt).date()
            return (today - d).days <= 1
        except ValueError:
            pass
    return True   # unparseable → include rather than silently drop


def _clean(text) -> str:
    return " ".join(str(text).split()) if text else ""


def _make_job(title, company, location, posted, source, apply_link,
              experience="0-1 Year", description="", salary="", job_type="Regular"):
    return {
        "title":       title,
        "company":     company,
        "location":    location,
        "posted":      posted,
        "source":      source,
        "apply_link":  apply_link,
        "experience":  experience,
        "description": description,
        "salary":      salary,
        "job_type":    job_type,   # "Regular" | "Walk-in Drive"
    }


def _get(url) -> requests.Response | None:
    try:
        return SESSION.get(url, timeout=TIMEOUT, allow_redirects=True)
    except Exception:
        return None


# ── LinkedIn ──────────────────────────────────────────────────────────────────
def _fetch_linkedin_city(role: str, city: str, state_suffix: str) -> list:
    jobs = []
    q   = requests.utils.quote(role)
    loc = requests.utils.quote(city + state_suffix)
    # f_E=1,2 = internship + entry; f_TPR=r86400 = last 24 hrs
    url = (
        f"https://www.linkedin.com/jobs-guest/jobs/api/seeMoreJobPostings/search"
        f"?keywords={q}&location={loc}&f_TPR=r86400&f_E=1%2C2&start=0"
    )
    resp = _get(url)
    if not resp:
        return jobs
    soup = BeautifulSoup(resp.text, "lxml")
    for card in soup.select("li"):
        title_el   = card.select_one(".base-search-card__title")
        company_el = card.select_one(".base-search-card__subtitle")
        loc_el     = card.select_one(".job-search-card__location")
        date_el    = card.select_one("time")
        link_el    = card.select_one("a.base-card__full-link")
        title = _clean(title_el.text) if title_el else ""
        if not title:
            continue
        posted = date_el.get("datetime", "Today") if date_el else "Today"
        if not _is_within_24hrs(posted):
            continue
        jobs.append(_make_job(
            title,
            _clean(company_el.text) if company_el else "N/A",
            _clean(loc_el.text) if loc_el else city,
            posted, "LinkedIn",
            link_el["href"].split("?")[0] if link_el else "https://www.linkedin.com/jobs",
        ))
    return jobs


# ── Target Company via LinkedIn ────────────────────────────────────────────────
def _fetch_company_linkedin(role: str, company_name: str, company_id: str) -> list:
    jobs = []
    q   = requests.utils.quote(role)
    url = (
        f"https://www.linkedin.com/jobs-guest/jobs/api/seeMoreJobPostings/search"
        f"?keywords={q}&f_C={company_id}&f_TPR=r86400&f_E=1%2C2&start=0"
    )
    resp = _get(url)
    if not resp:
        return jobs
    soup = BeautifulSoup(resp.text, "lxml")
    for card in soup.select("li"):
        title_el = card.select_one(".base-search-card__title")
        loc_el   = card.select_one(".job-search-card__location")
        date_el  = card.select_one("time")
        link_el  = card.select_one("a.base-card__full-link")
        title = _clean(title_el.text) if title_el else ""
        if not title:
            continue
        loc_text = _clean(loc_el.text) if loc_el else "India"
        posted = date_el.get("datetime", "Today") if date_el else "Today"
        if not _is_within_24hrs(posted):
            continue
        jobs.append(_make_job(
            title, company_name, loc_text, posted, "Company Portal",
            link_el["href"].split("?")[0] if link_el else "https://www.linkedin.com/jobs",
        ))
    return jobs


# ── Internshala Jobs ──────────────────────────────────────────────────────────
def _fetch_internshala(role: str) -> list:
    jobs = []
    query = role.lower().replace(" ", "-")
    url   = f"https://internshala.com/jobs/{query}-jobs-in-bengaluru-mysuru-mumbai"
    resp  = _get(url)
    if not resp:
        return jobs
    soup = BeautifulSoup(resp.text, "lxml")
    for card in soup.select(".individual_internship")[:15]:
        title_el   = card.select_one(".job-internship-name")
        company_el = card.select_one(".company-name")
        loc_el     = card.select_one(".location_link")
        date_el    = card.select_one(".status-success, .posted-by-container")
        link_el    = card.select_one("a.view_detail_button, a[href*='/jobs/detail/']")
        title = _clean(title_el.text) if title_el else ""
        if not title:
            continue
        href = link_el["href"] if link_el else ""
        jobs.append(_make_job(
            title,
            _clean(company_el.text) if company_el else "N/A",
            _clean(loc_el.text) if loc_el else "Multiple Cities",
            _clean(date_el.text) if date_el else "Today",
            "Internshala",
            ("https://internshala.com" + href if href.startswith("/") else href) or url,
        ))
    return jobs


# ── Internshala Internships ───────────────────────────────────────────────────
def _fetch_internshala_internships(role: str) -> list:
    jobs  = []
    query = role.lower().replace(" ", "-").replace("-intern", "").replace("intern", "").strip("-")
    url   = f"https://internshala.com/internships/{query}-internship-in-bangalore,mumbai,mysore"
    resp  = _get(url)
    if not resp:
        return jobs
    soup = BeautifulSoup(resp.text, "lxml")
    for card in soup.select(".individual_internship")[:15]:
        title_el   = card.select_one(".internship-heading, .profile")
        company_el = card.select_one(".company-name")
        loc_el     = card.select_one(".location_link")
        stip_el    = card.select_one(".stipend")
        link_el    = card.select_one("a.view_detail_button, a[href*='/internship/detail/']")
        title = _clean(title_el.text) if title_el else ""
        if not title:
            continue
        if "intern" not in title.lower():
            title += " Internship"
        href  = link_el["href"] if link_el else ""
        stip  = _clean(stip_el.text) if stip_el else ""
        jobs.append(_make_job(
            title,
            _clean(company_el.text) if company_el else "N/A",
            _clean(loc_el.text) if loc_el else "Multiple Cities",
            "Today", "Internshala",
            ("https://internshala.com" + href if href.startswith("/") else href) or url,
            experience="Internship",
            description=f"Stipend: {stip}" if stip else "",
            salary=stip,
        ))
    return jobs


# ── Naukri ────────────────────────────────────────────────────────────────────
def _fetch_naukri(role: str) -> list:
    jobs = []
    slug = role.lower().replace(" ", "-")
    url  = f"https://www.naukri.com/{slug}-jobs-in-bengaluru-mysore-mumbai?experience=0"
    resp = _get(url)
    if not resp:
        return jobs
    soup = BeautifulSoup(resp.text, "lxml")
    for card in soup.select(".jobTuple, article.jobTupleHeader, .cust-job-tuple")[:12]:
        title_el   = card.select_one("a.title, .title a, .jobTitle")
        company_el = card.select_one(".companyInfo .company-name, .companyInfo a, .subTitle")
        loc_el     = card.select_one(".locWdth, .location")
        date_el    = card.select_one(".type-noticePeriod, .freshness, time")
        link_el    = card.select_one("a.title, a.jobTitle, a[href*='naukri.com']")
        title = _clean(title_el.text) if title_el else ""
        if not title:
            continue
        href = link_el.get("href", "") if link_el else ""
        jobs.append(_make_job(
            title,
            _clean(company_el.text) if company_el else "N/A",
            _clean(loc_el.text) if loc_el else "Multiple Cities",
            _clean(date_el.text) if date_el else "Today",
            "Naukri",
            href if href.startswith("http") else f"https://www.naukri.com/{slug}-jobs",
        ))
    return jobs


# ── Indeed ────────────────────────────────────────────────────────────────────
def _fetch_indeed_city(role: str, city: str) -> list:
    jobs = []
    q   = requests.utils.quote(role)
    loc = requests.utils.quote(city)
    url = f"https://in.indeed.com/jobs?q={q}&l={loc}&fromage=1&explvl=entry_level"
    resp = _get(url)
    if not resp:
        return jobs
    soup = BeautifulSoup(resp.text, "lxml")
    for card in soup.select("div.job_seen_beacon, .jobsearch-SerpJobCard")[:10]:
        title_el   = card.select_one("h2.jobTitle span, .title a")
        company_el = card.select_one(".companyName, .company")
        loc_el     = card.select_one(".companyLocation, .location")
        date_el    = card.select_one(".date, span[data-testid='myJobsStateDate']")
        link_el    = card.select_one("h2.jobTitle a, .title a")
        title = _clean(title_el.text) if title_el else ""
        if not title:
            continue
        href = link_el.get("href", "") if link_el else ""
        full_link = (
            "https://in.indeed.com" + href
            if href.startswith("/") else href
        ) or f"https://in.indeed.com/jobs?q={q}&l={loc}"
        jobs.append(_make_job(
            title,
            _clean(company_el.text) if company_el else "N/A",
            _clean(loc_el.text) if loc_el else city,
            _clean(date_el.text) if date_el else "Today",
            "Indeed", full_link,
        ))
    return jobs


# ── Google Jobs ───────────────────────────────────────────────────────────────
def _fetch_google_jobs(role: str) -> list:
    jobs = []
    q   = requests.utils.quote(f"{role} fresher 0 1 year Bengaluru Mumbai")
    url = f"https://www.google.com/search?q={q}&ibp=htl;jobs&hl=en"
    resp = _get(url)
    if not resp:
        return jobs
    soup = BeautifulSoup(resp.text, "lxml")
    for script in soup.find_all("script"):
        t = script.string or ""
        if "jobPosting" not in t and "htichips" not in t:
            continue
        for match in re.finditer(
            r'"title"\s*:\s*"([^"]+)".*?"hiringOrganization".*?"name"\s*:\s*"([^"]+)"'
            r'.*?"jobLocation".*?"addressLocality"\s*:\s*"([^"]+)"',
            t, re.DOTALL
        ):
            title, company, loc = match.group(1), match.group(2), match.group(3)
            if any(c in loc for c in ["Bengaluru", "Bangalore", "Mumbai", "Mysuru"]):
                jobs.append(_make_job(
                    title, company, loc, "Today", "Google Jobs",
                    f"https://www.google.com/search?q={requests.utils.quote(title+' '+company)}&ibp=htl;jobs",
                ))
    return jobs[:10]


# ── Foundit (Formerly Monster India) ─────────────────────────────────────────
def _fetch_foundit(role: str) -> list:
    jobs = []
    q   = requests.utils.quote(role)
    url = f"https://www.foundit.in/srp/results?query={q}&locations=Bengaluru%7CMumbai%7CMysuru&experienceRanges=0~1"
    resp = _get(url)
    if not resp:
        return jobs
    soup = BeautifulSoup(resp.text, "lxml")
    for card in soup.select(".srpResultCardContainer, .job-container")[:10]:
        title_el   = card.select_one(".jobTitle, h3.title")
        company_el = card.select_one(".companyName, .company")
        loc_el     = card.select_one(".location")
        link_el    = card.select_one("a")
        title = _clean(title_el.text) if title_el else ""
        if not title:
            continue
        href = link_el.get("href", "") if link_el else ""
        full_link = ("https://www.foundit.in" + href if href.startswith("/") else href) or \
                    f"https://www.foundit.in/srp/results?query={q}"
        jobs.append(_make_job(
            title,
            _clean(company_el.text) if company_el else "N/A",
            _clean(loc_el.text) if loc_el else "Multiple Cities",
            "Today", "Foundit", full_link,
        ))
    return jobs


# ── Walk-in Drive: Naukri ─────────────────────────────────────────────────────
def _fetch_walkin_naukri(role: str) -> list:
    """Scrape Naukri walk-in drive listings for a given role."""
    jobs = []
    slug = role.lower().replace(" ", "-")
    url  = (
        f"https://www.naukri.com/walk-in-jobs/{slug}-jobs-in-bengaluru-mysore-mumbai"
        f"?experience=0"
    )
    resp = _get(url)
    if not resp:
        return jobs
    soup = BeautifulSoup(resp.text, "lxml")
    for card in soup.select(".jobTuple, article.jobTupleHeader, .cust-job-tuple")[:12]:
        title_el   = card.select_one("a.title, .title a, .jobTitle")
        company_el = card.select_one(".companyInfo .company-name, .companyInfo a, .subTitle")
        loc_el     = card.select_one(".locWdth, .location")
        date_el    = card.select_one(".type-noticePeriod, .freshness, time")
        link_el    = card.select_one("a.title, a.jobTitle, a[href*='naukri.com']")
        title = _clean(title_el.text) if title_el else ""
        if not title:
            continue
        href = link_el.get("href", "") if link_el else ""
        jobs.append(_make_job(
            title,
            _clean(company_el.text) if company_el else "N/A",
            _clean(loc_el.text) if loc_el else "Multiple Cities",
            _clean(date_el.text) if date_el else "Today",
            "Naukri",
            href if href.startswith("http") else f"https://www.naukri.com/walk-in-jobs/{slug}-jobs",
            job_type="Walk-in Drive",
        ))
    return jobs


# ── Walk-in Drive: LinkedIn keyword search ────────────────────────────────────
def _fetch_walkin_linkedin(role: str, city: str, state_suffix: str) -> list:
    """LinkedIn search adding 'walk in' keyword to find walk-in postings."""
    jobs = []
    q   = requests.utils.quote(f"{role} walk in")
    loc = requests.utils.quote(city + state_suffix)
    url = (
        f"https://www.linkedin.com/jobs-guest/jobs/api/seeMoreJobPostings/search"
        f"?keywords={q}&location={loc}&f_TPR=r86400&f_E=1%2C2&start=0"
    )
    resp = _get(url)
    if not resp:
        return jobs
    soup = BeautifulSoup(resp.text, "lxml")
    for card in soup.select("li"):
        title_el   = card.select_one(".base-search-card__title")
        company_el = card.select_one(".base-search-card__subtitle")
        loc_el     = card.select_one(".job-search-card__location")
        date_el    = card.select_one("time")
        link_el    = card.select_one("a.base-card__full-link")
        title = _clean(title_el.text) if title_el else ""
        if not title:
            continue
        posted = date_el.get("datetime", "Today") if date_el else "Today"
        if not _is_within_24hrs(posted):
            continue
        jobs.append(_make_job(
            title,
            _clean(company_el.text) if company_el else "N/A",
            _clean(loc_el.text) if loc_el else city,
            posted, "LinkedIn",
            link_el["href"].split("?")[0] if link_el else "https://www.linkedin.com/jobs",
            job_type="Walk-in Drive",
        ))
    return jobs


# ── Walk-in Drive: Foundit ────────────────────────────────────────────────────
def _fetch_walkin_foundit(role: str) -> list:
    """Foundit walk-in drive search for a given role."""
    jobs = []
    q   = requests.utils.quote(f"{role} walk in")
    url = (
        f"https://www.foundit.in/srp/results?query={q}"
        f"&locations=Bengaluru%7CMumbai%7CMysuru&experienceRanges=0~1"
    )
    resp = _get(url)
    if not resp:
        return jobs
    soup = BeautifulSoup(resp.text, "lxml")
    for card in soup.select(".srpResultCardContainer, .job-container")[:10]:
        title_el   = card.select_one(".jobTitle, h3.title")
        company_el = card.select_one(".companyName, .company")
        loc_el     = card.select_one(".location")
        link_el    = card.select_one("a")
        title = _clean(title_el.text) if title_el else ""
        if not title:
            continue
        href = link_el.get("href", "") if link_el else ""
        full_link = (
            "https://www.foundit.in" + href if href.startswith("/") else href
        ) or f"https://www.foundit.in/srp/results?query={q}"
        jobs.append(_make_job(
            title,
            _clean(company_el.text) if company_el else "N/A",
            _clean(loc_el.text) if loc_el else "Multiple Cities",
            "Today", "Foundit", full_link,
            job_type="Walk-in Drive",
        ))
    return jobs


# ── Task builder ──────────────────────────────────────────────────────────────
def _build_tasks() -> list:
    tasks = []
    LINKEDIN_CITIES = [
        ("Bengaluru", ", Karnataka, India"),
        ("Mumbai",    ", Maharashtra, India"),
        ("Mysuru",    ", Karnataka, India"),
    ]

    # LinkedIn: all TARGET_ROLES × cities (LinkedIn handles volume well)
    for role in TARGET_ROLES:
        for city, suffix in LINKEDIN_CITIES:
            tasks.append((_fetch_linkedin_city, role, city, suffix))

    # Internshala, Naukri, Indeed — BROAD_ROLES only (avoids 30×N duplicate
    # near-identical queries; broad roles cover all categories)
    for role in BROAD_ROLES:
        tasks.append((_fetch_internshala, role))
        tasks.append((_fetch_internshala_internships, role))

    for role in BROAD_ROLES:
        tasks.append((_fetch_naukri, role))

    for role in BROAD_ROLES:
        for city in ["Bengaluru", "Mumbai"]:
            tasks.append((_fetch_indeed_city, role, city))

    # Target companies — deduplicate by LinkedIn ID, cap at 20 companies to
    # keep total tasks fast (20 × 9 roles = 180 tasks instead of 720+)
    _seen_ids: set = set()
    _unique_companies = []
    for company_name, company_id in TARGET_COMPANIES:
        if company_id not in _seen_ids:
            _seen_ids.add(company_id)
            _unique_companies.append((company_name, company_id))
    _unique_companies = _unique_companies[:20]

    for role in BROAD_ROLES:
        for company_name, company_id in _unique_companies:
            tasks.append((_fetch_company_linkedin, role, company_name, company_id))

    # Google Jobs
    for role in BROAD_ROLES:
        tasks.append((_fetch_google_jobs, role))

    # Foundit
    for role in BROAD_ROLES:
        tasks.append((_fetch_foundit, role))

    # ── Walk-in Drives ────────────────────────────────────────────────────────
    for role in WALKIN_ROLES:
        tasks.append((_fetch_walkin_naukri, role))

    for role in WALKIN_ROLES:
        for city, suffix in LINKEDIN_CITIES:
            tasks.append((_fetch_walkin_linkedin, role, city, suffix))

    for role in WALKIN_ROLES:
        tasks.append((_fetch_walkin_foundit, role))

    return tasks


def _run_task(task_tuple):
    fn, *args = task_tuple
    try:
        return fn(*args)
    except Exception:
        return []


# ── Public API ────────────────────────────────────────────────────────────────
def fetch_all_jobs(max_workers: int = 80) -> list:
    tasks    = _build_tasks()
    all_jobs = []
    seen: set = set()

    with ThreadPoolExecutor(max_workers=max_workers) as pool:
        futures = [pool.submit(_run_task, t) for t in tasks]
        for future in as_completed(futures):
            for job in future.result():
                key = (job["title"].lower()[:40], job["company"].lower()[:30])
                if key not in seen:
                    seen.add(key)
                    all_jobs.append(job)

    return all_jobs
