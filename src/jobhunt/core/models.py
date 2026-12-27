import re
from dataclasses import dataclass, field

_LEGAL = re.compile(
    r"\b(pvt\.?|private|ltd\.?|limited|llp|inc\.?|incorporated|corp\.?|corporation|co\.|gmbh|plc|india)\b", re.I
)


def normalize(s):
    return re.sub(r"[^a-z0-9]+", " ", (s or "").lower()).strip()


def clean_company(name):
    """'Acme Technologies Pvt. Ltd.' -> 'Acme Technologies' (for search queries and matching)."""
    return re.sub(r"\s+", " ", _LEGAL.sub(" ", name or "")).strip(" ,.-") or (name or "")


@dataclass
class Job:
    source: str
    job_id: str  # e.g. "li:4478879051", "az:5930115340"
    title: str
    company: str
    location: str
    url: str
    posted: str = ""
    description: str = ""
    seniority: str = ""
    applicants: str = ""
    salary: str = ""
    match: object = None
    referrals: list = field(default_factory=list)

    @property
    def dedup_key(self):
        """Same role at the same company is one job, whichever site lists it and however many cities it's in."""
        return f"{normalize(clean_company(self.company))}|{normalize(self.title)}"


@dataclass
class HiringPost:
    source: str
    url: str
    text: str
    author: str = ""
    author_headline: str = ""
    posted: str = ""
    emails: list = field(default_factory=list)
    role: str = ""
    match: object = None

    @property
    def key(self):
        m = re.search(r"activity[-:](\d+)", self.url)
        return f"post:{m.group(1)}" if m else f"post:{normalize(self.url)[-80:]}"


@dataclass
class Referral:
    company: str
    name: str
    headline: str
    url: str
    nitr: bool
    current: bool
    kind: str = "Engineer"  # Engineer | Recruiter
    job_title: str = ""
    job_url: str = ""
