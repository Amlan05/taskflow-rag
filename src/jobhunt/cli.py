"""Run the job hunt once.

    python run.py                   # jobs + hiring posts -> database (data/jobhunt.db)
    python run.py --only jobs       # just job listings (+ referrals)
    python run.py --only posts      # just LinkedIn hiring posts with emails
    python run.py --dry-run         # fetch and score, print top results, write nothing
    python run.py --backfill        # add referral contacts + emails to jobs already saved
    python run.py --send-reminders  # email notes due today (the 8 PM scheduled task runs this)
    python run.py --test-email      # send a test email to NOTIFY_EMAIL_TO

After `pip install -e .` the same command is available as `jobhunt`.
"""
import argparse
import logging

from jobhunt.core.log_setup import setup_cli_logging
from jobhunt.db import Store
from jobhunt.outreach import reminders
from jobhunt.pipeline import backfill, run


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--only", choices=["jobs", "posts"])
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--backfill", action="store_true")
    ap.add_argument("--companies", type=int, help="with --backfill: how many companies to look up")
    ap.add_argument("--send-reminders", action="store_true")
    ap.add_argument("--test-email", action="store_true")
    args = ap.parse_args(argv)
    setup_cli_logging()

    if args.test_email:
        reminders.send_test()
        logging.info("Test email sent")
    elif args.send_reminders:
        logging.info("Reminders sent: %d", reminders.send_due(Store()))
    elif args.backfill:
        logging.info("Summary: %s", backfill(Store(), args.companies))
    else:
        what = (args.only,) if args.only else ("jobs", "posts")
        logging.info("Summary: %s", run(what, dry_run=args.dry_run))
