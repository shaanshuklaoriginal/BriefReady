# BriefReady

Paste one project request. BriefReady separates **Confirmed** details from **Unclear** wording and **Missing** decisions, quotes the client's own words, and drafts an editable brief, a deliverables checklist and a prioritised list of questions to send back to the client.

Built for CodeCrafters India 2026 (team Kanda Poha, solo: Shaan Shukla). Stack: HTML, CSS, vanilla JavaScript, Django. SQLite3 locally, Neon PostgreSQL in production, hosted on Vercel.

**Round 3 (final product) adds three things**, each described below with how to try it and where its tests are:

1. **Hindi, Marathi and Hinglish requests are understood**, not just shown with a notice (`reviewer/multilingual.py`).
2. **A private answer link for the client**: the client opens it without an account, sees only the open questions, answers them, and the answers flow into the review (`reviewer/sharing.py`).
3. **Version history and a scope-change guard**: every saved version is kept, two versions can be compared, and a later client message that changes something already confirmed is flagged with both quotes (`reviewer/versions.py`, `reviewer/scope.py`).

Try it in 2 minutes: open the home page, paste a request (or tap an example; the last three examples are in Hindi, Marathi and Hinglish), press **Save**, press **Create client link**, open that link in a private window, answer, then go back and press **Check these answers** and **Version history**.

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

The interface language and the language of the *request* are independent: the interface can be English while the pasted request is Hindi, and the other way round. See "Hindi, Marathi and Hinglish requests" below.

### Fonts

Fonts are self-hosted in `static/fonts/` (no external requests): Bricolage Grotesque, Literata, Noto Sans Devanagari and Noto Serif Devanagari, all under the SIL Open Font License 1.1 (`static/fonts/LICENSE-OFL-1.1.txt`).

## Round 3 features

### 1. Hindi, Marathi and Hinglish requests

`reviewer/multilingual.py` detects the language of each block of text (`en`, `hi`, `mr`, or `hinglish` for Hindi written in Roman letters) and adds Devanagari and Roman-script vocabulary to the same rule engine. The output rules do not change: every Confirmed / Unclear / Missing point still quotes the client's own words, in the client's own script.

- English requests go through exactly the same patterns as before. A golden snapshot test (`reviewer/testdata/english_golden.json`, 27 samples) fails if English output changes by a single character.
- Devanagari digits are read as numbers, so "१५ मार्च २०२७" and "५०,००० रुपये" are a date and an amount. "हज़ार", "लाख", "hazaar" and "lakh" are understood.
- Mixed threads work per block: a Hindi request followed by an English client reply is analysed block by block.
- A short note appears above the review when the request is not English, saying which language was recognised and that unusual wording may need a manual check.
- The eleven risk flags also work in all three languages.

Accuracy is measured, not assumed. `reviewer/labelled_ml.py` holds hand-labelled requests, each with the expected state (Confirmed / Unclear / Missing) of every check:

| Set | Requests | Points | Result |
|---|---|---|---|
| DEV (used while building the vocabulary) | 30 (10 Hindi, 10 Marathi, 10 Hinglish) | 330 | 100% after tuning (first run 90.9%) |
| HELDOUT (written afterwards, not used for tuning) | 15 (5 per language) | 165 | **97.0% on the first run** (hi 98.2%, mr 94.5%, hinglish 98.2%); 100% after fixing the 5 misses |

The 97.0% first-run figure on unseen text is the honest estimate; the 100% figures are on text the rules were fitted to. Two labels in the DEV set were corrected so that Hindi and Marathi follow the same rule as English (for example, a supplied logo counts as content). Both sets run as tests and must stay at 85% or higher per language: `python manage.py test reviewer.test_multilingual`.

### 2. Private answer link for the client

From a saved brief, **Create client link** makes a link such as `/c/<random token>/`.

- The freelancer picks how long it works (1, 3, 7, 14 or 30 days; default 7), the language the client sees, and whether to ask only the High-priority questions. At most 5 links are active per brief.
- The client needs no account. The page shows only the open questions (with the vague words the client used), one-tap answer chips for common answers, and **Send my answers**. Answers can be changed until the link expires.
- The freelancer sees how many questions were answered and each answer, and presses **Check these answers**. The answers are added as a client reply to the existing reply check (same engine, same score movement, same scope guard) and the result can be saved as a new version.
- Privacy: tokens are random and unguessable; an unknown token gives 404, an expired or revoked one 410. The page sends `Cache-Control: no-store`, `X-Robots-Tag: noindex` and `Referrer-Policy: same-origin`, so the token is not sent to other sites or indexed. Links can be revoked at any time.
- The client page never shows the original request, the brief, the checklist, other links, saved briefs or the navigation. Tests assert this.

### 3. Version history and scope-change guard

- **Version history** (`/b/<id>/versions/`): a Save that changes something creates the next version (kinds: Saved, Client reply added, Link answers added, Edited, Restored). Saving unchanged text does nothing ("No changes since version N"). Up to 50 versions per brief are kept. **Use this version** restores an old version as a *new* one, so nothing is lost.
- **Compare two versions** shows the readiness score movement, which confirmed details changed, which checks moved (for example Missing to Confirmed) and the line-by-line differences of the request, brief, checklist and questions.
- **Scope guard** (`reviewer/scope.py`): when a later client message changes something already confirmed, the review shows a warning with **both quotes**, "Before" and "Now". High: changed deadline, budget, revision rounds, page count, deliverable, platform or decision maker. Medium: added features, pages, deliverable, platform or content. Dates, amounts and counts are normalised first, so "15 March 2027" and "15/3/2027" are the same value while "Rs 50,000" and "Rs 80,000" are a change.

