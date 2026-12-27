"""Referral contacts for good jobs: look up, reuse cached ones, and backfill saved jobs."""
import logging

from jobhunt.contacts import emails, referrals
from jobhunt.core import config
from jobhunt.core.models import clean_company, normalize
from jobhunt.db import today
from jobhunt.outreach import messages

log = logging.getLogger("jobhunt")


def referral_summary(rows):
    lines = []
    for r in rows[:3]:
        tag = "★ NITR · " if str(r.get("NITR Alum")).lower() == "yes" else ""
        email = f" - {r['Email']}" if r.get("Email") else ""
        lines.append(f"{tag}{r.get('Name')} - {r.get('Profile URL')}{email}")
    return "\n".join(lines)


def _add_email(row, finder):
    if finder and not row.get("Email"):
        row["Email"], row["Email Confidence"] = finder.find(row["Company"], row["Name"])
    return row


def _lookup_company(company, job_title, job_url, finder):
    """Finds referral contacts at one company and returns rows for them."""
    rows = []
    for ref in referrals.find(company):
        rows.append(_add_email({
            "Date Found": today(),
            "Company": company,
            "Name": ref.name,
            "Headline": ref.headline,
            "NITR Alum": "Yes" if ref.nitr else "No",
            "Type": ref.kind,
            "Profile URL": ref.url,
            "For Job": job_title,
            "Job URL": job_url,
            "Message": messages.referral_note(ref, job_title, job_url),
            "Status": "New",
        }, finder))
    return emails.flag_collisions(rows)


def _email_finder(store):
    return emails.EmailFinder(store) if config.FIND_EMAILS else None


def _save_companies(store, finder):
    if finder and finder.new_rows:
        store.prepend("companies", [{"Date Found": today(), **r} for r in finder.new_rows])
        finder.new_rows.clear()


def attach_referrals(store, jobs, dry_run):
    """Looks up referral contacts for the best companies; reuses cached ones. Returns new referral rows."""
    cache = store.cached_referrals()
    finder = None if dry_run else _email_finder(store)
    by_company = {}
    for j in jobs:
        if j.match.score >= config.REFERRAL_MIN_SCORE:
            by_company.setdefault(normalize(clean_company(j.company)), []).append(j)
    budget = config.MAX_REFERRAL_COMPANIES
    new_rows = []
    # companies with the best job first
    for key, cjobs in sorted(by_company.items(), key=lambda kv: -max(j.match.score for j in kv[1])):
        best = max(cjobs, key=lambda j: j.match.score)
        if key not in cache:
            if budget <= 0 or dry_run:
                continue
            budget -= 1
            cache[key] = _lookup_company(best.company, best.title, best.url, finder)
            new_rows += cache[key]
        for j in cjobs:
            j.referrals = cache[key]
    if not dry_run:
        _save_companies(store, finder)
    return new_rows


def backfill(store, max_companies=None):
    """For jobs already in the database: find contacts for top companies that have none,
    add emails to every contact missing one, and refresh the Jobs 'Referrals' column."""
    max_companies = config.MAX_REFERRAL_COMPANIES if max_companies is None else max_companies
    finder = _email_finder(store)
    refs = store.records("referrals")
    jobs = store.records("jobs")
    have = {normalize(clean_company(r["Company"])) for r in refs}

    best_by_company = {}
    for j in jobs:
        score = int(j["Match Score"]) if str(j.get("Match Score")).isdigit() else 0
        key = normalize(clean_company(j["Company"]))
        if score >= config.REFERRAL_MIN_SCORE and key not in have:
            if key not in best_by_company or score > best_by_company[key][0]:
                best_by_company[key] = (score, j)
    todo = sorted(best_by_company.values(), key=lambda x: -x[0])[:max_companies]
    added = 0
    for _, j in todo:
        rows = _lookup_company(j["Company"], j["Job Title"], j["Apply URL"], finder)
        refs = rows + refs
        added += len(rows)

    filled = 0
    for r in refs:
        if not r.get("Email") and finder:
            _add_email(r, finder)
            filled += bool(r.get("Email"))
    emails.flag_collisions(refs)
    store.rewrite("referrals", refs)
    _save_companies(store, finder)

    by_company = {}
    for r in refs:
        by_company.setdefault(normalize(clean_company(r["Company"])), []).append(r)
    for v in by_company.values():
        v.sort(key=lambda r: r.get("NITR Alum") != "Yes")
    for j in jobs:
        j["Referrals"] = referral_summary(by_company.get(normalize(clean_company(j["Company"])), []))
    store.rewrite("jobs", jobs)
    log.info("Backfill: %d new contacts from %d companies, %d emails added", added, len(todo), filled)
    return {"contacts_added": added, "emails_added": filled}
