"""Sales Co-Pilot — Typeform webhook server.

Flow per lead:
  Typeform submission → parse → scrape LinkedIn + website (Apify)
  → Claude analysis (niche, service, ICP score/reason, icebreaker)
  → append a row to the Google Sheet.

Run locally:  uvicorn app:app --reload --port 8000
Expose:       ngrok http 8000   (then register the URL in Typeform → Webhooks)
"""

import base64
import hashlib
import hmac
import logging
import os

from dotenv import load_dotenv
from fastapi import BackgroundTasks, FastAPI, Request, Response

import analyze
import apify
import sheets

load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
log = logging.getLogger("salescopilot")

app = FastAPI(title="Sales Co-Pilot")

APIFY_TOKEN = os.environ.get("APIFY_TOKEN", "")
WEBHOOK_SECRET = os.environ.get("TYPEFORM_WEBHOOK_SECRET", "")


# ─────────────────────────── Typeform parsing ───────────────────────────

def verify_signature(raw_body: bytes, header: str | None) -> bool:
    """Verify Typeform's HMAC-SHA256 signature. Skips if no secret configured."""
    if not WEBHOOK_SECRET:
        return True  # signature verification disabled
    if not header or not header.startswith("sha256="):
        return False
    digest = hmac.new(WEBHOOK_SECRET.encode(), raw_body, hashlib.sha256).digest()
    expected = "sha256=" + base64.b64encode(digest).decode()
    return hmac.compare_digest(expected, header)


def parse_lead(payload: dict) -> dict:
    """Pull the 5 form fields out of a Typeform `form_response` payload.

    Maps by answer type, disambiguating the two URL fields by detecting
    'linkedin' in the URL. If your form's fields don't map cleanly, set the
    field `ref`s in Typeform and extend this function to match on
    answer['field']['ref'].
    """
    lead = {
        "full_name": "",
        "email": "",
        "phone": "",
        "website": "",
        "linkedin_url": "",
    }
    answers = payload.get("form_response", {}).get("answers", [])
    for ans in answers:
        atype = ans.get("type")
        if atype == "email":
            lead["email"] = ans.get("email", "")
        elif atype == "phone_number":
            lead["phone"] = ans.get("phone_number", "")
        elif atype == "url":
            url = ans.get("url", "")
            if "linkedin.com" in url.lower():
                lead["linkedin_url"] = url
            else:
                lead["website"] = url
        elif atype in ("text", "short_text") and not lead["full_name"]:
            lead["full_name"] = ans.get("text", "")
    return lead


# ─────────────────────────── Pipeline ───────────────────────────

def process_lead(lead: dict) -> None:
    """Scrape → analyze → append. Runs in the background; never raises to the caller."""
    try:
        log.info("Processing lead: %s", lead.get("email"))

        linkedin = {}
        if lead.get("linkedin_url"):
            linkedin = apify.scrape_linkedin(lead["linkedin_url"], APIFY_TOKEN)

        website_text = ""
        if lead.get("website"):
            website_text = apify.scrape_website(lead["website"], APIFY_TOKEN)

        brief = analyze.analyze_lead(lead, linkedin, website_text)

        sheets.append_lead(lead, brief)

        log.info("Done: %s (ICP %s)", lead.get("email"), brief.get("icp_fit_score"))
    except Exception:
        log.exception("Failed to process lead %s", lead.get("email"))


# ─────────────────────────── Routes ───────────────────────────

@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/webhook/typeform")
async def typeform_webhook(request: Request, background: BackgroundTasks):
    raw = await request.body()

    if not verify_signature(raw, request.headers.get("Typeform-Signature")):
        log.warning("Rejected webhook: bad signature")
        return Response(status_code=401)

    payload = await request.json()
    if payload.get("event_type") != "form_response":
        return {"status": "ignored"}

    lead = parse_lead(payload)
    log.info("Received lead: %s", lead)

    # Acknowledge Typeform fast (it times out ~10s); do the slow work in the background.
    background.add_task(process_lead, lead)
    return {"status": "accepted"}
