"""LinkedIn hiring posts: collect -> classify the poster -> score -> save."""
import collections
import json
import logging
import unicodedata

from jobhunt.core import config
from jobhunt.core.models import normalize
from jobhunt.db import today
from jobhunt.matching import scoring
from jobhunt.outreach import messages
from jobhunt.sources import hiring_posts

log = logging.getLogger("jobhunt")


_GOOD_POSTERS = ("Hiring manager", "Founder", "Employee (referral)", "Company recruiter")


def run_posts(store, dry_run=False):
    seen = store.recent_post_keys()
    posts = hiring_posts.from_apify() + hiring_posts.from_firecrawl()
    rows, keys, skipped = [], set(), collections.Counter()
    audit = []  # every candidate and what happened to it -> logs/posts-latest.json, for tuning filters

    def skip(reason):
        skipped[reason] += 1
        audit[-1]["skipped"] = reason

    for p in posts:
        # LinkedIn 'bold' text (𝗝𝗮𝘃𝗮) -> plain ASCII so skill/role matching works
        p.text = unicodedata.normalize("NFKC", p.text or "")
        p.author_headline = unicodedata.normalize("NFKC", p.author_headline or "")
        if not p.url or p.key in seen or p.key in keys:
            continue
        p.emails = hiring_posts.extract_emails(p.text)
        kind, bonus, company = hiring_posts.classify_poster(p.author_headline, p.text, p.emails)
        p.role = hiring_posts.extract_role(p.text)
        p.match = scoring.score(p.role, p.text)
        audit.append({"source": p.source, "author": p.author, "headline": p.author_headline, "poster": kind,
                      "role": p.role, "match": p.match.score, "rejected": p.match.rejected, "emails": p.emails,
                      "url": p.url, "text": p.text[:400]})
        if kind.startswith("Agency") and not config.POSTS_INCLUDE_AGENCIES:
            skip("agency")
            continue
        if p.emails:
            if not hiring_posts.is_india_relevant(p.text):
                skip("not India")
                continue
        elif not kind.startswith(_GOOD_POSTERS):
            skip("no email and not posted by someone who hires")
            continue
        elif not hiring_posts.is_india_post(p.text, p.author_headline):
            # Hiring-manager searches are global; without an email the post must say it's in India.
            skip("no email and no India location")
            continue
        if p.match.score < config.MIN_MATCH_SCORE:
            skip("low match / too senior")
            continue
        alt_key = f"{', '.join(p.emails)}|{normalize(p.role)}"
        if alt_key in seen or alt_key in keys:
            continue
        keys.update({p.key, alt_key})
        total = max(0, min(100, p.match.score + bonus))
        rows.append({
            "Date Found": today(),
            "Match Score": total,
            "Priority": "High" if total >= 70 else "Medium" if total >= 55 else "Low",
            "Role": p.role,
            "Poster Type": kind,
            "Company": company,
            "Contact": hiring_posts.contact_for(p.text, p.emails),
            "Emails": ", ".join(p.emails),
            "Author": p.author,
            "Author Headline": p.author_headline,
            "Post URL": p.url,
            "Experience": p.match.exp_text,
            "Matched Skills": ", ".join(p.match.matched[:10]),
            "Posted": p.posted,
            "Source": p.source,
            "Email Subject": messages.email_subject(p.role) if p.emails else "",
            "Status": "New",
            "Post Text": p.text[:3000],
            "Post Key": p.key,
        })
    rows.sort(key=lambda r: -r["Match Score"])
    config.LOGS_DIR.mkdir(parents=True, exist_ok=True)
    with open(config.LOGS_DIR / "posts-latest.json", "w", encoding="utf-8") as f:
        json.dump(audit, f, ensure_ascii=False, indent=1)
    if dry_run:
        for r in rows:
            log.info("  %3s  %-34.34s  %-26.26s  %-18.18s  %s", r["Match Score"], r["Role"], r["Poster Type"],
                     r["Company"], r["Contact"][:40])
    else:
        store.prepend("posts", rows)
    log.info("Hiring posts: %d candidates -> %d added (skipped: %s)", len(posts), len(rows), dict(skipped))
    return {"posts_added": len(rows)}
