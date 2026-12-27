"""LinkedIn feed posts like "We're hiring Java devs, send your resume to hr@company.com"."""
import html
import logging
import re
import time
from concurrent.futures import ThreadPoolExecutor

import requests
from bs4 import BeautifulSoup

from jobhunt.core import config, http
from jobhunt.core.models import HiringPost
from jobhunt.matching import profile, top_companies
from jobhunt.sources import firecrawl

log = logging.getLogger(__name__)

EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}")
_BAD_EMAIL = re.compile(r"\.(png|jpe?g|gif|webp|svg)$|noreply|no-reply|example\.com|sentry", re.I)
# US staffing posts flood these searches; they're not India roles.
_NON_INDIA = re.compile(
    r"\b(w2|c2c|corp\s*to\s*corp|h1b|h-1b|gc\s*holders?|green\s*card|usc\b|us\s*citizens?|ead\b|"
    r"opt\b|cpt\b|1099|united\s*states|usa\b|indonesia|jakarta|malaysia|philippines|singapore|dubai|\buae\b|"
    r"saudi|qatar|london|\buk\b|canada|australia|germany|europe)", re.I
)
_FOREIGN_TLD = re.compile(r"\.(id|ph|my|sg|ae|sa|qa|uk|ca|au|de|us)$", re.I)
_SNIPPET_AGE = re.compile(r"^\s*\d+\s*\w+\s*ago\s*[·•-]?\s*(\.\.\.)?\s*")
_ROLE_LINE = re.compile(
    r"((?:senior\s+|sr\.?\s+|junior\s+|jr\.?\s+|lead\s+)?"
    r"(?:java|python|backend|back-end|full[\s-]?stack|software|spring\s*boot|\.net|c#|node(?:\.js)?|"
    r"react|frontend|front-end|devops|data|sde|application|golang|kafka|microservices?)"
    r"[\w\s/.#+-]{0,30}?(?:developer|engineer|sde(?:\s*-?\s*[12i]+)?|programmer))",
    re.I,
)


def extract_emails(text):
    seen = []
    for e in EMAIL_RE.findall(text or ""):
        e = e.strip(".").lower()
        if not _BAD_EMAIL.search(e) and not _FOREIGN_TLD.search(e) and e != profile.EMAIL and e not in seen:
            seen.append(e)
    return seen


def extract_role(text):
    m = _ROLE_LINE.search(text or "")
    if m:
        return re.sub(r"\s+", " ", m.group(1)).strip().title()
    first = (text or "").strip().splitlines()[0] if text else ""
    return first[:80]


def _fetch_post_text(url):
    """Public post pages render without login; pull the post body."""
    r = http.get(url, retries=2, pause=(0.5, 1.5))
    if r is None:
        return ""
    s = BeautifulSoup(r.text, "html.parser")
    el = s.select_one(".attributed-text-segment-list__content") or s.select_one("[data-test-id='main-feed-activity-card__commentary']")
    if el:
        return el.get_text("\n", strip=True)
    m = re.search(r'<meta property="og:description" content="([^"]*)"', r.text)
    return html.unescape(m.group(1)) if m else ""


def _author_from_title(title):
    m = re.match(r"(.+?)(?:'s Post| on LinkedIn| posted on)", title or "")
    if m:
        return m.group(1).strip()
    parts = (title or "").split(" | ")
    return parts[-1].replace("LinkedIn", "").strip(" -") if len(parts) > 1 else ""


def from_firecrawl():
    if not firecrawl.available():
        return []
    tbs = firecrawl.tbs_for(config.POSTS_TIME_RANGE_SECONDS)
    posts, seen = [], set()
    for q in profile.FIRECRAWL_POST_QUERIES:
        for res in firecrawl.search(q, limit=10, tbs=tbs):
            url = (res.get("url") or "").split("?")[0]
            if "linkedin.com/posts/" not in url and "linkedin.com/feed/update/" not in url:
                continue
            if url in seen:
                continue
            seen.add(url)
            text = _SNIPPET_AGE.sub("", res.get("description") or "")
            if not extract_emails(text):
                text = _fetch_post_text(url) or text
            posts.append(HiringPost(
                source="LinkedIn post (search)",
                url=url,
                text=text,
                author=_author_from_title(res.get("title", "")),
                posted=(re.match(r"^\s*(\d+\s*\w+\s*ago)", res.get("description") or "") or [None, ""])[1] or "",
            ))
    log.info("Firecrawl hiring posts: %d candidates", len(posts))
    return posts


