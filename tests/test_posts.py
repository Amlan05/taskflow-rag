"""Hiring-post classifier checks, from real posts in the sheet."""
from jobhunt.sources import hiring_posts as h


def kind(headline, text="", emails=()):
    return h.classify_poster(headline, text, list(emails))


def test_agencies_are_flagged():
    assert kind("Talent Consultant", "Hiring Java dev for our client", ["a@agency.example"])[0].startswith("Agency")
    assert kind("US IT Recruiter at Zodiac Solutions, Inc", "Python Developer")[0].startswith("Agency")
    assert kind("Chief Executive Officer at Power Staffing Solutions", "Java dev")[0].startswith("Agency")
    assert kind("Content Strategist | Freelance Recruiter", "Backend dev")[0].startswith("Agency")


def test_people_who_hire_rank_high():
    k, pts, company = kind("Engineering Manager at Rippling | Ex-Grab", "my team is hiring in Bengaluru")
    assert k == "Hiring manager" and company == "Rippling" and pts >= 25  # manager + first person + top company
    k, pts, company = kind("SDE 2 @ Flipkart", "Flipkart is hiring SDE-1, Bangalore")
    assert k == "Employee (referral)" and company == "Flipkart" and pts > 10
    assert kind("Founder & CEO @ Acme Labs", "Hiring founding engineer")[0] == "Founder"


def test_personal_email_recruiters_penalised():
    k, pts, _ = kind("Human Resource Executive", "Java dev, mail me", ["hr.example@gmail.com"])
    assert k == "Recruiter (personal email)" and pts < 0
    k, pts, _ = kind("Talent Acquisition at Razorpay", "We are hiring SDE 1", ["ta@razorpay.com"])
    assert k == "Company recruiter" and pts >= 0


def test_india_check_for_posts_without_email():
    assert h.is_india_post("Hiring backend engineer, Bengaluru (hybrid)")
    assert not h.is_india_post("Come work near me in Toronto! Rippling is hiring")


def test_contact():
    assert h.contact_for("x", ["a@b.com"]) == "Email: a@b.com"
    assert h.contact_for("Apply here https://lnkd.in/abc.", []) == "Apply link: https://lnkd.in/abc"
    assert h.contact_for("DM me", []).startswith("DM")
