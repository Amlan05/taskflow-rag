"""Entry point for a hosting server, which imports `jobhunt.web.wsgi:app`.

    gunicorn --workers 1 --threads 8 jobhunt.web.wsgi:app     # Linux; one worker, see runs.py

Refuses to start without DASHBOARD_PASSWORD: hosted means anyone on the internet can reach it.
"""
from jobhunt.core import config
from jobhunt.web import create_app

if not config.DASHBOARD_PASSWORD:
    raise RuntimeError("Set DASHBOARD_PASSWORD before hosting the dashboard.")

app = create_app()
