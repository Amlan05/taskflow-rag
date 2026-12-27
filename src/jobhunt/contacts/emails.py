"""Work-email finder: company -> domain -> most common email format -> person's likely address.

Apollo's free plan doesn't expose person emails, so addresses are built from the company's
published email format (LeadIQ / RocketReach / NeverBounce pages found via Firecrawl).
They are *likely*, not verified.
"""
import logging
import re
import unicodedata
from collections import Counter

import requests

from jobhunt.core import config
from jobhunt.core.models import clean_company, normalize
from jobhunt.sources import firecrawl

log = logging.getLogger(__name__)

# pattern name -> builder(first, last)
PATTERNS = {
    "first.last": lambda f, l: f"{f}.{l}",
    "firstlast": lambda f, l: f"{f}{l}",
    "flast": lambda f, l: f"{f[0]}{l}",
    "f.last": lambda f, l: f"{f[0]}.{l}",
    "first_last": lambda f, l: f"{f}_{l}",
    "first-last": lambda f, l: f"{f}-{l}",
    "firstl": lambda f, l: f"{f}{l[0]}",
    "first.l": lambda f, l: f"{f}.{l[0]}",
    "last.first": lambda f, l: f"{l}.{f}",
    "lastf": lambda f, l: f"{l}{f[0]}",
    "first": lambda f, l: f,
}
# Example names used on email-format sites.
_EXAMPLES = [("john", "doe"), ("jane", "doe"), ("john", "smith"), ("jane", "smith")]
_TEXT_HINTS = [
    (re.compile(r"\bfirst\s*\.\s*last\b|\{first\}\.\{last\}", re.I), "first.last"),
    (re.compile(r"\[first_initial\]\[last\]|\bfirst[_ ]initial\s*\+?\s*last\b|\bflast\b", re.I), "flast"),
    (re.compile(r"\bfirst_last\b|\{first\}_\{last\}", re.I), "first_last"),
    (re.compile(r"\[first\]\[last\]|\bfirstlast\b", re.I), "firstlast"),
    (re.compile(r"\[first\]\[last_initial\]", re.I), "firstl"),
]
_SKIP_DOMAINS = re.compile(r"linkedin|wikipedia|glassdoor|naukri|indeed|ambitionbox|facebook|crunchbase|zoominfo", re.I)


def _ascii(s):
    return unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()


def split_name(name):
    """'Asha Rani Verma' -> ('asha', 'verma'). Returns (first, last) or (first, '')."""
    name = re.sub(r"\(.*?\)|,.*$|\b(dr|mr|ms|mrs)\.?\s", " ", _ascii(name))
    parts = [re.sub(r"[^a-z]", "", p) for p in name.split()]
    parts = [p for p in parts if p]
    if not parts:
        return "", ""
    if len(parts) == 1:
        return parts[0], ""
    return parts[0], parts[-1]


def _compact(s):
    return re.sub(r"[^a-z0-9]", "", (s or "").lower())


def _same_company(query, hit):
    """Clearbit's suggest is fuzzy ('73 Systems' -> 'Systems Development Group'); demand a real match."""
    q, name = normalize(query), normalize(hit.get("name"))
    if q == name or name.startswith(q) or q.startswith(name):
        return True
    first = _compact(q.split()[0]) if q else ""
    dom = _compact(hit["domain"].split(".")[0])
    return dom == _compact(q) or (len(first) >= 4 and dom.startswith(first))


def company_domain(company):
    """Clearbit's free autocomplete, canonicalised through Apollo org enrich when a key is set."""
    q = clean_company(company)
    domain = ""
    try:
        r = requests.get("https://autocomplete.clearbit.com/v1/companies/suggest", params={"query": q}, timeout=15)
        for h in r.json():
            if h.get("domain") and not _SKIP_DOMAINS.search(h["domain"]) and _same_company(q, h):
                domain = h["domain"]
                break
    except Exception as e:
        log.debug("clearbit failed for %s: %s", q, e)
    if domain and config.APOLLO_API_KEY:
        try:
            r = requests.get(
                "https://api.apollo.io/api/v1/organizations/enrich",
                headers={"x-api-key": config.APOLLO_API_KEY, "Cache-Control": "no-cache"},
                params={"domain": domain},
                timeout=20,
            )
            org = (r.json() or {}).get("organization") or {}
            domain = org.get("primary_domain") or domain
        except Exception as e:
            log.debug("apollo enrich failed for %s: %s", domain, e)
    return domain.lower()