_LIMIT_ERROR = re.compile(r"usage|limit|credit|insufficient|payment|quota|exceeded|not.enough", re.I)


def _apify_remaining_usd(token):
    """Monthly free credit left on this Apify account, or None if it can't be checked."""
    try:
        d = requests.get("https://api.apify.com/v2/users/me/limits", params={"token": token}, timeout=20).json()["data"]
        return d["limits"]["maxMonthlyUsageUsd"] - d["current"]["monthlyUsageUsd"]
    except Exception:
        return None


def _run_actor(label, filters, max_posts, limit):
    """One Apify post search on the first account with credit left; falls over to the next account."""
    for n, token in enumerate(config.APIFY_API_TOKENS, 1):
        left = _apify_remaining_usd(token)
        if left is not None and left < config.APIFY_MIN_REMAINING_USD:
            continue
        for attempt in range(3):
            result, r = _call_actor(token, filters, max_posts, limit)
            if r is None:
                log.warning("Apify '%s' failed on account %d: %s", label, n, result)
                return []
            if "concurrent-runs-limit" not in str(result):
                break
            time.sleep(20 * (attempt + 1))  # free plan allows only a few runs at once
        if isinstance(result, list):
            log.info("Apify '%s': %d posts (account %d)", label, len(result), n)
            return result
        if r.status_code in (402, 403) or _LIMIT_ERROR.search(str(result)):
            log.info("Apify account %d hit its limit - trying the next account", n)
            continue
        log.warning("Apify '%s' error: %s", label, str(result)[:300])
        return []
    log.warning("All Apify accounts are out of credit this month - skipping '%s'", label)
    return []


def _call_actor(token, filters, max_posts, limit):
    """Returns (json result, response), or (error text, None) if the request itself failed."""
    try:
        r = requests.post(
            "https://api.apify.com/v2/acts/harvestapi~linkedin-post-search/run-sync-get-dataset-items",
            params={"token": token, "timeout": 280},
            json={**filters, "maxPosts": max_posts, "postedLimit": limit, "sortBy": "date"},
            timeout=300,
        )
        return r.json(), r
    except Exception as e:
        return str(e), None


def from_apify():
    """Runs every search in profile.APIFY_POST_SEARCHES (hiring managers, founders, top-company employees)."""
    if not (config.APIFY_ENABLED and config.APIFY_API_TOKENS):
        return []
    secs = config.POSTS_TIME_RANGE_SECONDS
    limit = "24h" if secs <= 86400 else "week" if secs <= 7 * 86400 else "month"
    searches = profile.APIFY_POST_SEARCHES
    with ThreadPoolExecutor(max_workers=2) as pool:
        batches = list(pool.map(lambda s: (s[0], _run_actor(s[0], s[1], s[2], limit)), searches))
    posts, seen = [], set()
    for label, items in batches:
        for x in items:
            url = (x.get("linkedinUrl") or "").split("?")[0]
            if not url or url in seen:
                continue
            seen.add(url)
            author = x.get("author") or {}
            posts.append(HiringPost(
                source=f"LinkedIn post ({label})",
                url=url,
                text=x.get("content") or "",
                author=author.get("name", ""),
                author_headline=author.get("info") or "",
                posted=((x.get("postedAt") or {}).get("date") or "")[:10],
            ))
    log.info("Apify hiring posts: %d unique candidates", len(posts))
    return posts


