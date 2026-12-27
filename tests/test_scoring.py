"""Scoring regression checks, built from real jobs that were scored wrongly."""
from jobhunt.matching import scoring

JD = "We build Java Spring Boot microservices with Kafka, Redis and PostgreSQL. REST APIs, Docker. " * 5


def exp(text, title=""):
    return scoring.parse_experience(f"{title}\n{text}", len(title))[0]


def test_plus_is_not_nice_to_have():
    assert exp("You have at least 5 plus years of Java development experience") == 5


def test_preferably_later_in_sentence_does_not_cancel():
    assert exp("Have 3 - 6 years of experience under your belt, preferably in fintech") == 3


def test_preferred_next_to_number_is_ignored():
    assert exp("2+ years of experience in Java. 6+ years of experience preferred.") == 2
    assert exp("Knowledge of Kafka is a plus. 1-3 years of experience required.") == 1


def test_years_in_title_count():
    assert exp("", "Python Developer - (Python+SSH) 5+yrs, Bangalore") == 5
    assert exp("", "C++ Engineer 6 - 10 yrs Software Engineer") == 6


def test_company_age_is_not_experience():
    assert exp("Founded 25 years ago, we serve clients worldwide.") is None


def test_four_plus_years_rejected_three_kept():
    assert scoring.score("Java Developer", JD + "Minimum 4+ years of experience.").rejected
    assert scoring.score("Java Developer", JD + "4-6 years of experience required.").rejected
    assert not scoring.score("Java Developer", JD + "3+ years of experience required.").rejected
    assert scoring.score("Java Developer", JD + "1-3 years of experience required.").score >= 85


def test_title_with_too_many_years_rejected():
    assert scoring.score("Python Developer 6+ yrs", "").rejected


def test_no_description_cannot_be_high():
    m = scoring.score("Java Spring Boot Kafka Microservices Backend Developer", "")
    assert 40 <= m.score <= scoring.NO_DESCRIPTION_CAP and m.priority != "High"


def test_senior_and_other_stack_rejected_or_low():
    assert scoring.score("Senior Java Developer", JD).rejected
    assert scoring.score("Software Engineer", "Swift UIKit Xcode CoreData mobile apps " * 12).score < 40
