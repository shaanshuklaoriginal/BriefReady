# BriefReady

Paste one project request. BriefReady separates **Confirmed** details from **Unclear** wording and **Missing** decisions, quotes the client's own words, and drafts an editable brief, a deliverables checklist and a prioritised list of questions to send back to the client.

Built for CodeCrafters India 2026 (team Kanda Poha, solo: Shaan Shukla). Stack: HTML, CSS, vanilla JavaScript, Django. SQLite3 locally, Neon PostgreSQL in production, hosted on Vercel.

## Run locally

Local development needs **no environment variables**: it uses SQLite and `DEBUG` is on.

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python manage.py migrate
python manage.py runserver
```

Open http://127.0.0.1:8000/ and run the tests:

```bash
python manage.py test
```

## How it works

- `reviewer/engine.py` is a rule-based analyser (regular expressions and keyword lists). No AI model and no network calls, so every label points to a phrase that really is in the request.
- **Confirmed**: an explicit statement was found (page count, date, amount, named feature, who supplies content...). **Unclear**: a vague word (modern, simple, ASAP...) or a topic that is mentioned but not settled. **Missing**: nothing about that decision was found.
- 10 decision checks: key features, pages/screens, deadline, definition of done, content owner, budget, platform/hosting, design/branding, revisions/support, decision maker. Deliverable type is extracted separately.
- The brief and checklist are built from Confirmed values only. Anything unresolved is written as **To be confirmed**.
- Questions are ordered High / Medium / Low by project risk.
- The three outputs are editable text boxes with copy and download. Edits autosave in the browser; **Save** stores them in the database, tied to the browser session (no login). One session can keep up to 100 saved briefs.
- `reviewer/samples.py` and `reviewer/samples_fresh.py` hold sample requests with expected labels. `reviewer/tests.py` runs them as a regression check.

## Features added on top of the review

None of these change what the engine marks as Confirmed, Unclear or Missing; they are built from its result (`reviewer/insights.py`).

- **Readiness score (0-100).** High-tier checks count 3, Medium 2, Low 1. A confirmed check earns full points, a vague one a quarter, a missing one none. "Ready to quote" also needs every High-tier check to be at least mentioned.
- **Risk flags.** Eleven rule-based warnings (unlimited changes, unpaid trial work, pay depends on future income, no advance, very short deadline, 24/7 support, effort called small, copy of an existing product, many approvers, requirements not final, advanced technology named). Each one quotes the client's own words and says what to do.
- **Client message styles.** The questions can be shown as Standard (exactly the engine's text), Email (with subject) or Chat message, optionally High priority only, then sent through WhatsApp or the email app.
- **Check the reply.** Paste the client's answer; it is added below a divider and the review shows which checks it settled and how the score moved.
- **Dark and light themes.** A switch in the header, remembered in the browser; the first visit follows the device setting.
- **Hindi, Marathi and English.** A language menu in the header, remembered in a cookie (`br_lang`) and applied to every page, the brief, checklist and questions it generates, the risk flags, error pages, dates and the messages shown by JavaScript.
- **Print report.** A print stylesheet turns the review into a clean report (the edited text of the brief, checklist and questions is included).
- **Voice input and .txt import** on the home page where the browser supports them.

### Languages

All visible text is looked up by its English wording: `{% t "..." %}` in templates, `tr()` in Python, and `reviewer/jsstrings.py` for text used by JavaScript. The Hindi and Marathi tables are `reviewer/translations/hi.py` and `mr.py`. The tests fail if any string is missing, if a placeholder such as `{n}` differs, if a table has an entry nothing uses, or if a rendered Hindi or Marathi page still shows English words (apart from the client's own quoted text and brand names).

To add a string: write it in English where it is used, add it to both tables, run `python manage.py test`. To add a language: add it to `LANGUAGES` in `reviewer/i18n.py` and create its table.

The analysis itself still reads **English** wording. A request written in Hindi or Marathi is accepted, shown unchanged, and flagged with a notice.

### Fonts

Fonts are self-hosted in `static/fonts/` (no external requests): Bricolage Grotesque, Literata, Noto Sans Devanagari and Noto Serif Devanagari, all under the SIL Open Font License 1.1 (`static/fonts/LICENSE-OFL-1.1.txt`).

## Environment variables

Production is detected automatically on Vercel (`VERCEL_ENV` is `production` or `preview`) and on Render. You can also force it with `DJANGO_ENV=production`; `DJANGO_ENV=development` forces local behaviour.

| Variable | Production | Preview | Local | Purpose |
|---|---|---|---|---|
| `DJANGO_SECRET_KEY` | **required** | **required** | optional | Signs sessions and CSRF tokens. The app refuses to start in production without it. Generate: `python -c "import secrets; print(secrets.token_urlsafe(64))"` |
| `DATABASE_URL` | **required** | **required** | optional | Neon connection string. Production never falls back to SQLite. Local: unset means SQLite. |
| `DJANGO_ALLOWED_HOSTS` | optional | optional | optional | Extra hostnames, comma separated, e.g. `www.example.com`. Scheme, slash, port and spaces are cleaned. Needed for custom domains, and for everything if Vercel system variables are switched off. |
| `DJANGO_CSRF_TRUSTED_ORIGINS` | optional | optional | optional | Extra origins **with scheme**, comma separated, e.g. `https://www.example.com`. Needed for custom domains. |
| `DJANGO_ENV` | recommended: `production` | recommended: `production` | unset | Forces production mode even if Vercel system variables are off. |
| `DJANGO_DEBUG` | ignored | ignored | `1` default | `DEBUG` is **always off** in production, whatever this says. |
| `DJANGO_USE_HTTPS` | default on | default on | n/a | Set `0` only to test a production build over plain http on your own machine. |
| `DJANGO_ALLOW_VERCEL_APP_HOSTS` | optional, off | optional, off | n/a | `1` allows every `*.vercel.app` hostname. See "Allowed hosts" below. |
| `DJANGO_HSTS_SECONDS` | optional (default 86400) | optional | n/a | HSTS lifetime. Raise it once HTTPS works everywhere. |
| `DJANGO_DB_CONN_MAX_AGE` | optional (default 60) | optional | n/a | Seconds a database connection is reused. |

