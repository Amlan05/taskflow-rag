"""Rows for the dashboard: read from the store, enriched with drafts and tiers, cached briefly."""
import time
from types import SimpleNamespace

from jobhunt.matching import top_companies
from jobhunt.outreach import messages

CACHE_SECONDS = 60


def _enrich(kind, rows):
    if kind == "posts":
        for r in rows:
            post = SimpleNamespace(role=r.get("Role", ""), author=r.get("Author", ""))
            r["Email Body"] = messages.email_body(post)
            r["DM Body"] = messages.post_dm(r.get("Role", ""), r.get("Author", ""), r.get("Company", ""))
    elif kind == "jobs":
        # Computed live so edits to matching/top_companies.py show up without touching saved rows.
        for r in rows:
            r["Top Company"] = top_companies.tier_for(r.get("Company", ""))
    elif kind == "referrals":
        for r in rows:
            r["Email Subject"], r["Email Body"] = messages.referral_email(
                r.get("Name", ""), r.get("Company", ""), r.get("For Job", ""), r.get("Job URL", ""),
                r.get("NITR Alum") == "Yes")
    return rows


class DashboardData:
    def __init__(self, store):
        self.store = store
        self._cache = {}

    def rows(self, kind, refresh=False):
        hit = self._cache.get(kind)
        if hit and not refresh and time.time() - hit[0] < CACHE_SECONDS:
            return hit[1]
        rows = _enrich(kind, self.store.records(kind))
        self._cache[kind] = (time.time(), rows)
        return rows

    def set_field(self, kind, key, column, value):
        ok = self.store.set_field(kind, key, column, value)
        self._cache.pop(kind, None)
        return ok

    def add_note(self, row):
        self.store.prepend("notes", [row])
        self._cache.pop("notes", None)

    def clear(self):
        self._cache.clear()
