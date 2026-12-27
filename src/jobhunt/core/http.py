import logging
import random
import time
from http.cookiejar import DefaultCookiePolicy

import requests

from jobhunt.core import config

log = logging.getLogger(__name__)

session = requests.Session()
session.headers.update({"User-Agent": config.USER_AGENT, "Accept-Language": "en-US,en;q=0.9"})
# LinkedIn rate-limits per cookie: with the cookies from earlier requests, ~90% of job-detail calls
# come back 429; with none, most succeed. So never store cookies.
session.cookies.set_policy(DefaultCookiePolicy(allowed_domains=[]))


def get(url, retries=4, pause=(1.0, 2.5), deadline=None, **kwargs):
    """GET with polite random delay and backoff on 429/5xx. Returns Response or None.
    `deadline` (time.time() value): give up instead of starting another attempt after it."""
    kwargs.setdefault("timeout", 25)
    for attempt in range(retries):
        if deadline is not None and time.time() > deadline:
            return None
        time.sleep(random.uniform(*pause))
        try:
            r = session.get(url, **kwargs)
        except requests.RequestException as e:
            log.debug("GET %s failed: %s", url, e)
            continue
        if r.status_code == 200:
            return r
        if r.status_code in (429, 500, 502, 503, 504, 999):
            # LinkedIn's guest API throws sporadic 429s; a short pause is usually enough.
            wait = 2 + 3 * attempt + random.uniform(0, 2)
            log.debug("GET %s -> %s, backing off %.0fs", url, r.status_code, wait)
            time.sleep(wait)
            continue
        log.debug("GET %s -> %s", url, r.status_code)
        return None
    return None