# --- Who posted it? ---------------------------------------------------------------------------
# Staffing agencies and resume collectors rarely lead to a shortlist; people hiring for their own
# team (engineering managers, founders, employees asking for referrals) do.
_AGENCY = re.compile(
    r"staffing|consult(?:ing|ancy|ants?)\b|recruitment\s+(?:agency|firm|services|solutions)|\bus\s*it\s*recruit|"
    r"us\s+staffing|bench\s+sales|\bc2c\b|\bc2h\b|contract[\s-]+to[\s-]+hire|third[\s-]party|on\s+behalf\s+of|"
    r"\bour\s+(?:esteemed\s+|reputed\s+)?client|for\s+(?:a|one\s+of)\s+(?:our|the)\s+clients?|mnc\s+client|"
    r"\bplacements?\b|headhunt|freelance\s+recruit|talent\s+(?:consultant|matchmaker)|hr\s+consultant|manpower|"
    r"payroll\s+of|resume\s+database|registration\s+fee",
    re.I,
)
_MANAGER = re.compile(
    r"engineering\s+manager|\bem\b|head\s+of\s+(?:engineering|technology|tech)|director[\w\s,]{0,15}engineering|"
    r"\bvp\b[\w\s,]{0,10}engineering|\bcto\b|tech(?:nical)?\s+lead|team\s+lead|staff\s+engineer|"
    r"principal\s+engineer|engineering\s+lead",
    re.I,
)
_FOUNDER = re.compile(r"\bfounder\b|co-?founder|\bceo\b", re.I)
_ENGINEER = re.compile(r"\bsde\b|\bswe\b|software\s+(?:engineer|developer)|backend|developer|engineer\b", re.I)
_RECRUITER = re.compile(r"recruit|talent\s+acquisition|\bta\b|\bhr\b|human\s+resource|people\s+(?:team|partner)", re.I)
_FIRST_PERSON = re.compile(r"\bmy\s+team\b|\bi'?m\s+hiring\b|\bi\s+am\s+hiring\b|\bjoin\s+(?:my|our)\s+team\b", re.I)
_FREE_MAIL = {"gmail.com", "googlemail.com", "outlook.com", "hotmail.com", "yahoo.com", "yahoo.in", "yahoo.co.in",
              "rediffmail.com", "protonmail.com", "proton.me", "live.com", "icloud.com", "aol.com", "zoho.com"}
_HEADLINE_COMPANY = re.compile(r"(?:\bat\b|@)\s*([A-Za-z0-9][\w&.' -]{1,40}?)(?=\s*(?:\||,|·|-|\(|$))")
_LINK = re.compile(r"https?://[^\s<>\"')\]]+")
_INDIA_PLACE = re.compile(
    r"\bindia\b|bengaluru|bangalore|hyderabad|\bpune\b|mumbai|gurgaon|gurugram|noida|chennai|\bdelhi\b|kolkata|"
    r"ahmedabad|\bncr\b|\bist\b|remote\s*\(?india",
    re.I,
)


def headline_company(headline):
    m = _HEADLINE_COMPANY.search(headline or "")
    return m.group(1).strip(" .-") if m else ""


def classify_poster(headline, text, emails):
    """Returns (poster type, score adjustment, company from headline)."""
    company = headline_company(headline)
    free_only = bool(emails) and all(e.split("@")[-1] in _FREE_MAIL for e in emails)
    if _AGENCY.search(headline or "") or _AGENCY.search(text or ""):
        return "Agency / staffing", -40, company
    if _MANAGER.search(headline or ""):
        kind, pts = "Hiring manager", 15
    elif _FOUNDER.search(headline or ""):
        kind, pts = "Founder", 10
    elif _RECRUITER.search(headline or ""):
        kind, pts = ("Recruiter (personal email)", -20) if free_only else ("Company recruiter", 0)
    elif _ENGINEER.search(headline or ""):
        kind, pts = "Employee (referral)", 10
    elif _FIRST_PERSON.search(text or ""):
        kind, pts = "Hiring manager (from post)", 10
    else:
        kind, pts = ("Unknown (personal email)", -15) if free_only else ("Unknown", -5)
    if _FIRST_PERSON.search(text or "") and pts > 0:
        pts += 5  # "my team is hiring" - the person posting is the one deciding
    if company and top_companies.tier_for(company):
        pts += 10
    return kind, pts, company


def contact_for(text, emails):
    if emails:
        return "Email: " + ", ".join(emails)
    links = [u.rstrip(".,") for u in _LINK.findall(text or "") if "linkedin.com/feed/hashtag" not in u]
    if links:
        return "Apply link: " + links[0]
    return "DM the author / comment on the post"


def is_india_post(text, headline=""):
    """Posts without an email must say where the role is - hiring-manager searches are global."""
    return bool(_INDIA_PLACE.search(text or "") or _INDIA_PLACE.search(headline or ""))


def is_india_relevant(text):
    return not _NON_INDIA.search(text or "")
