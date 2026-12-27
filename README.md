# Job Hunt Engine

Finds jobs in India that match your resume, scores them, finds people to ask for referrals (NIT Rourkela alumni first), and collects LinkedIn "we're hiring, email your resume" posts. Everything is stored in a SQLite database file, `data/jobhunt.db`. A local dashboard reads from it.

## Run it

```powershell
pip install -r requirements.txt
copy .env.example .env         # first time only: then fill in your details and keys
python run.py                 # jobs + hiring posts -> database
python run.py --only jobs     # job listings + referral contacts
python run.py --only posts    # LinkedIn hiring posts with emails
python run.py --dry-run       # fetch + score, print results, write nothing
python run.py --backfill      # add contacts + emails to jobs already saved
python run.py --backfill --companies 15   # same, look up more companies
python run.py --send-reminders   # email job reminders due today (the 8 PM task runs this)
python run.py --test-email       # check reminder emails work
python app.py                 # dashboard at http://127.0.0.1:5000
.\scripts\schedule_daily.ps1      # run every day at 09:00 (Windows Task Scheduler)
.\scripts\schedule_reminders.ps1      # email due reminders every day at 20:00 IST
```

A full run takes about 25–30 minutes. Logs are saved in `logs/`.

## Project layout

```
run.py, app.py       launchers for the command line and the dashboard
src/jobhunt/
  core/              settings, logging, HTTP, data models
  db/                SQLite storage
  matching/          your profile, scoring, top companies
  sources/           LinkedIn, Adzuna, career sites, hiring posts, Firecrawl
  contacts/          referral people and their likely emails
  outreach/          message drafts and reminder emails
  pipeline/          the steps of a run
  web/               dashboard (Flask)
tests/  scripts/  docs/
data/  logs/  backups/  .env      stay on your computer, never committed
```

How the parts fit together, and where new features go: [docs/architecture.md](docs/architecture.md).

## Where the data goes

Everything is in one SQLite file, `data/jobhunt.db` (set `DATABASE_PATH` in `.env` to move it). Back it up by copying that file. To browse it, open it in [DB Browser for SQLite](https://sqlitebrowser.org/) or use the dashboard.

| Table | Contents |
|---|---|
| `jobs` | Scored jobs, newest first, with Done tick and status |
| `referrals` | People at those companies: LinkedIn URL, likely work email, and a connection note under 300 characters |
| `posts` | Hiring posts by people who hire, with who posted it, how to contact them (email, apply link or DM), role and required experience |
| `notes` | Log of jobs emailed with the 🔔 on a job (subject `Company - date`; company, post, date found and link) |
| `companies` | Cache of each company's email domain and email format |

## How it works

**Sources**
- LinkedIn public job search, location India, last 24 hours (`TIME_RANGE`). 19 queries, listed in `src/jobhunt/matching/profile.py`, each read `MAX_JOBS_PER_SEARCH` (300) deep - every query has 350+ results over 3 days.
- Adzuna India API.
- Companies' own career sites, through their public job-board APIs: 88 companies in `src/jobhunt/sources/ats.py` on Greenhouse, Lever, Ashby, SmartRecruiters and Workday (e.g. Swiggy, Razorpay, Freshworks, Zeta, Sarvam, Visa, PayPal, Mastercard, Morgan Stanley, Deutsche Bank, Citi, NVIDIA, Adobe, Cisco). India roles published in the last `ATS_MAX_AGE_DAYS` (14), with full descriptions; some never reach LinkedIn. They run alongside the LinkedIn search. Workday limits request speed, so its companies are read one at a time; a company that blocks is skipped for that run.
- LinkedIn job pages that get blocked are retried twice, more slowly each time, within `DESCRIPTION_FETCH_MINUTES` (20).
- Naukri is not included: it blocks automated access with a captcha.
- LinkedIn posts via Apify (`harvestapi/linkedin-post-search`) and Firecrawl (Google-style `site:linkedin.com/posts` search).

**Hiring posts**: "send your resume to x@y.com" searches return mostly staffing agencies, which rarely lead to a shortlist. So the searches in `APIFY_POST_SEARCHES` (`src/jobhunt/matching/profile.py`) target people who hire for their own team:
- employees of ~60 top companies posting "hiring engineer" (company filter, 10 companies per search - more silently returns nothing);
- authors whose headline says Engineering Manager or Founder;
- one classic "send resume" search.

Each post is classified by who wrote it (Hiring manager, Founder, Employee, Company recruiter, Agency…) and that adjusts its score. Agencies are dropped (`POSTS_INCLUDE_AGENCIES=false`). Posts without an email are kept only if the author hires and the role is in India; you get an apply link or a ready DM instead. Every run writes all candidates and why each was skipped to `logs/posts-latest.json`.

**Scoring (0–100)**, in `src/jobhunt/matching/scoring.py`
- Title fit, up to 35 points. Senior, Lead, SDE-3, QA, intern and similar titles are rejected.
- Skill overlap with your resumes, up to 45 points, weighted: Java, Spring Boot and Kafka count more than React.
- Experience fit, up to 15 points. Parsed from the description; anything asking for 4+ years is rejected.
- Trading or fintech domain bonus, up to 5 points.
- Each job also says which resume to send (Java or Python), and lists skill gaps.

**Deduplication**: a job is skipped if its ID, or the same company + title, was added in the last `DEDUP_DAYS` (15). Hiring posts are matched by post ID, or by email + role.

**Referrals**: for the top `MAX_REFERRAL_COMPANIES` companies each run (jobs scoring `REFERRAL_MIN_SCORE`+), searches for
1. NIT Rourkela alumni who currently work there;
2. if fewer than 2 are found, other engineers there;
3. if fewer than 3 people in total, a recruiter.

A company's contacts are reused for `REFERRAL_CACHE_DAYS`, so it isn't searched again.

**Emails for referral contacts**: Apollo's free plan does not return person emails (that endpoint needs a paid plan). Instead, the engine finds the company's domain (Clearbit autocomplete, then Apollo company lookup), finds the company's published email format (e.g. `first.last@citi.com`, `flast@atlassian.com`) with one Firecrawl search, and builds each person's address from their name.
- **Likely**: the format was found on LeadIQ, RocketReach or similar sites.
- **Guess**: no format was found, so `first.last@` was used.

These addresses are not verified. Some will bounce, especially for people with unusual names, or companies whose Indian offices use a different domain. Each company is looked up once, then cached in the `companies` table for 90 days.

## Budgets (free tiers)
- **Firecrawl**: 1,000 credits/month. A daily run uses about 30–45. Firecrawl calls stop when fewer than `FIRECRAWL_MIN_CREDITS` remain.
- **Apify**: $0.002 per post. Up to ~150 posts per run, about $0.30. Set `APIFY_ENABLED=false` to rely on Firecrawl only.
- **LinkedIn and Adzuna**: free.

## Tests
```powershell
pip install -e ".[dev]"
pytest          # uses a temporary database and no API keys
ruff check .
```

## Tuning
- Edit search queries, skill weights and rejected titles in `src/jobhunt/matching/profile.py`.
- Edit the top-company list and tiers in `src/jobhunt/matching/top_companies.py`. Jobs get a **Top Company** tier, and the dashboard's **Companies** filter shows only those.
- Change thresholds and limits in `.env`.
