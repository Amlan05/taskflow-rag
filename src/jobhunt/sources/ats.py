"""Jobs straight from companies' own career sites, through the public job-board APIs they publish:
Greenhouse, Lever, Ashby, SmartRecruiters and Workday.

These come with full descriptions and often appear before (or never on) LinkedIn's guest search.
Every board below was checked to belong to the real company and to list India roles (Dec 2026).
Add more as (company, provider, board id); for Workday the id is "tenant|wdN|site", from the
careers URL https://<tenant>.wd<N>.myworkdayjobs.com/<site>.
"""
import logging
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone

import requests
from bs4 import BeautifulSoup

from jobhunt.core import config
from jobhunt.core.models import Job
from jobhunt.matching import scoring

log = logging.getLogger(__name__)

BOARDS = [
    # Indian product / fintech
    ("Paytm", "lever", "paytm"),
    ("Meesho", "lever", "meesho"),
    ("CRED", "lever", "cred"),
    ("Zeta", "lever", "zeta"),
    ("FamPay", "lever", "fampay"),
    ("Mindtickle", "lever", "mindtickle"),
    ("Groww", "greenhouse", "groww"),
    ("InMobi", "greenhouse", "inmobi"),
    ("Glance", "greenhouse", "glance"),
    ("Razorpay", "greenhouse", "razorpaysoftwareprivatelimited"),
    ("HackerRank", "greenhouse", "hackerrank"),
    ("Sigmoid", "greenhouse", "sigmoid"),
    ("Druva", "greenhouse", "druva"),
    ("Swiggy", "smartrecruiters", "Swiggy"),
    ("Freshworks", "smartrecruiters", "Freshworks"),
    ("Sarvam AI", "ashby", "sarvam"),
    ("Atlan", "ashby", "atlan"),
    ("SpotDraft", "ashby", "spotdraft"),
    # Trading / HFT
    ("Graviton Research Capital", "greenhouse", "gravitonresearchcapital"),
    ("NK Securities Research", "greenhouse", "nksecuritiesresearch"),
    ("Tower Research Capital", "greenhouse", "towerresearchcapital"),
    ("AlphaGrep Securities", "greenhouse", "alphagrepsecurities"),
    ("Squarepoint Capital", "greenhouse", "squarepointcapital"),
    ("IMC Trading", "greenhouse", "imc"),
    ("WorldQuant", "greenhouse", "worldquant"),
    ("Jump Trading", "greenhouse", "jumptrading"),
    # Banks / financial services (Workday)
    ("Visa", "workday", "visa|wd5|Visa"),
    ("Mastercard", "workday", "mastercard|wd1|CorporateCareers"),
    ("PayPal", "workday", "paypal|wd1|jobs"),
    ("Morgan Stanley", "workday", "ms|wd5|External"),
    ("Deutsche Bank", "workday", "db|wd3|DBWebSite"),
    ("Barclays", "workday", "barclays|wd3|External_Career_Site_Barclays"),
    ("Citi", "workday", "citi|wd5|2"),
    ("Wells Fargo", "workday", "wf|wd1|WellsFargoJobs"),
    ("State Street", "workday", "statestreet|wd1|Global"),
    ("Northern Trust", "workday", "ntrs|wd1|northerntrust"),
    ("Fidelity Investments", "workday", "fmr|wd1|FidelityCareers"),
    ("Capital One", "workday", "capitalone|wd12|Capital_One"),
    ("BlackRock", "workday", "blackrock|wd1|BlackRock_Professional"),
    ("S&P Global", "workday", "spgi|wd5|SPGI_Careers"),
    ("LSEG", "workday", "lseg|wd3|Careers"),
    ("Nasdaq", "workday", "nasdaq|wd1|Global_External_Site"),
    ("Experian", "smartrecruiters", "Experian"),
    ("Clearwater Analytics", "greenhouse", "clearwater"),
    ("Stripe", "greenhouse", "stripe"),
    ("Coinbase", "greenhouse", "coinbase"),
    ("Toast", "greenhouse", "toast"),
    # Big tech / product MNCs (Workday)
    ("NVIDIA", "workday", "nvidia|wd5|NVIDIAExternalCareerSite"),
    ("Salesforce", "workday", "salesforce|wd12|External_Career_Site"),
    ("Adobe", "workday", "adobe|wd5|external_experienced"),
    ("Intel", "workday", "intel|wd1|External"),
    ("Cisco", "workday", "cisco|wd5|Cisco_Careers"),
    ("HP", "workday", "hp|wd5|ExternalCareerSite"),
    ("Micron", "workday", "micron|wd1|External"),
    ("Broadcom", "workday", "broadcom|wd1|External_Career"),
    ("Cadence", "workday", "cadence|wd1|External_Careers"),
    ("Motorola Solutions", "workday", "motorolasolutions|wd5|Careers"),
    ("Philips", "workday", "philips|wd3|jobs-and-careers"),
    ("Red Hat", "workday", "redhat|wd5|jobs"),
    ("Workday", "workday", "workday|wd5|Workday"),
    ("Thomson Reuters", "workday", "thomsonreuters|wd5|External_Career_Site"),
    ("Target", "workday", "target|wd5|targetcareers"),
    ("Lowe's", "workday", "lowes|wd5|LWS_External_CS"),
    ("Nike", "workday", "nike|wd1|nke"),
    ("NielsenIQ", "smartrecruiters", "NielsenIQ"),
    # SaaS / infra
    ("Databricks", "greenhouse", "databricks"),
    ("MongoDB", "greenhouse", "mongodb"),
    ("Rubrik", "greenhouse", "rubrik"),
    ("Pure Storage", "greenhouse", "purestorage"),
    ("Okta", "greenhouse", "okta"),
    ("Zscaler", "greenhouse", "zscaler"),
    ("Datadog", "greenhouse", "datadog"),
    ("New Relic", "greenhouse", "newrelic"),
    ("Sumo Logic", "greenhouse", "sumologic"),
    ("Elastic", "greenhouse", "elastic"),
    ("GitLab", "greenhouse", "gitlab"),
    ("Fivetran", "greenhouse", "fivetran"),
    ("Yugabyte", "greenhouse", "yugabyte"),
    ("SingleStore", "greenhouse", "singlestore"),
    ("Braze", "greenhouse", "braze"),
    ("Samsara", "greenhouse", "samsara"),
    ("Twilio", "greenhouse", "twilio"),
    ("Agoda", "greenhouse", "agoda"),
    ("Airbnb", "greenhouse", "airbnb"),
    ("Cloudflare", "greenhouse", "cloudflare"),
    ("Anthropic", "greenhouse", "anthropic"),
    ("ElevenLabs", "ashby", "elevenlabs"),
    ("Anyscale", "ashby", "anyscale"),
]

