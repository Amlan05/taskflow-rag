from types import SimpleNamespace

from jobhunt.outreach import messages


def test_notes_fit_linkedins_limit():
    for nitr in (True, False):
        for kind in ("Engineer", "Recruiter"):
            ref = SimpleNamespace(name="Asha Verma", company="Acme " * 20, nitr=nitr, kind=kind)
            assert len(messages.referral_note(ref, "Software Engineer " * 10, "")) <= 300
    assert len(messages.post_dm("Engineer " * 40, "Asha", "Acme")) <= 300


def test_drafts_use_candidate_settings():
    subject, body = messages.referral_email("Asha Verma", "Acme", "SDE", "https://x.test/1", nitr=True)
    assert subject == "Referral request: SDE at Acme"
    assert body.startswith("Hi Asha,") and "I'm Test, a fellow" in body and "test@example.org" in body