Never commit real values. `.env` is git-ignored; `.env.example` shows the shape.

### Vercel system variables (automatic)

In the Vercel project: **Settings > Environment Variables**, keep **Automatically expose System Environment Variables** switched on. The app then allows these hostnames by itself and trusts their `https://` origins for CSRF:

- `VERCEL_PROJECT_PRODUCTION_URL` (production domain, for example `brief-ready-mocha.vercel.app`)
- `VERCEL_BRANCH_URL` (stable branch/preview URL)
- `VERCEL_URL` (this exact deployment)

These are hostnames only. The app normalises them, so values with `https://` or a trailing slash also work. A custom domain is **not** covered: add it to `DJANGO_ALLOWED_HOSTS` and `DJANGO_CSRF_TRUSTED_ORIGINS`.

### Allowed hosts

`ALLOWED_HOSTS` is built from `DJANGO_ALLOWED_HOSTS` + the Vercel variables above (+ `localhost`, `127.0.0.1`, `[::1]`, `testserver` only in local mode). `*` is rejected in production.

`DJANGO_ALLOW_VERCEL_APP_HOSTS=1` adds the suffix `.vercel.app`, which accepts *any* name ending in `.vercel.app`, including other people's projects. It is off by default because it weakens Django's Host-header protection (used for safe absolute links and cache safety), and it is not needed: your production, branch and per-deployment names are added automatically. Turn it on only if you must serve many preview names you cannot predict.

### CSRF origins

CSRF origins are **scheme + host** (`https://app.vercel.app`), unlike hosts (`app.vercel.app`). They are never derived from `DJANGO_ALLOWED_HOSTS`, and the `.vercel.app` suffix is never trusted. Same-site POSTs already pass because the app trusts Vercel's `X-Forwarded-Proto: https`; the list matters for custom domains and cross-alias posts.

## Deploy: Vercel + Neon PostgreSQL

No Cloudinary or file storage is needed: the app has no uploads. No `vercel.json`, `api/` folder, custom server or start command is used: Vercel's zero-config Django support finds `manage.py` and `briefready.wsgi.application`. Python 3.12 is pinned in `.python-version`.

### 1. Neon

1. Create a Neon project and database.
2. In **Connect**, copy two connection strings: the **pooled** one (host contains `-pooler`) for the app, and the **direct** one for migrations. Both look like `postgresql://USER:PASSWORD@HOST/DBNAME?sslmode=require`.
3. Create the tables once (next section) **before** the first real visit.

### 2. Create the tables (one time, and after any model change)

Migrations are never run automatically on a request or when a function starts. Run them yourself from any machine that can reach Neon:

```bash
git clone <this repo> && cd BriefReady
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
export DATABASE_URL='postgresql://USER:PASSWORD@HOST/DBNAME?sslmode=require'   # direct string
python manage.py migrate
python manage.py showmigrations      # every line should show [X]
```