# Workday has no country filter in its public search, so these searches include "India" and the
# results are checked by location. One search per theme, a few pages each.
WORKDAY_SEARCHES = ["software engineer India", "backend developer India"]
WORKDAY_PAGES = 2  # x 20 results
# Workday rate-limits per visitor across all companies, so its boards are read one at a time, slowly.
WORKDAY_PAUSE = 1.0

_INDIA = re.compile(
    r"india|\bIND\b|bengaluru|bangalore|hyderabad|pune|mumbai|gurgaon|gurugram|noida|chennai|delhi|kolkata|ahmedabad", re.I
)
_H = {"Accept": "application/json", "Content-Type": "application/json", "User-Agent": "Mozilla/5.0"}


def _cutoff():
    # Boards keep roles open for months; only new ones matter, and anything older than the dedup
    # window would be re-added after its 15 days expire.
    return datetime.now(timezone.utc) - timedelta(days=config.ATS_MAX_AGE_DAYS)


def _recent(when):
    return when is not None and when >= _cutoff()


def _iso(s):
    try:
        return datetime.fromisoformat(str(s).replace("Z", "+00:00"))
    except ValueError:
        return None


def _wanted(title):
    """Skip clearly wrong titles (sales, senior, QA...) before spending a request on the description."""
    return not scoring.title_score(title)[1]


def _text(html):
    return BeautifulSoup(html or "", "html.parser").get_text(" ", strip=True)


