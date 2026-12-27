"""SQLite as the database: one table per kind (jobs, referrals, posts, companies, notes), plus dedup lookups.

The file lives at DATABASE_PATH (default data/jobhunt.db). Rows come back as dicts keyed by the same
column names the Google Sheet used, newest first, so the pipeline and dashboard work unchanged.
"""
import logging
import sqlite3
import threading
from contextlib import contextmanager
from datetime import date, datetime, timedelta

from jobhunt.core import config
from jobhunt.core.models import clean_company, normalize

log = logging.getLogger(__name__)

JOBS_HEADERS = [
    "Done", "Date Found", "Company", "Top Company", "Job Title", "Location", "Match Score", "Priority", "Status", "Apply URL",
    "Source", "Posted Date", "Experience", "Seniority", "Applicants", "CTC/Salary", "Resume To Use",
    "Why Match", "Skill Gaps", "Referrals", "Job ID", "Dedup Key", "Notes",
]
REFERRAL_HEADERS = [
    "Done", "Date Found", "Company", "Name", "Headline", "NITR Alum", "Type", "Profile URL", "Email", "Email Confidence",
    "For Job", "Job URL", "Message", "Status",
]
NOTES_HEADERS = [
    "Done", "Created", "Company", "Job Link", "Apply On", "Note", "Notify", "Reminder", "Sent At", "Note ID",
]
COMPANY_HEADERS = ["Date Found", "Company", "Domain", "Email Pattern", "Pattern Source"]
POST_HEADERS = [
    "Done", "Date Found", "Match Score", "Priority", "Role", "Poster Type", "Company", "Contact", "Emails", "Author",
    "Author Headline", "Post URL",
    "Experience", "Matched Skills", "Posted", "Source", "Email Subject", "Status", "Post Text", "Post Key",
]

# kind -> (table, columns, key column(s))
TABLES = {
    "jobs": ("jobs", JOBS_HEADERS, ("Job ID",)),
    "referrals": ("referrals", REFERRAL_HEADERS, ("Profile URL", "Company")),
    "posts": ("posts", POST_HEADERS, ("Post Key",)),
    "companies": ("companies", COMPANY_HEADERS, ("Company",)),
    "notes": ("notes", NOTES_HEADERS, ("Note ID",)),
}
BOOL_COLUMNS = ("Done", "Notify")
INT_COLUMNS = ("Match Score",)
# Indexes for the lookups the engine and dashboard make.
INDEXES = {
    "jobs": ["Job ID", "Date Found", "Apply URL"],
    "referrals": ["Company", "Profile URL"],
    "posts": ["Post Key", "Date Found"],
    "companies": ["Company"],
    "notes": ["Note ID", "Job Link"],
}

STATUSES = ["New", "Applied", "Referral Asked", "Emailed", "Interviewing", "Offer", "Rejected", "Not Interested"]


def today():
    return date.today().isoformat()


def _parse_date(s):
    try:
        return datetime.strptime(str(s or "")[:10], "%Y-%m-%d").date()
    except ValueError:
        return None


def _recent(row, days):
    d = _parse_date(row.get("Date Found"))
    return d is not None and d >= date.today() - timedelta(days=days)


def _q(name):
    return '"' + name.replace('"', '""') + '"'


def _to_db(col, v):
    if col in BOOL_COLUMNS:
        return 1 if (v is True or str(v).strip().upper() == "TRUE") else 0
    if col in INT_COLUMNS:
        try:
            return int(float(v))
        except (TypeError, ValueError):
            return None
    return "" if v is None else str(v)


def _from_db(col, v):
    if col in BOOL_COLUMNS:
        return bool(v)
    if v is None:
        return ""
    return v


