"""Storage. Everything else imports from here, so the backend can change without touching callers."""
from jobhunt.db.store import STATUSES, Store, today

__all__ = ["STATUSES", "Store", "today"]
