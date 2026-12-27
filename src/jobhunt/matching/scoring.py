"""Resume-to-job matching: title fit + skill overlap + experience fit + domain bonus."""
import re
from dataclasses import dataclass, field

from jobhunt.core import config
from jobhunt.matching import profile

_FLAGS = re.IGNORECASE
_SKILLS = {name: (w, [re.compile(p, _FLAGS) for p in pats]) for name, (w, pats) in profile.SKILLS.items()}
_TITLE_REJECT = [re.compile(p, _FLAGS) for p in profile.TITLE_REJECT]
_TITLE_POS = [(re.compile(p, _FLAGS), pts) for p, pts in profile.TITLE_POSITIVE]
_DOMAIN = [re.compile(p, _FLAGS) for p in profile.DOMAIN_PATTERNS]
_GAPS = {name: re.compile(p, _FLAGS) for name, p in profile.GAP_TECH.items()}

_NUM = r"(\d{1,2}(?:\.\d)?)"
_YEARS_RE = re.compile(
    _NUM + r"\s*(?:\+|plus)?\s*(?:(?:-|–|—|to)\s*" + _NUM + r"\s*)?\+?\s*(?:years?|yrs?)\b", _FLAGS
)
_EXP_CONTEXT = re.compile(r"experience|\bexp\b|exp\s*[:\-]|\byoe\b|work(ed|ing)?\b|relevant|hands[- ]on|minimum|at\s*least", _FLAGS)
# "Nice to have" wording. A bare "plus" is not one: "5 plus years" is a hard requirement.
_SOFT_CONTEXT = re.compile(
    r"prefer|nice\s*to\s*have|good\s*to\s*have|bonus|\b(?:a|an\s+added|as\s+a|is\s+a|be\s+a)\s+plus\b|desir", _FLAGS
)
# Reject when the job asks for this many more years than the candidate has (1.4 yrs -> 4+ is out).
MAX_EXPERIENCE_GAP = 2.5
# Without a description nothing is verified, so such a job can't rank as a High match.
NO_DESCRIPTION_CAP = 60
_FRESHER = re.compile(r"\bfreshers?\b|\b0\s*(?:-|–|to)\s*[12]\s*(?:years?|yrs?)", _FLAGS)

_JAVA_SKILLS = {"Java", "Spring Boot", "Kafka", "Netty", "Hibernate / JPA", "JUnit / Mockito", "Microservices"}
_PY_SKILLS = {"Python", "FastAPI", "Celery", "asyncio", "Pytest", "Pandas / NumPy"}


@dataclass
class Match:
    score: int
    priority: str
    matched: list = field(default_factory=list)
    gaps: list = field(default_factory=list)
    exp_text: str = "Not specified"
    exp_min: float | None = None
    resume: str = ""
    why: str = ""
    rejected: str = ""


def title_score(title):
    """Returns (points 0-35, reject_reason)."""
    for rx in _TITLE_REJECT:
        m = rx.search(title)
        if m:
            return 0, f"title: '{m.group(0)}'"
    return max((pts for rx, pts in _TITLE_POS if rx.search(title)), default=0), ""


def parse_experience(text, title_len=0):
    """Returns (min_years or None, human text). Ignores 'preferred' mentions and company-age numbers.
    Years inside the first `title_len` characters (the job title) count without needing context."""
    mins, labels = [], []
    for m in _YEARS_RE.finditer(text):
        lo = float(m.group(1))
        hi = float(m.group(2)) if m.group(2) else None
        if lo > 20 or (hi is not None and hi > 25):
            continue
        if m.start() >= title_len:
            window = text[max(0, m.start() - 70): m.end() + 50]
            # "Soft" wording only counts right next to the number, not anywhere in the sentence.
            before = re.split(r"[.;\n•●]", text[max(0, m.start() - 45): m.start()])[-1]  # same sentence only
            near = before + " | " + text[m.end(): m.end() + 22]
            if not _EXP_CONTEXT.search(window) or _SOFT_CONTEXT.search(near):
                continue
        mins.append(lo)
        labels.append(f"{m.group(1)}-{m.group(2)} years" if hi else f"{m.group(1)}+ years")
    if not mins:
        if _FRESHER.search(text):
            return 0.0, "0-2 years"
        return None, "Not specified"
    # The highest stated minimum is the binding requirement.
    i = max(range(len(mins)), key=lambda k: mins[k])
    return mins[i], labels[i]


def score(title, description="", seniority="", min_score=None):
    min_score = config.MIN_MATCH_SCORE if min_score is None else min_score
    years = config.CANDIDATE_YEARS
    text = f"{title}\n{description}"

    t_pts, reject = title_score(title)
    if reject:
        return Match(0, "Skip", rejected=reject)
    if re.search(r"director|executive", seniority or "", _FLAGS):
        return Match(0, "Skip", rejected=f"seniority: {seniority}")

    exp_min, exp_text = parse_experience(text, len(title))
    if exp_min is not None and exp_min - years > MAX_EXPERIENCE_GAP:
        return Match(0, "Skip", exp_text=exp_text, exp_min=exp_min, rejected=f"experience {exp_text}")

    matched, weight = [], 0
    for name, (w, rxs) in _SKILLS.items():
        if any(rx.search(text) for rx in rxs):
            matched.append(name)
            weight += w
    matched.sort(key=lambda n: -_SKILLS[n][0])

    has_desc = len(description) > 300
    # Skill overlap saturates at ~22 weight points with a full JD, less with a snippet.
    skill_pts = min(45, round(45 * weight / (22 if has_desc else 12)))

    if exp_min is None:
        exp_pts = 8 if has_desc else 10
    elif exp_min <= years + 0.7:
        exp_pts = 15
    elif exp_min <= years + 1.7:
        exp_pts = 7
    else:
        exp_pts = 0
    if re.search(r"entry|associate", seniority or "", _FLAGS):
        exp_pts = min(15, exp_pts + 3)

    domain_hits = sum(1 for rx in _DOMAIN if rx.search(text))
    domain_pts = min(5, domain_hits * 2)

    total = min(100, t_pts + skill_pts + exp_pts + domain_pts)
    # A good title with no tech overlap is usually a different stack (e.g. "Software Engineer - iOS").
    if has_desc and weight < 4:
        total = min(total, min_score - 1)

    if not description:
        total = min(total, NO_DESCRIPTION_CAP)

    java_w = sum(_SKILLS[n][0] for n in matched if n in _JAVA_SKILLS)
    py_w = sum(_SKILLS[n][0] for n in matched if n in _PY_SKILLS)
    resume = config.RESUME_PYTHON if py_w > java_w else config.RESUME_JAVA

    gaps = [name for name, rx in _GAPS.items() if rx.search(text)]
    priority = "High" if total >= 70 else "Medium" if total >= 55 else "Low"
    why_bits = [f"skills: {', '.join(matched[:8]) or 'title only'}", f"experience: {exp_text}"]
    if domain_hits:
        why_bits.append("trading/fintech domain")
    return Match(
        score=total,
        priority=priority,
        matched=matched,
        gaps=gaps,
        exp_text=exp_text,
        exp_min=exp_min,
        resume=resume,
        why="; ".join(why_bits),
    )