def _greenhouse(company, slug):
    r = requests.get(f"https://boards-api.greenhouse.io/v1/boards/{slug}/jobs", params={"content": "true"}, timeout=30)
    r.raise_for_status()
    jobs = []
    for x in r.json().get("jobs", []):
        loc = (x.get("location") or {}).get("name", "")
        when = _iso(x.get("first_published") or x.get("updated_at") or "")
        if not _INDIA.search(loc) or not _recent(when):
            continue
        # content is HTML-escaped HTML
        text = _text(_text(x.get("content", "")))
        jobs.append(Job(
            source="Company site", job_id=f"gh:{slug}:{x['id']}", title=x.get("title", ""), company=company,
            location=loc, url=x.get("absolute_url", ""), posted=when.date().isoformat(), description=text,
        ))
    return jobs


def _lever(company, slug):
    r = requests.get(f"https://api.lever.co/v0/postings/{slug}", params={"mode": "json"}, timeout=30)
    r.raise_for_status()
    jobs = []
    for x in r.json():
        cats = x.get("categories") or {}
        loc = ", ".join(cats.get("allLocations") or [cats.get("location") or ""])
        when = datetime.fromtimestamp(x["createdAt"] / 1000, timezone.utc) if x.get("createdAt") else None
        if not _INDIA.search(loc) or not _recent(when):
            continue
        lists = " ".join(f"{li.get('text', '')} {_text(li.get('content', ''))}" for li in x.get("lists") or [])
        jobs.append(Job(
            source="Company site", job_id=f"lv:{slug}:{x['id']}", title=x.get("text", ""), company=company,
            location=loc, url=x.get("hostedUrl", ""), posted=when.date().isoformat(),
            description=f"{x.get('descriptionPlain', '')} {lists} {x.get('additionalPlain', '')}",
        ))
    return jobs


def _ashby(company, slug):
    r = requests.get(f"https://api.ashbyhq.com/posting-api/job-board/{slug}", timeout=30)
    r.raise_for_status()
    jobs = []
    for x in r.json().get("jobs", []):
        country = ((x.get("address") or {}).get("postalAddress") or {}).get("addressCountry", "")
        locs = [x.get("location") or ""] + [s.get("location", "") for s in x.get("secondaryLocations") or []]
        loc = "; ".join(l for l in locs if l)
        when = _iso(x.get("publishedAt") or "")
        if not (_INDIA.search(loc) or _INDIA.search(str(country))) or not _recent(when) or not x.get("isListed", True):
            continue
        jobs.append(Job(
            source="Company site", job_id=f"ab:{slug}:{x['id']}", title=x.get("title", ""), company=company,
            location=loc or "India", url=x.get("jobUrl", ""), posted=when.date().isoformat(),
            description=x.get("descriptionPlain") or _text(x.get("descriptionHtml")),
        ))
    return jobs


def _smartrecruiters(company, cid):
    base = f"https://api.smartrecruiters.com/v1/companies/{cid}/postings"
    jobs, offset = [], 0
    while offset < 500:
        d = requests.get(base, params={"country": "in", "limit": 100, "offset": offset}, timeout=30)
        d.raise_for_status()
        d = d.json()
        page = d.get("content", [])
        for x in page:
            when = _iso(x.get("releasedDate") or "")
            if not _recent(when) or not _wanted(x.get("name", "")):
                continue
            det = requests.get(f"{base}/{x['id']}", timeout=30).json()
            sections = (det.get("jobAd") or {}).get("sections") or {}
            text = " ".join(_text(sections.get(k, {}).get("text")) for k in ("jobDescription", "qualifications", "additionalInformation"))
            loc = x.get("location") or {}
            jobs.append(Job(
                source="Company site", job_id=f"sr:{cid}:{x['id']}", title=x.get("name", ""), company=company,
                location=", ".join(v for v in (loc.get("city"), "India") if v),
                url=det.get("postingUrl") or f"https://jobs.smartrecruiters.com/{cid}/{x['id']}",
                posted=when.date().isoformat(), description=text,
            ))
        offset += len(page)
        if not page or offset >= d.get("totalFound", 0):
            break
    return jobs


_wd_lock = threading.Lock()


def _wd(method, url, **kw):
    """Workday request: paced, with backoff when it answers 429 or a non-JSON 'slow down' page."""
    for attempt in range(3):
        with _wd_lock:
            time.sleep(WORKDAY_PAUSE)
        r = requests.request(method, url, headers=_H, timeout=30, **kw)
        if r.status_code == 200:
            try:
                return r.json()
            except ValueError:
                pass
        elif r.status_code not in (429, 500, 502, 503, 504):
            r.raise_for_status()
        if attempt < 2:
            time.sleep(5 * 3 ** attempt)  # 5s, 15s - a blocked company is skipped, not waited out
    raise RuntimeError(f"Workday kept refusing {url.split('/wday')[0]}")