class Store:
    def __init__(self, path=None):
        self.path = path or config.DATABASE_PATH
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._write_lock = threading.RLock()
        with self._conn() as c:
            c.execute("PRAGMA journal_mode=WAL")  # the dashboard can read while a run writes
            for kind, (table, cols, _) in TABLES.items():
                defs = ", ".join(
                    f"{_q(h)} INTEGER NOT NULL DEFAULT 0" if h in BOOL_COLUMNS
                    else f"{_q(h)} INTEGER" if h in INT_COLUMNS
                    else f"{_q(h)} TEXT NOT NULL DEFAULT ''"
                    for h in cols
                )
                c.execute(f"CREATE TABLE IF NOT EXISTS {table} (_id INTEGER PRIMARY KEY AUTOINCREMENT, {defs})")
                have = {r[1] for r in c.execute(f"PRAGMA table_info({table})")}
                for h in cols:  # columns added to the code later
                    if h not in have:
                        c.execute(f"ALTER TABLE {table} ADD COLUMN {_q(h)} TEXT NOT NULL DEFAULT ''")
                for h in INDEXES.get(kind, []):
                    c.execute(f"CREATE INDEX IF NOT EXISTS {table}_{normalize(h).replace(' ', '_')} ON {table} ({_q(h)})")

    @contextmanager
    def _conn(self):
        c = sqlite3.connect(self.path, timeout=30)
        try:
            yield c
            c.commit()
        finally:
            c.close()

    # -- reads -----------------------------------------------------------------
    def records(self, kind):
        """All rows, newest first, as {column: value}."""
        table, cols, _ = TABLES[kind]
        with self._conn() as c:
            cur = c.execute(f"SELECT {', '.join(map(_q, cols))} FROM {table} ORDER BY _id DESC")
            return [{h: _from_db(h, v) for h, v in zip(cols, r)} for r in cur]

    def count(self, kind):
        with self._conn() as c:
            return c.execute(f"SELECT COUNT(*) FROM {TABLES[kind][0]}").fetchone()[0]

    def recent_job_keys(self, days=None):
        days = days or config.DEDUP_DAYS
        keys = set()
        for r in self.records("jobs"):
            if not _recent(r, days):
                continue
            if r.get("Job ID"):
                keys.add(str(r["Job ID"]))
            if r.get("Dedup Key"):
                keys.add(r["Dedup Key"])
            if r.get("Company") and r.get("Job Title"):
                keys.add(f"{normalize(clean_company(r['Company']))}|{normalize(r['Job Title'])}")
        return keys

    def recent_post_keys(self, days=None):
        days = days or config.DEDUP_DAYS
        keys = set()
        for r in self.records("posts"):
            if _recent(r, days):
                keys.add(r.get("Post Key"))
                keys.add(f"{r.get('Emails')}|{normalize(r.get('Role'))}")
        return keys

    def cached_referrals(self, days=None):
        """normalized company -> list of referral rows found within the cache window."""
        days = days or config.REFERRAL_CACHE_DAYS
        out = {}
        for r in self.records("referrals"):
            if _recent(r, days):
                out.setdefault(normalize(clean_company(r.get("Company"))), []).append(r)
        return out

    def company_cache(self, days=90):
        """normalized company -> {Domain, Email Pattern, Pattern Source} looked up within `days` (newest wins)."""
        return {
            normalize(clean_company(r.get("Company"))): r
            for r in reversed(self.records("companies"))
            if _recent(r, days)
        }

    # -- writes ----------------------------------------------------------------
    def _insert(self, c, kind, rows):
        """Inserts so that rows[0] ends up newest (shown first)."""
        table, cols, _ = TABLES[kind]
        sql = f"INSERT INTO {table} ({', '.join(map(_q, cols))}) VALUES ({', '.join('?' * len(cols))})"
        c.executemany(sql, [[_to_db(h, r.get(h, "")) for h in cols] for r in reversed(rows)])

    def prepend(self, kind, rows):
        """Adds rows as the newest, in the given order (first = top)."""
        if not rows:
            return
        with self._write_lock, self._conn() as c:
            self._insert(c, kind, rows)
        log.info("Wrote %d rows to '%s'", len(rows), kind)

    def rewrite(self, kind, rows):
        """Replaces all rows of `kind` with `rows` (first = newest)."""
        with self._write_lock, self._conn() as c:
            c.execute(f"DELETE FROM {TABLES[kind][0]}")
            self._insert(c, kind, rows)
        log.info("Rewrote '%s' with %d rows", kind, len(rows))

    def set_status(self, kind, key, status):
        return self.set_field(kind, key, "Status", status)

    def set_field(self, kind, key, column, value):
        """key = the key column value(s), joined with '||' for multi-column keys. True if a row changed."""
        table, cols, key_cols = TABLES[kind]
        if column not in cols:
            raise ValueError(f"unknown column {column!r} for {kind}")
        vals = str(key).split("||")
        if len(vals) != len(key_cols):
            return False
        where = " AND ".join(f"{_q(k)} = ?" for k in key_cols)
        with self._write_lock, self._conn() as c:
            cur = c.execute(f"UPDATE {table} SET {_q(column)} = ? WHERE {where}", [_to_db(column, value), *vals])
            return cur.rowcount > 0