Windows PowerShell: `$env:DATABASE_URL = "postgresql://..."`. Do not put `DJANGO_ENV=production` on this command unless you also set `DJANGO_SECRET_KEY`.

`migrate` is safe to repeat: with nothing to do it prints "No migrations to apply". It creates `reviewer_brief`, `django_session` and Django's auth/admin tables, and it never drops data.

**If you cannot run Python against Neon** (for example on a phone), open the Neon **SQL Editor**, select the database, paste the whole of `sql/neon_init.sql` and run it once on the **empty** database. It is equivalent to `migrate` on a fresh database, contains no users or secrets, has no `DROP`/`DELETE`, and fails harmlessly (changing nothing) if the tables already exist. A later `migrate` reports "No migrations to apply".

When you change `reviewer/models.py`: run `python manage.py makemigrations`, commit the new file in `reviewer/migrations/`, then run `migrate` against Neon before or together with the deploy.

### 3. Vercel

1. Push this project to GitHub and **Add New > Project** on Vercel, importing the repo. Leave Framework Preset as detected (Django) and leave Build, Output and Install commands empty.
2. **Settings > Environment Variables**, add for **Production** and **Preview** (a separate Neon branch for Preview is a good idea):

   | Name | Value |
   |---|---|
   | `DJANGO_SECRET_KEY` | a new random 64-character string |
   | `DATABASE_URL` | the Neon **pooled** connection string |
   | `DJANGO_ENV` | `production` |

   Optional: `DJANGO_ALLOWED_HOSTS` and `DJANGO_CSRF_TRUSTED_ORIGINS` for a custom domain.
3. Deploy. Variable changes only reach **new** deployments, so redeploy after editing them.
4. Because `STATIC_ROOT` is set, Vercel runs `collectstatic` during the build and serves `/static/` from its CDN. WhiteNoise only serves static files when the app runs outside Vercel's CDN (for example `vercel dev` or another host).

### Troubleshooting

| Symptom | Cause and fix |
|---|---|
| `Bad Request (400)` on every page | The hostname is not in `ALLOWED_HOSTS`. Open the Vercel function log: it says `Invalid HTTP_HOST header: 'x'`. Make sure system variables are exposed, or add that exact host to `DJANGO_ALLOWED_HOSTS`, then redeploy. |
| `403 CSRF verification failed` | Custom domain or other alias: add `https://that-host` to `DJANGO_CSRF_TRUSTED_ORIGINS`, redeploy. Also check cookies are not blocked. |
| Home page loads but **Save** shows an error or 500 | Tables are missing. Run the migration step on the same Neon database that `DATABASE_URL` points to. |
| 500 `FUNCTION_INVOCATION_FAILED` right after deploy | A required variable is missing. The log names it (`DJANGO_SECRET_KEY is required`, `DATABASE_URL is required`). Values are never printed. |
| Page unstyled | Check the build log for the `collectstatic` step and that `/static/css/app.css` opens. |

## Tests

`python manage.py test` runs 133 tests covering the engine, readiness score, risk flags, message styles, reply check, translations (every string present in Hindi and Marathi, rendered pages free of stray English), language and theme switching, views, saved briefs (save, update, retrieve, delete), per-session isolation and cap, hosts (Vercel production and preview hosts accepted, unknown hosts rejected with 400), CSRF origins and real CSRF-enforced POSTs, missing `DJANGO_SECRET_KEY`, `DEBUG` forced off in production, required `DATABASE_URL`, SQLite locally and Neon-style PostgreSQL settings. The same suite also passes against PostgreSQL (`DATABASE_URL=postgresql://... python manage.py test`; the role needs permission to create a test database).

## Safety notes

- All pasted text is HTML-escaped. CSRF is enforced on every POST. Input length is limited (5000 characters).
- Saved briefs are only visible to the browser session that created them. Sessions live in the database, so they survive new serverless instances. Cookies are `Secure` and `HttpOnly` in production; HTTP is redirected to HTTPS; HSTS is on (without `includeSubDomains` or `preload`, because the app may share a domain).
- Secrets only come from environment variables. Error messages name a variable but never print its value or the database URL.

## Disclosure

Libraries: Django, WhiteNoise, dj-database-url, psycopg. AI assistance: code and documents in this repository were written with help from Claude (Anthropic) and reviewed and run by the team member.

## Known limits

The interface is available in English, Hindi and Marathi, but the engine understands English wording only; a request written in Hindi or Marathi is shown with a notice and most points will read as Missing. Voice input depends on the browser. Rule-based extraction can miss unusual phrasing, so the original text is always shown next to the review and the output is editable.