def email_format(domain, company=""):
    """Returns (pattern, domain, source). Domain may be corrected by the examples found."""
    if not (domain or company) or not firecrawl.available():
        return "", domain, ""
    # Without a known domain, search by name and learn the domain from the example addresses.
    query = f'"{domain}" email format' if domain else f'"{clean_company(company)}" email format'
    results = firecrawl.search(query, limit=5)
    votes, domains, sources = Counter(), Counter(), []
    base = domain.split(".")[0] if domain else _compact(clean_company(company))
    for res in results:
        text = f"{res.get('title', '')}\n{res.get('description', '')}"
        hit = False
        for local, dom in re.findall(r"([A-Za-z][A-Za-z._-]{1,40})@([A-Za-z0-9.-]+\.[a-z]{2,})", text):
            dom = dom.lower()
            if not base or base not in _compact(dom.split(".")[0]) and base not in dom:
                continue
            local = local.lower()
            for f, l in _EXAMPLES:
                for name, build in PATTERNS.items():
                    if build(f, l) == local:
                        votes[name] += 2
                        domains[dom] += 1
                        hit = True
        for rx, name in _TEXT_HINTS:
            if rx.search(text):
                votes[name] += 1
                hit = True
        if hit:
            sources.append(re.sub(r"^https?://(www\.)?", "", res.get("url", "")).split("/")[0])
    if not votes:
        return "", domain, ""
    best_domain = domains.most_common(1)[0][0] if domains else domain
    if not best_domain:
        return "", "", ""
    return votes.most_common(1)[0][0], best_domain, ", ".join(dict.fromkeys(sources))


def flag_collisions(rows):
    """Two people at one company mapping to the same address (e.g. apanda@) -> real ones differ; mark as guesses."""
    counts = Counter(r.get("Email") for r in rows if r.get("Email"))
    for r in rows:
        if r.get("Email") and counts[r["Email"]] > 1:
            r["Email Confidence"] = "Guess (two people share this name pattern)"
    return rows


def build_email(name, pattern, domain):
    first, last = split_name(name)
    if not first or not domain or pattern not in PATTERNS:
        return ""
    if not last or len(last) < 2:
        if pattern != "first":
            return ""
    return f"{PATTERNS[pattern](first, last or first)}@{domain}"


class EmailFinder:
    """Caches company -> (domain, pattern) in the companies table."""

    def __init__(self, store):
        self.store = store
        self.cache = store.company_cache()
        self.new_rows = []

    def company_info(self, company):
        key = normalize(clean_company(company))
        if key in self.cache:
            return self.cache[key]
        domain = company_domain(company)
        pattern, domain, source = email_format(domain, company)
        info = {
            "Company": company,
            "Domain": domain,
            "Email Pattern": pattern or ("first.last" if domain else ""),
            "Pattern Source": source or ("default guess" if domain else ""),
        }
        log.info("Email format for %s: %s@%s (%s)", company, info["Email Pattern"], domain, info["Pattern Source"])
        self.cache[key] = info
        self.new_rows.append(info)
        return info

    def find(self, company, name):
        """Returns (email, confidence)."""
        info = self.company_info(company)
        email = build_email(name, info.get("Email Pattern"), info.get("Domain"))
        if not email:
            return "", ""
        likely = info.get("Pattern Source") not in ("", "default guess")
        return email, ("Likely (format: " + info["Pattern Source"] + ")") if likely else "Guess (format unknown)"
