# BriefReady

Paste one project request. BriefReady separates **Confirmed** details from **Unclear** wording and **Missing** decisions, quotes the client's own words, and drafts an editable brief, a deliverables checklist and a prioritised list of questions to send back to the client.

Built for CodeCrafters India 2026 (team Kanda Poha, solo: Shaan Shukla). Stack: HTML, CSS, vanilla JavaScript, Django, SQLite3.

## Run locally

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python manage.py migrate
python manage.py runserver
```

Open http://127.0.0.1:8000/ and test:

```bash
python manage.py test
```

## How it works

- `reviewer/engine.py` is a rule-based analyser (regular expressions and keyword lists). No AI model and no network calls, so every label points to a phrase that really is in the request.
- **Confirmed**: an explicit statement was found (page count, date, amount, named feature, who supplies content...). **Unclear**: a vague word (modern, simple, ASAP...) or a topic that is mentioned but not settled. **Missing**: nothing about that decision was found.
- 10 decision checks: key features, pages/screens, deadline, definition of done, content owner, budget, platform/hosting, design/branding, revisions/support, decision maker. Deliverable type is extracted separately.
- The brief and checklist are built from Confirmed values only. Anything unresolved is written as **To be confirmed**.
- Questions are ordered High / Medium / Low by project risk.
- The three outputs are editable text boxes with copy and download. Edits autosave in the browser; **Save** stores them in SQLite, tied to the browser session (no login).
- `reviewer/samples.py` holds 10 sample requests with expected labels. `reviewer/tests.py` runs them as a regression check.

## Safety notes

- All pasted text is HTML-escaped. CSRF is enforced on every POST. Input length is limited (5000 characters).
- Saved briefs are only visible to the browser session that created them.
- Set `DJANGO_SECRET_KEY`, `DJANGO_DEBUG=0` and `DJANGO_ALLOWED_HOSTS` in production.

## Disclosure

Libraries: Django. AI assistance: code and documents in this repository were written with help from Claude (Anthropic) and reviewed and run by the team member.

## Known limits (v1)

English only. Rule-based extraction can miss unusual phrasing, so the original text is always shown next to the review and the output is editable.