### Pages and routes

| Route | Purpose |
|---|---|
| `/` , `/review/`, `/recheck/` | Paste a request, see the review, check a client reply |
| `/save/`, `/saved/`, `/b/<id>/`, `/b/<id>/delete/` | Saved briefs (tied to the browser session) |
| `/b/<id>/versions/`, `/b/<id>/versions/<n>/restore/` | Version history, compare, restore |
| `/b/<id>/share/`, `/b/<id>/share/<link>/revoke/`, `/b/<id>/share/<link>/check/` | Create, revoke and check a client link |
| `/c/<token>/` | The client's answer page (no account) |
| `/lang/` | Language switch |

Models (`reviewer/models.py`): `Brief`, `BriefVersion`, `ShareLink`, `ClientAnswer`. Migrations `0002_brief_versions` and `0003_client_links` are additive; existing briefs get their current text as version 1.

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

`migrate` is safe to repeat: with nothing to do it prints "No migrations to apply". It creates `reviewer_brief`, `reviewer_briefversion`, `reviewer_sharelink`, `reviewer_clientanswer`, `django_session` and Django's auth/admin tables, and it never drops data.

**Upgrading a database that already has the Round 2 tables** (the live Neon database): run `python manage.py migrate`, or, if you cannot run Python against Neon, paste the whole of `sql/neon_upgrade_round3.sql` into the Neon SQL Editor and run it once. It adds the three new tables, copies every existing saved brief into "version 1", never deletes anything, runs as one all-or-nothing block and does nothing if run a second time. Do this **before or together with** deploying the new code, otherwise Save and the new pages return an error.

**If you cannot run Python against Neon** (for example on a phone), open the Neon **SQL Editor**, select the database, paste the whole of `sql/neon_init.sql` and run it once on a completely **empty** database (for a database that already has the Round 2 tables use `sql/neon_upgrade_round3.sql`, above). It is equivalent to `migrate` on a fresh database, contains no users or secrets, has no `DROP`/`DELETE`, and fails harmlessly (changing nothing) if the tables already exist. A later `migrate` reports "No migrations to apply".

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

`python manage.py test` runs 223 tests (about 3 seconds). They cover:

- the engine, readiness score, risk flags, message styles and the reply check;
- Hindi, Marathi and Hinglish understanding: the golden English snapshot, the hand-labelled DEV and HELDOUT sets (85% minimum per language), language detection, digits and amounts;
- translations: every string present in Hindi and Marathi, placeholders identical, no unused entries, no stray English on rendered Hindi/Marathi pages;
- version history: recording, no-op saves, pruning, restore, comparing, ownership;
- the scope guard: changed and added deadline, budget, revisions, pages, features, in English, Hindi and Marathi;
- the client link: creation, expiry, revocation, 404/410, privacy headers, no session needed, CSRF, double submit, escaping, answers flowing into the reply check, one-tap chips confirming their check in all three languages;
- saved briefs (save, update, retrieve, delete), per-session isolation and the cap of 100;
- hosts, CSRF origins and real CSRF-enforced POSTs, missing `DJANGO_SECRET_KEY`, `DEBUG` forced off in production, required `DATABASE_URL`, SQLite locally and Neon-style PostgreSQL settings.

The same suite passes on SQLite, on PostgreSQL (`DATABASE_URL=postgresql://... python manage.py test`; the role needs permission to create a test database), with production settings, and on Django 5.2 and 6.1.

## Safety notes

- All pasted text is HTML-escaped. CSRF is enforced on every POST. Input length is limited (5000 characters).
- Saved briefs are only visible to the browser session that created them. Sessions live in the database, so they survive new serverless instances. Cookies are `Secure` and `HttpOnly` in production; HTTP is redirected to HTTPS; HSTS is on (without `includeSubDomains` or `preload`, because the app may share a domain).
- Secrets only come from environment variables. Error messages name a variable but never print its value or the database URL.

## Disclosure

Libraries: Django, WhiteNoise, dj-database-url, psycopg. AI assistance: code and documents in this repository were written with help from Claude (Anthropic) and reviewed and run by the team member.

## Known limits

- The engine is rule-based. It understands the common ways a client states a deadline, budget, features and so on in English, Hindi, Marathi and Hinglish, but unusual phrasing can be missed. That is why the original text is always shown beside the review, every point quotes the client's words, and everything is editable. The 97.0% figure is from 15 unseen requests; it is not a promise for every request.
- Mixed-language messages (for example a Marathi sentence inside an English paragraph) are handled block by block, on a best-effort basis.
- Hindi and Marathi interface text was written by the developer and checked by automated tests, not reviewed by a native-speaker editor.
- Saved briefs, versions and client links belong to the browser session that created them (there is no login). Clearing cookies or switching browser means the freelancer can no longer open them; a client link keeps working until it expires because the token is the key.
- Answers typed by the client are composed into one sentence per question. Some answers may still leave a check Unclear; that stays visible to the freelancer, who decides.
- Voice input depends on the browser and was not tested with a real microphone.
- The client link is a private link, not a login: anyone who has the link can answer until it expires or is revoked.
- No email or WhatsApp is sent by the server; the freelancer shares the link themselves.
