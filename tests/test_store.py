from jobhunt.db import today


def job(i, **kw):
    return {"Job ID": f"li:{i}", "Company": "Acme Pvt Ltd", "Job Title": f"Dev {i}", "Date Found": today(), "Match Score": 70, **kw}


def test_newest_first_and_types(store):
    store.prepend("jobs", [job(1), job(2)])
    store.prepend("jobs", [job(3)])
    rows = store.records("jobs")
    assert [r["Job ID"] for r in rows] == ["li:3", "li:1", "li:2"]
    assert rows[0]["Done"] is False and rows[0]["Match Score"] == 70


def test_set_field(store):
    store.prepend("jobs", [job(1)])
    assert store.set_field("jobs", "li:1", "Status", "Applied")
    assert store.records("jobs")[0]["Status"] == "Applied"
    assert not store.set_field("jobs", "li:404", "Status", "Applied")


def test_dedup_window(store):
    store.prepend("jobs", [job(1), job(2, **{"Date Found": "2020-01-01"})])
    keys = store.recent_job_keys()
    assert {"li:1", "acme|dev 1"} <= keys and "li:2" not in keys
