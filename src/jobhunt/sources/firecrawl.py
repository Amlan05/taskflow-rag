"""Thin Firecrawl client: web search (Google-like, supports site: and tbs time filters)."""
import logging
import re
import threading
import time

import requests

from jobhunt.core import config

log = logging.getLogger(__name__)

BASE = "https://api.firecrawl.dev/v2"  # v1 was shut down in Dec 2026
MIN_INTERVAL = 6.5  # free plan allows ~10 searches/minute
_credits_cache = {}
_lock = threading.Lock()
_last_call = [0.0]
_conn_failures = [0]  # in a row; Firecrawl is skipped for the rest of the run after 4


def _throttle():
    with _lock:
        wait = _last_call[0] + MIN_INTERVAL - time.time()
        if wait > 0:
            time.sleep(wait)
        _last_call[0] = time.time()


def _headers():
    return {"Authorization": f"Bearer {config.FIRECRAWL_API_KEY}"}


def remaining_credits():
    if not config.FIRECRAWL_API_KEY:
        return 0
    if "value" not in _credits_cache:
        try:
            r = requests.get(f"{BASE}/team/credit-usage", headers=_headers(), timeout=20)
            _credits_cache["value"] = r.json()["data"]["remainingCredits"]
        except Exception as e:  # unknown -> assume OK, the search call will fail loudly if not
            log.warning("Firecrawl credit check failed: %s", e)
            _credits_cache["value"] = 10**6
    return _credits_cache["value"]


def available():
    ok = remaining_credits() >= config.FIRECRAWL_MIN_CREDITS
    if not ok:
        log.warning("Firecrawl credits below %d - skipping Firecrawl searches", config.FIRECRAWL_MIN_CREDITS)
    return ok


def tbs_for(seconds):
    if seconds <= 3600:
        return "qdr:h"
    if seconds <= 86400:
        return "qdr:d"
    if seconds <= 7 * 86400:
        return "qdr:w"
    return "qdr:m"


def search(query, limit=10, tbs=None):
    """Returns list of {url, title, description}."""
    if not config.FIRECRAWL_API_KEY or _conn_failures[0] >= 4:
        return []
    body = {"query": query, "limit": limit}
    if tbs:
        body["tbs"] = tbs
    for attempt in range(3):
        _throttle()
        try:
            r = requests.post(f"{BASE}/search", headers=_headers(), json=body, timeout=45)
            data = r.json()
            _conn_failures[0] = 0
        except Exception as e:
            log.warning("Firecrawl search failed (%s): %s", query, e)
            _conn_failures[0] += 1
            if _conn_failures[0] >= 4:
                log.warning("Firecrawl unreachable - skipping it for the rest of this run")
                return []
            time.sleep(5)
            continue
        err = str(data.get("error", ""))
        if not data.get("success") and "rate limit" in err.lower():
            m = re.search(r"retry after (\d+)s", err)
            wait = int(m.group(1)) + 2 if m else 30
            log.info("Firecrawl rate limit, waiting %ds", wait)
            time.sleep(wait)
            continue
        break
    else:
        return []
    if not data.get("success"):
        log.warning("Firecrawl search error (%s): %s", query, str(data)[:200])
        return []
    if "value" in _credits_cache:
        _credits_cache["value"] -= data.get("creditsUsed") or max(1, limit // 5)
    results = data.get("data") or {}
    return results.get("web", []) if isinstance(results, dict) else results
