"""Dashboard over the database. `create_app()` builds it; see server.py (local) and wsgi.py (hosted)."""
import hmac

from flask import Flask, Response, request

from jobhunt.core import config
from jobhunt.core.log_setup import MemoryLog
from jobhunt.db import Store
from jobhunt.web.data import DashboardData
from jobhunt.web.routes import bp
from jobhunt.web.runs import RunManager


def create_app(store=None, password=None):
    """`store` and `password` default to the real database and DASHBOARD_PASSWORD; tests pass their own."""
    password = config.DASHBOARD_PASSWORD if password is None else password
    app = Flask(__name__)
    data = DashboardData(store or Store())
    app.extensions["data"] = data
    app.extensions["runs"] = RunManager(MemoryLog().attach(), on_finish=data.clear)

    @app.before_request
    def require_password():
        """HTTP Basic auth (any username) when a password is set."""
        if not password or request.endpoint == "dashboard.healthz":
            return None
        auth = request.authorization
        if auth and hmac.compare_digest((auth.password or "").encode(), password.encode()):
            return None
        return Response("Password required", 401, {"WWW-Authenticate": 'Basic realm="Job Hunt Engine"'})

    app.register_blueprint(bp)
    return app
