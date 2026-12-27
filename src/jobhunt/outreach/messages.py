"""Ready-to-send outreach drafts. The wording about you comes from the CANDIDATE_* settings in .env."""
import re

from jobhunt.core import config
from jobhunt.matching import profile

NOTE_LIMIT = 300  # LinkedIn's limit for connection notes


def _first(name):
    return (name.split() or ["there"])[0]


def _signature():
    return f"{profile.NAME}\n{profile.PHONE} | {profile.EMAIL}\n{profile.LINKEDIN}"


def _alum():
    year = f" ('{config.CANDIDATE_GRAD_YEAR})" if config.CANDIDATE_GRAD_YEAR else ""
    return f"fellow {profile.COLLEGE} alum{year}"


def referral_note(ref, job_title, job_url):
    first, me, pitch = _first(ref.name), _first(profile.NAME), config.CANDIDATE_PITCH
    role = job_title or "an SDE role"
    if ref.nitr:
        msg = (f"Hi {first}, {_alum()} here! I'm a {pitch}. "
               f"Saw the {role} opening at {ref.company} - would you be open to referring me? "
               f"Happy to share my resume. Thanks!")
    elif ref.kind == "Recruiter":
        msg = (f"Hi {first}, I'm {me}, a {pitch}. I applied for the {role} role at {ref.company} "
               f"and would love to be considered. Could I share my resume with you?")
    else:
        msg = (f"Hi {first}, I'm {me}, a {pitch}. I'm interested in the {role} opening at "
               f"{ref.company} - would you be open to referring me? Happy to share my resume. Thanks!")
    if len(msg) > NOTE_LIMIT:
        msg = re.sub(r" \([\d.]+ yrs\)", "", msg.replace(" Happy to share my resume.", ""))
    return msg[:NOTE_LIMIT]


def email_subject(role):
    return f"Application: {role or 'Software Engineer'} - {profile.NAME} ({config.CANDIDATE_TAGLINE})"


def email_body(post):
    role = post.role or "the open role"
    return (
        f"Hi {_first(post.author)},\n\n"
        f"I came across your LinkedIn post about hiring for {role} and would like to apply.\n\n"
        f"{config.CANDIDATE_APPLICATION_INTRO}\n\n"
        f"My resume is attached. I'd be glad to talk at your convenience.\n\n"
        f"Thanks,\n{_signature()}"
    )


def referral_email(name, company, job_title, job_url, nitr):
    """Subject + body for emailing a referral contact directly."""
    role = job_title or "a software engineering role"
    alum = f"a {_alum()} and " if nitr else ""
    subject = f"Referral request: {role} at {company}"
    body = (
        f"Hi {_first(name)},\n\n"
        f"I'm {_first(profile.NAME)}, {alum}a {config.CANDIDATE_REFERRAL_INTRO}\n\n"
        f"I'm interested in the {role} opening at {company}:\n{job_url}\n\n"
        f"Would you be open to referring me? My resume is attached, and I'm happy to share anything else "
        f"that would help.\n\n"
        f"Thanks a lot,\n{_signature()}"
    )
    return subject, body


def post_dm(role, author, company=""):
    """Short LinkedIn DM / comment for a hiring post that has no email."""
    at = f" at {company}" if company else ""
    extra = f" {config.CANDIDATE_DM_EXTRA}" if config.CANDIDATE_DM_EXTRA else ""
    msg = (
        f"Hi {_first(author)}, saw your post about the {role or 'engineering'} role{at}. "
        f"I'm a {config.CANDIDATE_DM_PITCH}.{extra} Could I share my resume? Thanks!"
    )
    if extra and len(msg) > NOTE_LIMIT:
        msg = msg.replace(extra, "")
    return msg[:NOTE_LIMIT]
