# Architecture

```
run.py / jobhunt ──► cli.py ─────────┐
                                     ├─► pipeline.run() ─► sources/  (LinkedIn, Adzuna, career sites, posts)
app.py / wsgi.py ─► web/ ─► runs.py ─┘        │        ─► matching/ (score against your profile)
                     │                        │        ─► contacts/ (referral people + emails)
                     └──────► db/ ◄───────────┘        ─► outreach/ (message drafts, emails)
```

| Package | Job | May import |
|---|---|---|
| `core` | settings, logging, HTTP, data models | nothing else in the project |
| `db` | SQLite storage | `core` |
| `matching` | profile, scoring, top companies | `core` |
| `sources` | one module per site or API | `core`, `matching` |
| `contacts` | referral people and their likely emails | `core`, `matching`, `sources.firecrawl` |
| `outreach` | drafts, reminder emails | `core`, `matching` |
| `pipeline` | the steps of a run | everything above |
| `web`, `cli` | ways to start a run and see results | everything above |

## Adding things

- **A job source:** add a module in `sources/` that returns `list[Job]`, then call it in `pipeline/jobs.py::_collect_jobs`.
- **A setting:** read it in `core/config.py` and add it to `.env.example`. No other module reads the environment.

## Planned

| Feature | Where it goes |
|---|---|
| Celery | New `tasks/` package whose tasks call `pipeline.run`, `pipeline.backfill` and `reminders.send_due`. `web/runs.py` then queues a task instead of starting a thread. |
| RAG | New `rag/` package: index job descriptions and your resume, then search them. The pipeline has to start saving descriptions first; today they are scored and thrown away. |
| GenAI | New `ai/` package with one model client. First uses: tailored messages (`outreach/`) and match explanations. |

## Hosting constraints

- SQLite is a file, so the host needs a persistent disk. A web server and Celery workers on separate machines need a server database such as PostgreSQL.
- Run state is kept in memory, so use one web worker process until Celery replaces it.
- `jobhunt.web.wsgi` refuses to start without `DASHBOARD_PASSWORD`.
