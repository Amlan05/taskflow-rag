"""Job reminders (bell on a job, stored in the Notes tab): email at REMINDER_HOUR IST on the chosen date.

Run by the Windows scheduled task 'JobHuntReminders' (python run.py --send-reminders) every day at 20:00.
Sent only on the chosen day: if the PC was off all that evening, the reminder is marked Missed, not sent late.
"""
import html
import logging
import smtplib
import uuid
from datetime import date, datetime, timedelta, timezone
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

from jobhunt.core import config

log = logging.getLogger(__name__)

IST = timezone(timedelta(hours=5, minutes=30))
_FORMATS = ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%d.%m.%Y", "%d %b %Y", "%d %B %Y", "%Y/%m/%d", "%d %b", "%d %B")


def now_ist():
    return datetime.now(IST)


def parse_day(value):
    """Sheet date -> date. Handles serial numbers (dates typed in Sheets) and common text formats (dd/mm first)."""
    if isinstance(value, (int, float)) and not isinstance(value, bool) and value > 0:
        return date(1899, 12, 30) + timedelta(days=int(value))
    text = str(value or "").strip()
    for fmt in _FORMATS:
        try:
            d = datetime.strptime(text, fmt).date()
            return d.replace(year=now_ist().year) if "%Y" not in fmt else d
        except ValueError:
            continue
    return None


def new_note(company, link, apply_on, note, notify):
    return {
        "Done": False,
        "Created": now_ist().strftime("%Y-%m-%d %H:%M"),
        "Company": company.strip(),
        "Job Link": link.strip(),
        "Apply On": apply_on,
        "Note": note.strip(),
        "Notify": bool(notify),
        "Reminder": "Pending" if notify else "Off",
        "Sent At": "",
        "Note ID": uuid.uuid4().hex[:10],
    }


def _truthy(v):
    return v is True or str(v).strip().upper() == "TRUE"


def due_notes(store, now=None):
    """Returns [(note_id, row_dict, apply_day)] that should be emailed now."""
    now = now or now_ist()
    due = []
    for row in store.records("notes"):
        i = row.get("Note ID")
        if not _truthy(row.get("Notify")) or str(row.get("Reminder")).startswith("Sent"):
            continue
        if _truthy(row.get("Done")):  # already applied - nothing to remind about
            continue
        day = parse_day(row.get("Apply On"))
        if day is None:
            continue
        if day < now.date():
            due.append((i, row, day))  # missed (PC was off all evening) - marked, not sent
        elif day == now.date() and now.hour >= config.REMINDER_HOUR:
            due.append((i, row, day))
    return due


def _found_dates(store):
    """Job link -> the job's 'Date Found'."""
    try:
        return {r["Apply URL"]: r["Date Found"] for r in store.records("jobs") if r.get("Apply URL")}
    except Exception as e:  # the email still goes out without it
        log.warning("Could not read job found dates: %s", e)
        return {}


def _pretty(d):
    day = parse_day(d)
    return day.strftime("%d %b %Y") if day else (str(d or "") or "-")


def _email(row, day, found=""):
    """One email per reminder. Subject: 'Company - 18 Nov 2026'."""
    company = str(row.get("Company") or "-")
    title = str(row.get("Note") or "-")
    link = str(row.get("Job Link") or "")
    found = _pretty(found or str(row.get("Created") or "")[:10])
    subject = f"{company} - {day.strftime('%d %b %Y')}"
    body_text = f"Company: {company}\nPost: {title}\nFound: {found}\nLink: {link or '-'}"
    link_html = f'<a href="{html.escape(link)}">{html.escape(link)}</a>' if link.startswith("http") else "-"
    body_html = (
        f"<div style='font-family:Segoe UI,Arial,sans-serif;font-size:14px'>"
        f"<p><b>Company:</b> {html.escape(company)}<br><b>Post:</b> {html.escape(title)}<br>"
        f"<b>Found:</b> {html.escape(found)}<br><b>Link:</b> {link_html}</p></div>"
    )
    return subject, body_text, body_html


def send_email(subject, body_text, body_html=None):
    if not (config.SMTP_USER and config.SMTP_APP_PASSWORD and config.NOTIFY_EMAIL_TO):
        raise RuntimeError("Set SMTP_USER, SMTP_APP_PASSWORD and NOTIFY_EMAIL_TO in .env")
    msg = MIMEMultipart("alternative")
    msg["Subject"], msg["From"], msg["To"] = subject, config.SMTP_USER, config.NOTIFY_EMAIL_TO
    msg.attach(MIMEText(body_text, "plain", "utf-8"))
    if body_html:
        msg.attach(MIMEText(body_html, "html", "utf-8"))
    with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=30) as smtp:
        smtp.login(config.SMTP_USER, config.SMTP_APP_PASSWORD)
        smtp.sendmail(config.SMTP_USER, config.NOTIFY_EMAILS, msg.as_string())


def send_due(store, now=None):
    """Emails each reminder due today (on or after REMINDER_HOUR), one email each, and marks it Sent.
    Reminders whose day has already passed are marked Missed instead of being sent late. Returns how many were sent."""
    now = now or now_ist()
    notes = due_notes(store, now)
    if not notes:
        log.info("No reminders due (%s IST)", now.strftime("%Y-%m-%d %H:%M"))
        return 0
    stamp = now.strftime("%Y-%m-%d %H:%M IST")
    sent = 0
    found = _found_dates(store) if any(day >= now.date() for _, _, day in notes) else {}
    for i, row, day in notes:
        if day < now.date():
            status = "Missed"
        else:
            send_email(*_email(row, day, found.get(row.get("Job Link"), "")))
            status, sent = "Sent", sent + 1
        store.set_field("notes", i, "Reminder", status)
        store.set_field("notes", i, "Sent At", stamp)
    log.info("Sent %d reminder email(s) to %s; %d missed", sent, config.NOTIFY_EMAIL_TO, len(notes) - sent)
    return sent


def send_test():
    now = now_ist()
    send_email(
        "Job Hunt Engine: reminder emails are working",
        f"This is a test from your Job Hunt Engine ({now.strftime('%d %b %Y %H:%M')} IST).\n\n"
        f"Reminders set with the bell on a job are emailed at {config.REMINDER_HOUR}:00 IST on their date.",
    )


