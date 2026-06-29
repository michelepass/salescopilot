# Sales Co-Pilot Agent

Automated lead-qualification agent. When a lead submits the Typeform, it scrapes
their LinkedIn + company website (Apify), uses Claude Sonnet 4.6 to derive their
niche/industry, primary service, an **ICP fit score (1–10)**, an ICP fit reason,
and a personalized **icebreaker** — then appends everything to a Google Sheet.

```
Typeform  →  /webhook/typeform  →  Apify (LinkedIn + website)  →  Claude  →  Google Sheet
```

## Files
- `app.py` — FastAPI webhook server (parse → orchestrate → respond fast).
- `apify.py` — LinkedIn + website scrapers (Apify run-sync).
- `analyze.py` — Claude analysis with structured (JSON-schema) output.
- `sheets.py` — Google Sheets append.
- `CLAUDE.md` — the agent's "brain": who we are, the ICP rubric, icebreaker rules.
- `.env` — secrets (git-ignored).

## 1. Setup

```bash
python3 -m venv venv
./venv/bin/pip install -r requirements.txt
cp .env.example .env   # then fill in the values
```

Fill in `.env`:
- `ANTHROPIC_API_KEY` — from https://console.anthropic.com/
- `APIFY_TOKEN` — already set (⚠️ **rotate it** — it was shared in chat).
- `GOOGLE_SHEET_ID` — already set to your sheet.
- `GOOGLE_SERVICE_ACCOUNT_FILE` — see below.
- `TYPEFORM_WEBHOOK_SECRET` — optional; set the same value in Typeform.

### Google service account (once)
1. Google Cloud Console → new project (or reuse).
2. Enable the **Google Sheets API**.
3. Create a **Service Account** → **Keys** → **Add key** → JSON → download.
4. Save the JSON in this folder (matching `GOOGLE_SERVICE_ACCOUNT_FILE`).
5. Open your Google Sheet → **Share** → add the service account email
   (`…@….iam.gserviceaccount.com`) as **Editor**.

## 2. Run locally

```bash
./venv/bin/uvicorn app:app --reload --port 8000
```

Test the full pipeline with the sample payload:
```bash
./venv/bin/python test_local.py
```
A new row should appear in your Google Sheet.

## 3. Connect Typeform (real-time webhook)

1. Expose your local server: `ngrok http 8000` → copy the `https://…ngrok…` URL.
2. Typeform → your form → **Connect** → **Webhooks** → add endpoint:
   `https://<your-ngrok-or-host>/webhook/typeform`
3. (Optional) Set a secret and put the same value in `.env` as `TYPEFORM_WEBHOOK_SECRET`.
4. Submit a test response → confirm a row lands in the sheet.

### Form field mapping
`app.py:parse_lead` maps answers by type and detects the LinkedIn URL by
`linkedin.com`. If your form has fields that don't map cleanly, set field `ref`s
in Typeform and extend `parse_lead` to match on `answer['field']['ref']`.

## 4. Deploy (production)
Deploy to any host that runs Python (Railway, Render, Fly.io). Set the same env
vars there, upload the service-account JSON, and point the Typeform webhook at
the deployed URL instead of ngrok.
