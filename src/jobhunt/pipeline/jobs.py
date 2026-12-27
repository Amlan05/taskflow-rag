"""Job listings: collect -> dedupe -> fetch descriptions -> score -> save."""
import logging
import time
from concurrent.futures import ThreadPoolExecutor
from functools import partial

from jobhunt.core import config
from jobhunt.db import today
from jobhunt.matching import profile, scoring, top_companies
from jobhunt.pipeline.referrals import attach_referrals, referral_summary
from jobhunt.sources import adzuna, ats, linkedin_jobs

log = logging.getLogger("jobhunt")


def _collect_jobs(seen=()):
    raw = []
    known = set(seen)  # shared by the searches, so overlapping queries stop early
    search = partial(linkedin_jobs.search, known=known)
    with ThreadPoolExecutor(max_workers=1) as side:
        # Company career sites take a few minutes (Workday is paced), so they run alongside LinkedIn.
        careers = side.submit(ats.fetch_all)
        with ThreadPoolExecutor(max_workers=3) as pool:
            for batch in pool.map(search, profile.LINKEDIN_QUERIES):
                raw += batch
        for q in profile.ADZUNA_QUERIES:
            raw += adzuna.search(q)
        raw += careers.result()
    return raw


def run_jobs(store, dry_run=False):
    t0 = time.time()
    seen = store.recent_job_keys()
    log.info("Dedup window %d days: %d known jobs", config.DEDUP_DAYS, len(seen))

    raw = _collect_jobs(seen)
    unique, ids, keys, dupes = [], set(), {}, 0
    for j in raw:
        if not j.title or not j.company:
            continue
        if j.job_id in seen or j.dedup_key in seen:
            dupes += 1
            continue
        if j.job_id in ids:
            continue
        if j.dedup_key in keys:
            # Same role posted for several cities: keep one row and list every city on it.
            first = keys[j.dedup_key]
            city = j.location.split(",")[0].strip()
            if city and city.lower() not in first.location.lower():
                first.location = f"{first.location}; {city}"
            continue
        ids.add(j.job_id)
        keys[j.dedup_key] = j
        unique.append(j)
    log.info("Fetched %d listings -> %d new unique (%d already saved)", len(raw), len(unique), dupes)

    candidates = []
    for j in unique:
        pts, reject = scoring.title_score(j.title)
        if not reject:
            candidates.append((pts, j))
    log.info("%d pass the title filter", len(candidates))

    li = [j for pts, j in sorted(candidates, key=lambda x: -x[0]) if j.source == "LinkedIn"]
    todo = li[: config.MAX_JOBS_TO_FETCH_DESCRIPTION]
    # Best titles first, and a hard time budget: if LinkedIn throttles, the run moves on
    # (unfetched jobs are scored on the title and capped) instead of hanging.
    deadline = time.time() + config.DESCRIPTION_FETCH_MINUTES * 60
    fetch = partial(linkedin_jobs.fetch_details, deadline=deadline)
    failed = todo
    # Throttling comes in bursts: each retry pass waits longer first and goes slower.
    for workers, wait in ((4, 0), (2, 20), (1, 60)):
        if not failed or time.time() + wait >= deadline:
            break
        if wait:
            log.info("Retrying %d blocked job pages more slowly", len(failed))
            time.sleep(wait)
        with ThreadPoolExecutor(max_workers=workers) as pool:
            ok = list(pool.map(fetch, failed))
        failed = [j for j, good in zip(failed, ok) if not good]
    log.info("Fetched %d of %d LinkedIn job descriptions (%d failed, %d over the cap)",
             len(todo) - len(failed), len(li), len(failed), len(li) - len(todo))

    good = []
    for _, j in candidates:
        j.match = scoring.score(j.title, j.description, j.seniority)
        if j.match.score >= config.MIN_MATCH_SCORE:
            good.append(j)
    good.sort(key=lambda j: -j.match.score)
    log.info("%d jobs score >= %d", len(good), config.MIN_MATCH_SCORE)

    try:
        ref_rows = attach_referrals(store, good, dry_run)
    except Exception:  # contacts are a bonus - never lose the jobs over them
        log.exception("Referral lookup failed; saving jobs without new contacts")
        ref_rows = []

    rows = []
    for j in good:
        m = j.match
        why = m.why if j.description else m.why + " (title only - description not fetched)"
        rows.append({
            "Date Found": today(),
            "Company": j.company,
            "Top Company": top_companies.tier_for(j.company),
            "Job Title": j.title,
            "Location": j.location,
            "Match Score": m.score,
            "Priority": m.priority,
            "Status": "New",
            "Apply URL": j.url,
            "Source": j.source,
            "Posted Date": j.posted,
            "Experience": m.exp_text,
            "Seniority": j.seniority,
            "Applicants": j.applicants,
            "CTC/Salary": j.salary or "Not disclosed",
            "Resume To Use": m.resume,
            "Why Match": why,
            "Skill Gaps": ", ".join(m.gaps),
            "Referrals": referral_summary(j.referrals),
            "Job ID": j.job_id,
            "Dedup Key": j.dedup_key,
            "Notes": "",
        })
    if dry_run:
        for r in rows[:25]:
            log.info("  %3s  %-45.45s  %-25.25s  %s", r["Match Score"], r["Job Title"], r["Company"], r["Experience"])
    else:
        store.prepend("jobs", rows)  # inserted as a block under the header: best first
        store.prepend("referrals", ref_rows)
    log.info("Jobs done in %.0fs: %d added, %d referral contacts", time.time() - t0, len(rows), len(ref_rows))
    return {"jobs_added": len(rows), "referrals_added": len(ref_rows)}
