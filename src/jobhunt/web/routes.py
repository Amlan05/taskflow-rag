"""Dashboard page and its JSON API."""
from flask import Blueprint, current_app, jsonify, render_template, request

from jobhunt.core import config
from jobhunt.db import STATUSES
from jobhunt.matching import top_companies
from jobhunt.outreach import reminders

bp = Blueprint("dashboard", __name__)


def _data():
    return current_app.extensions["data"]


def _runs():
    return current_app.extensions["runs"]


@bp.get("/")
def index():
    return render_template("index.html")


@bp.get("/healthz")
def healthz():
    """For the hosting platform's health check: no password, no data."""
    return jsonify(ok=True)


@bp.get("/api/meta")
def meta():
    return jsonify(notify_to=config.NOTIFY_EMAIL_TO, reminder_hour=config.REMINDER_HOUR,
                   tiers=top_companies.TIER_ORDER, statuses=STATUSES,
                   min_score=config.MIN_MATCH_SCORE)


@bp.get("/api/data/<kind>")
def data(kind):
    if kind not in ("jobs", "posts", "referrals", "notes"):
        return jsonify(error="unknown tab"), 404
    try:
        return jsonify(_data().rows(kind, refresh=request.args.get("refresh") == "1"))
    except Exception as e:
        current_app.logger.exception("Could not read %s", kind)
        return jsonify(error=str(e)), 500


@bp.post("/api/status")
def set_status():
    body = request.get_json(force=True)
    kind, key, status = body.get("kind"), body.get("key"), body.get("status")
    if kind not in ("jobs", "posts", "referrals") or status not in STATUSES or not key:
        return jsonify(error="bad request"), 400
    return jsonify(ok=_data().set_field(kind, key, "Status", status))


@bp.post("/api/done")
def set_done():
    body = request.get_json(force=True)
    kind, key, done = body.get("kind"), body.get("key"), bool(body.get("done"))
    if kind not in ("jobs", "posts", "referrals", "notes") or not key:
        return jsonify(error="bad request"), 400
    return jsonify(ok=_data().set_field(kind, key, "Done", done))


@bp.post("/api/remind")
def remind():
    """Bell on a job: email it to NOTIFY_EMAIL_TO right now, and log it in the notes table as Sent."""
    b = request.get_json(force=True)
    company, title, link, found = (str(b.get(k) or "").strip() for k in ("company", "title", "link", "found"))
    if not link.lower().startswith(("http://", "https://")):
        return jsonify(error="This job has no link"), 400
    now = reminders.now_ist()
    row = reminders.new_note(company, link, now.date().isoformat(), title, True)
    try:
        reminders.send_email(*reminders._email(row, now.date(), found))
    except Exception as e:
        return jsonify(error=f"Email failed: {e}"), 500
    row.update({"Reminder": "Sent", "Sent At": now.strftime("%Y-%m-%d %H:%M IST")})
    try:
        _data().add_note(row)
    except Exception as e:  # the email went out; only the log failed
        current_app.logger.warning("Could not log sent email: %s", e)
    return jsonify(ok=True, note=row, to=config.NOTIFY_EMAIL_TO)


@bp.post("/api/notify")
def set_notify():
    b = request.get_json(force=True)
    key, on = b.get("key"), bool(b.get("notify"))
    if not key:
        return jsonify(error="bad request"), 400
    ok = _data().set_field("notes", key, "Notify", on) and _data().set_field(
        "notes", key, "Reminder", "Pending" if on else "Off")
    return jsonify(ok=ok)


@bp.post("/api/test-email")
def test_email():
    try:
        reminders.send_test()
        return jsonify(ok=True, to=config.NOTIFY_EMAIL_TO)
    except Exception as e:
        return jsonify(error=str(e)), 500


@bp.post("/api/run")
def start_run():
    what = request.get_json(force=True).get("what") or ["jobs", "posts"]
    what = tuple(w for w in what if w in ("jobs", "posts"))
    if not _runs().start(what):
        return jsonify(error="already running"), 409
    return jsonify(ok=True)


@bp.get("/api/run")
def run_status():
    return jsonify(**_runs().status())
