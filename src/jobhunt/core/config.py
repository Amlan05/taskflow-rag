import os
from pathlib import Path

from dotenv import load_dotenv

# Project folder: holds .env, data/ and logs/. Set JOBHUNT_HOME when the package is installed elsewhere (e.g. on a server).
ROOT = Path(os.getenv("JOBHUNT_HOME") or Path(__file__).resolve().parents[3])
LOGS_DIR = ROOT / "logs"
load_dotenv(ROOT / ".env")


def _str(name, default=""):
    return os.getenv(name, default).strip().strip("'\"")


def _int(name, default):
    try:
        return int(_str(name, str(default)))
    except ValueError:
        return default


def _float(name, default):
    try:
        return float(_str(name, str(default)))
    except ValueError:
        return default


def _bool(name, default):
    return _str(name, str(default)).lower() in ("1", "true", "yes", "on")


def _seconds(time_range, default=86400):
    """LinkedIn style 'r86400' -> 86400."""
    digits = "".join(ch for ch in time_range if ch.isdigit())
    return int(digits) if digits else default


SERVICE_ACCOUNT_FILE = _str("GOOGLE_SERVICE_ACCOUNT_FILE")
SHEET_NAME = _str("GOOGLE_SHEET_NAME", "Job Openings")
SHEET_URL = _str("GOOGLE_SHEET_URL")
LINKEDIN_SHEET_URL = _str("LINKEDIN_GOOGLE_SHEET_URL") or SHEET_URL

JOBS_TAB = _str("JOBS_TAB", "Jobs")
REFERRALS_TAB = _str("REFERRALS_TAB", "Referrals")
HIRING_POSTS_TAB = _str("HIRING_POSTS_TAB", "Hiring Posts")

TIME_RANGE = _str("TIME_RANGE", "r259200")
TIME_RANGE_SECONDS = _seconds(TIME_RANGE)
POSTS_TIME_RANGE_SECONDS = _seconds(_str("LINKEDIN_SEARCH_TIME_RANGE", TIME_RANGE))
MAX_JOBS_PER_SEARCH = _int("MAX_JOBS_PER_SEARCH", 300)
MAX_JOBS_TO_FETCH_DESCRIPTION = _int("MAX_JOBS_TO_FETCH_DESCRIPTION", 900)
DESCRIPTION_FETCH_MINUTES = _int("DESCRIPTION_FETCH_MINUTES", 20)
# Top companies' own career boards (Greenhouse / Lever); only roles published in the last N days
ATS_ENABLED = _bool("ATS_ENABLED", True)
ATS_MAX_AGE_DAYS = _int("ATS_MAX_AGE_DAYS", 14)
MIN_MATCH_SCORE = _int("MIN_MATCH_SCORE", 40)
DEDUP_DAYS = _int("DEDUP_DAYS", 15)
CANDIDATE_YEARS = _float("CANDIDATE_YEARS", 1.4)

# Your contact details, used in outreach drafts. Kept in .env so they are never committed.
CANDIDATE_NAME = _str("CANDIDATE_NAME") or "Your Name"
CANDIDATE_EMAIL = _str("CANDIDATE_EMAIL").lower()
CANDIDATE_PHONE = _str("CANDIDATE_PHONE")
CANDIDATE_LINKEDIN = _str("CANDIDATE_LINKEDIN")
CANDIDATE_GRAD_YEAR = _str("CANDIDATE_GRAD_YEAR")  # two digits, for notes to alumni
# How you describe yourself in drafts. See .env.example for where each one is used.
CANDIDATE_TAGLINE = _str("CANDIDATE_TAGLINE") or "Software Engineer"
CANDIDATE_PITCH = _str("CANDIDATE_PITCH") or "backend software engineer"
CANDIDATE_DM_PITCH = _str("CANDIDATE_DM_PITCH") or CANDIDATE_PITCH
CANDIDATE_DM_EXTRA = _str("CANDIDATE_DM_EXTRA")
CANDIDATE_APPLICATION_INTRO = _str("CANDIDATE_APPLICATION_INTRO") or f"I'm a {CANDIDATE_PITCH}."
CANDIDATE_REFERRAL_INTRO = _str("CANDIDATE_REFERRAL_INTRO") or f"{CANDIDATE_PITCH}."
RESUME_JAVA = _str("RESUME_JAVA") or "Java resume"
RESUME_PYTHON = _str("RESUME_PYTHON") or "Python resume"

# Dashboard password (required for --lan and for any hosted deployment)
DASHBOARD_PASSWORD = _str("DASHBOARD_PASSWORD")

ADZUNA_APP_ID = _str("ADZUNA_APP_ID")
ADZUNA_APP_KEY = _str("ADZUNA_APP_KEY")

FIRECRAWL_API_KEY = _str("FIRECRAWL_API_KEY")
FIRECRAWL_MIN_CREDITS = _int("FIRECRAWL_MIN_CREDITS", 60)

APIFY_API_TOKEN = _str("APIFY_API_TOKEN")
# Used in order: when an account's free monthly credit runs out, the next one takes over.
APIFY_API_TOKENS = [
    t for t in dict.fromkeys([APIFY_API_TOKEN, _str("APIFY_API_TOKEN_2"), _str("APIFY_API_TOKEN_3")]) if t
]
APIFY_MIN_REMAINING_USD = _float("APIFY_MIN_REMAINING_USD", 0.30)
APIFY_ENABLED = _bool("APIFY_ENABLED", True)
APIFY_MAX_POSTS_PER_QUERY = _int("APIFY_MAX_POSTS_PER_QUERY", 20)
# Staffing-agency / resume-collection posts are dropped unless this is true
POSTS_INCLUDE_AGENCIES = _bool("POSTS_INCLUDE_AGENCIES", False)

APOLLO_API_KEY = _str("APOLLO_API_KEY")
NOTES_TAB = _str("NOTES_TAB", "Notes")

# Reminder emails (Gmail SMTP with an app password)
SMTP_USER = _str("SMTP_USER")
SMTP_APP_PASSWORD = _str("SMTP_APP_PASSWORD").replace(" ", "")
# One or more recipients, comma-separated
NOTIFY_EMAILS = [e.strip() for e in _str("NOTIFY_EMAIL_TO").split(",") if e.strip()]
NOTIFY_EMAIL_TO = ", ".join(NOTIFY_EMAILS)
REMINDER_HOUR = _int("REMINDER_HOUR", 20)  # 24h clock, IST
COMPANIES_TAB = _str("COMPANIES_TAB", "Companies")

# SQLite database file (all jobs, referrals, posts, notes, companies).
DATABASE_PATH = Path(_str("DATABASE_PATH", str(ROOT / "data" / "jobhunt.db")))
if not DATABASE_PATH.is_absolute():
    DATABASE_PATH = ROOT / DATABASE_PATH
FIND_EMAILS = _bool("FIND_EMAILS", True)

MAX_REFERRAL_COMPANIES = _int("MAX_REFERRAL_COMPANIES", 8)
REFERRAL_CACHE_DAYS = _int("REFERRAL_CACHE_DAYS", 30)
REFERRAL_MIN_SCORE = _int("REFERRAL_MIN_SCORE", 55)

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/126.0 Safari/537.36"
)
