"""LinkedIn public (guest) job search - no login or API key needed."""
import logging

from bs4 import BeautifulSoup

from jobhunt.core import config, http
from jobhunt.core.models import Job

log = logging.getLogger(__name__)

SEARCH_URL = "https://www.linkedin.com/jobs-guest/jobs/api/seeMoreJobPostings/search"
DETAIL_URL = "https://www.linkedin.com/jobs-guest/jobs/api/jobPosting/{}"
INDIA_GEO_ID = "102713980"


def _text(node, sel):
    el = node.select_one(sel)
    return el.get_text(" ", strip=True) if el else ""


STALE_PAGES = 2  # stop after this many pages in a row with nothing new


def search(keywords, limit=None, known=None):
    """Newest first. `known` (shared set of job IDs / dedup keys already in the sheet or found by another
    query this run): once STALE_PAGES pages in a row bring nothing new, the rest is older, so stop."""
    limit = limit or config.MAX_JOBS_PER_SEARCH
    known = set() if known is None else known
    jobs, start, stale = [], 0, 0
    while len(jobs) < limit:
        r = http.get(SEARCH_URL, params={
            "keywords": keywords,
            "location": "India",
            "geoId": INDIA_GEO_ID,
            "f_TPR": config.TIME_RANGE,
            "sortBy": "DD",
            "start": start,
        })
        if r is None or not r.text.strip():
            break
        cards = BeautifulSoup(r.text, "html.parser").select("div.base-card")
        if not cards:
            break
        fresh = 0
        for c in cards:
            urn = c.get("data-entity-urn", "")
            jid = urn.rsplit(":", 1)[-1]
            if not jid.isdigit():
                continue
            t = c.select_one("time")
            jobs.append(Job(
                source="LinkedIn",
                job_id=f"li:{jid}",
                title=_text(c, "h3.base-search-card__title"),
                company=_text(c, "h4.base-search-card__subtitle"),
                location=_text(c, ".job-search-card__location"),
                url=f"https://www.linkedin.com/jobs/view/{jid}",
                posted=t.get("datetime", "") if t else "",
                salary=_text(c, ".job-search-card__salary-info"),
            ))
            j = jobs[-1]
            if j.job_id not in known and j.dedup_key not in known:
                fresh += 1
            known.update((j.job_id, j.dedup_key))
        start += len(cards)
        stale = 0 if fresh else stale + 1
        if stale >= STALE_PAGES:
            break
    log.info("LinkedIn '%s': %d jobs", keywords, len(jobs[:limit]))
    return jobs[:limit]


def fetch_details(job, deadline=None):
    """Fills description, seniority, applicants. Returns True on success."""
    r = http.get(DETAIL_URL.format(job.job_id.split(":", 1)[1]), pause=(0.8, 2.0), deadline=deadline)
    if r is None:
        return False
    s = BeautifulSoup(r.text, "html.parser")
    job.description = _text(s, ".show-more-less-html__markup")
    for li in s.select("li.description__job-criteria-item"):
        label = _text(li, "h3").lower()
        if "seniority" in label:
            job.seniority = _text(li, "span")
    job.applicants = _text(s, ".num-applicants__caption") or _text(s, ".num-applicants__figure")
    return bool(job.description)
