"""The job hunt itself. `run` and `backfill` are the entry points for the CLI, the dashboard and any future task queue."""
from jobhunt.db import Store
from jobhunt.pipeline.jobs import run_jobs
from jobhunt.pipeline.posts import run_posts
from jobhunt.pipeline.referrals import backfill

__all__ = ["backfill", "run", "run_jobs", "run_posts"]


def run(what=("jobs", "posts"), dry_run=False):
    store = Store()
    summary = {}
    if "jobs" in what:
        summary.update(run_jobs(store, dry_run))
    if "posts" in what:
        summary.update(run_posts(store, dry_run))
    return summary
