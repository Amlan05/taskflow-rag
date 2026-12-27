"""Adzuna India job API (aggregates Naukri-style boards, company sites, etc.)."""
import logging
import math

from jobhunt.core import config, http
from jobhunt.core.models import Job

log = logging.getLogger(__name__)

URL = "https://api.adzuna.com/v1/api/jobs/in/search/{page}"


def search(what, limit=None):
    if not (config.ADZUNA_APP_ID and config.ADZUNA_APP_KEY):
        return []
    limit = limit or config.MAX_JOBS_PER_SEARCH
    days = max(1, math.ceil(config.TIME_RANGE_SECONDS / 86400))
    r = http.get(URL.format(page=1), pause=(0.3, 0.8), params={
        "app_id": config.ADZUNA_APP_ID,
        "app_key": config.ADZUNA_APP_KEY,
        "what": what,
        "results_per_page": min(50, limit),
        "max_days_old": days,
        "sort_by": "date",
        "content-type": "application/json",
    })
    if r is None:
        log.warning("Adzuna '%s' failed", what)
        return []
    jobs = []
    for x in r.json().get("results", []):
        loc = (x.get("location") or {}).get("area") or []
        sal = ""
        if x.get("salary_min") and x.get("salary_is_predicted") in ("0", 0):
            sal = f"₹{int(x['salary_min']):,}" + (f" - ₹{int(x['salary_max']):,}" if x.get("salary_max") else "")
        jobs.append(Job(
            source="Adzuna",
            job_id=f"az:{x.get('id')}",
            title=x.get("title", "").replace("<strong>", "").replace("</strong>", ""),
            company=(x.get("company") or {}).get("display_name", ""),
            location=", ".join(reversed(loc[1:])) if len(loc) > 1 else ", ".join(loc),
            url=x.get("redirect_url", ""),
            posted=(x.get("created") or "")[:10],
            description=(x.get("description") or "").replace("<strong>", "").replace("</strong>", ""),
            salary=sal,
        ))
    log.info("Adzuna '%s': %d jobs", what, len(jobs))
    return jobs
