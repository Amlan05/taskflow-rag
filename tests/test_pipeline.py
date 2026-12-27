"""The whole jobs step with fake sources: dedupe, score, save, attach contacts."""
import pytest

from jobhunt.core.models import Job
from jobhunt.pipeline import jobs, referrals

JD = "Java Spring Boot microservices, Kafka, Redis, PostgreSQL, REST APIs, Docker. 1-3 years of experience. " * 5


def listing(i, title="Java Backend Developer", company="Acme", city="Pune"):
    return Job("Company site", f"gh:x:{i}", title, company, city, f"https://x.test/{i}", description=JD)


@pytest.fixture(autouse=True)
def fake_sources(monkeypatch):
    monkeypatch.setattr(jobs, "_collect_jobs", lambda seen: [
        listing(1), listing(2, city="Delhi"), listing(3, title="Senior Java Developer"), listing(4, company="Beta")])
    monkeypatch.setattr(referrals, "_email_finder", lambda store: None)
    monkeypatch.setattr(referrals, "_lookup_company", lambda company, title, url, finder: [
        {"Date Found": referrals.today(), "Company": company, "Name": "Asha", "NITR Alum": "Yes", "Profile URL": "https://l.test/a"}])


def test_run_saves_good_jobs_once(store):
    assert jobs.run_jobs(store) == {"jobs_added": 2, "referrals_added": 2}
    saved = {r["Company"]: r for r in store.records("jobs")}
    assert saved["Acme"]["Location"] == "Pune; Delhi"  # one row, both cities
    assert "Asha" in saved["Beta"]["Referrals"]
    assert jobs.run_jobs(store)["jobs_added"] == 0  # second run: all known


def test_dry_run_writes_nothing(store):
    jobs.run_jobs(store, dry_run=True)
    assert store.count("jobs") == store.count("referrals") == 0
