"""Find people to ask for a referral: NIT Rourkela alumni at the company first, then other employees."""
import logging
import re

from jobhunt.core.models import Referral, clean_company, normalize
from jobhunt.matching import profile
from jobhunt.sources import firecrawl

log = logging.getLogger(__name__)

_ALUM = [re.compile(p, re.I) for p in profile.ALMA_MATER_PATTERNS]
_RECRUITER = re.compile(r"recruit|talent\s*acquisition|\bhr\b|human\s*resource|hiring", re.I)
_STUDENT = re.compile(r"\bintern\b|\binternship\b|\bstudent\b|\bundergrad|\baspiring\b|'\s*(2[6-9])\b|\b20(2[6-9])\b", re.I)
_SKIP_COMPANIES = re.compile(r"confidential|stealth|hiring|recruit|staffing|consult(ing|ants)|jobs?\b|careers?\b", re.I)


def _profile_url(url):
    m = re.search(r"linkedin\.com/in/([^/?#]+)", url or "")
    return f"https://www.linkedin.com/in/{m.group(1)}" if m else ""


def _parse(res, company):
    url = _profile_url(res.get("url"))
    if not url:
        return None
    title = re.sub(r"\s*[|\-–]\s*LinkedIn\s*$", "", res.get("title") or "")
    name, _, headline = title.partition(" - ")
    desc = res.get("description") or ""
    blob = f"{title} {desc}"
    comp = normalize(clean_company(company))
    nblob = normalize(blob)
    if not comp or comp not in nblob:
        return None
    if _STUDENT.search(headline or title):
        return None
    exp = re.search(r"Experience:\s*([^·|\n]+)", desc)
    nhead = normalize(headline)
    if exp:
        # Firecrawl snippets carry LinkedIn's "Experience: <current company>" field - most reliable.
        current = comp in normalize(exp.group(1))
    elif comp in nhead:
        # In the headline, and not only as "ex-Company" / "former".
        current = any(
            not re.search(r"\b(ex|former|formerly|previously|prev)\b", nhead[max(0, m.start() - 14): m.start()])
            for m in re.finditer(re.escape(comp), nhead)
        )
    else:
        # Headline names some other employer ("SWE at Google") -> not a current employee.
        current = not re.search(r"(\bat\b|@)\s*\w", headline or "")
    return Referral(
        company=company,
        name=name.strip(),
        headline=(headline or desc[:120]).strip(),
        url=url,
        nitr=any(rx.search(blob) for rx in _ALUM),
        current=current,
        kind="Recruiter" if _RECRUITER.search(headline) else "Engineer",
    )


def find(company, max_people=5):
    company_q = clean_company(company)
    if not company_q or _SKIP_COMPANIES.search(company_q) or not firecrawl.available():
        return []
    people = {}

    def add(results, require_alum=False):
        for res in results:
            p = _parse(res, company)
            if p and p.current and p.url not in people and (p.nitr or not require_alum):
                people[p.url] = p

    add(firecrawl.search(f'site:linkedin.com/in "NIT Rourkela" "{company_q}"', limit=10), require_alum=True)
    if sum(p.nitr for p in people.values()) < 2:
        add(firecrawl.search(f'site:linkedin.com/in "{company_q}" software engineer India', limit=10))
    if len(people) < 3:
        add(firecrawl.search(f'site:linkedin.com/in "{company_q}" "talent acquisition" India', limit=5))

    ranked = sorted(people.values(), key=lambda p: (not p.nitr, p.kind == "Recruiter"))
    log.info("Referrals for %s: %d (%d NITR)", company_q, len(ranked), sum(p.nitr for p in ranked))
    return ranked[:max_people]