def _workday_age(posted_on):
    """'Posted Today' / 'Posted Yesterday' / 'Posted 5 Days Ago' / 'Posted 30+ Days Ago' -> days (None if unknown)."""
    s = (posted_on or "").lower()
    if "today" in s:
        return 0
    if "yesterday" in s:
        return 1
    m = re.search(r"(\d+)\+?\s*day", s)
    return int(m.group(1)) + (1 if "+" in s else 0) if m else None


def _workday(company, board):
    tenant, wd, site = board.split("|")
    host = f"https://{tenant}.{wd}.myworkdayjobs.com"
    api = f"{host}/wday/cxs/{tenant}/{site}"
    seen, jobs = set(), []
    for q in WORKDAY_SEARCHES:
        for page in range(WORKDAY_PAGES):
            postings = _wd("POST", f"{api}/jobs", json={"appliedFacets": {}, "limit": 20, "offset": 20 * page,
                                                        "searchText": q}).get("jobPostings", [])
            for x in postings:
                path, title = x.get("externalPath", ""), x.get("title", "")
                age = _workday_age(x.get("postedOn"))
                if not path or path in seen or age is None or age > config.ATS_MAX_AGE_DAYS or not _wanted(title):
                    continue
                seen.add(path)
                loc = x.get("locationsText", "")
                # "3 Locations" hides the cities: the detail lists them, so check India there.
                if not _INDIA.search(loc) and not re.match(r"\d+ Locations", loc):
                    continue
                info = _wd("GET", f"{api}{path}").get("jobPostingInfo", {})
                loc = "; ".join([info.get("location", "")] + list(info.get("additionalLocations") or [])) or loc
                if not _INDIA.search(loc):
                    continue
                jobs.append(Job(
                    source="Company site", job_id=f"wd:{tenant}:{info.get('jobReqId') or path}", title=title, company=company,
                    location=loc, url=info.get("externalUrl") or f"{host}/{site}{path}",
                    posted=(info.get("startDate") or (date.today() - timedelta(days=age)).isoformat())[:10],
                    description=_text(info.get("jobDescription")),
                ))
            if len(postings) < 20:
                break
    return jobs


_FETCH = {"greenhouse": _greenhouse, "lever": _lever, "ashby": _ashby,
          "smartrecruiters": _smartrecruiters, "workday": _workday}


def _board(entry):
    company, provider, board = entry
    try:
        return _FETCH[provider](company, board)
    except Exception as e:  # a board can move or vanish; skip it, don't fail the run
        log.warning("%s board (%s/%s) failed: %s", company, provider, board, e)
        return []


def _workday_all(boards):
    """One company at a time; if 5 in a row are blocked, Workday is refusing this visitor - stop for this run."""
    results, blocked = [], 0
    for b in boards:
        if blocked >= 5:
            results.append([])
            continue
        try:
            jobs = _workday(b[0], b[2])
            blocked = 0
        except Exception as e:
            log.warning("%s board (workday) failed: %s", b[0], e)
            jobs, blocked = [], blocked + 1
            if blocked == 5:
                log.warning("Workday is blocking requests - skipping the remaining Workday companies this run")
        results.append(jobs)
    return results


def fetch_all():
    if not config.ATS_ENABLED:
        return []
    # Workday boards one at a time in their own thread; the other providers in parallel.
    wd = [b for b in BOARDS if b[1] == "workday"]
    rest = [b for b in BOARDS if b[1] != "workday"]
    with ThreadPoolExecutor(max_workers=9) as pool:
        wd_future = pool.submit(_workday_all, wd)
        rest_results = list(pool.map(_board, rest))
        wd_results = wd_future.result()
    order = rest + wd
    results = rest_results + wd_results
    out = [j for batch in results for j in batch]
    by_provider = {}
    for (_, provider, _), batch in zip(order, results):
        by_provider[provider] = by_provider.get(provider, 0) + len(batch)
    log.info("Company career sites: %d new India jobs from %d boards (%s)", len(out), len(BOARDS),
             ", ".join(f"{k} {v}" for k, v in by_provider.items()))
    return out
