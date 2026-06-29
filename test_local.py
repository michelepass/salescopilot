"""Local end-to-end test: POST a sample Typeform payload to the running server.

Usage:
  1. Start the server:  ./venv/bin/uvicorn app:app --reload --port 8000
  2. In another terminal:  ./venv/bin/python test_local.py
  3. Watch the server logs, then check your Google Sheet for the new row.

Edit SAMPLE below to use a real LinkedIn profile + website you want to test.
"""

import httpx

URL = "http://localhost:8000/webhook/typeform"

SAMPLE = {
    "event_type": "form_response",
    "form_response": {
        "answers": [
            {"type": "text", "text": "Jane Founder", "field": {"ref": "name"}},
            {"type": "email", "email": "jane@example.com", "field": {"ref": "email"}},
            {"type": "phone_number", "phone_number": "+15551234567", "field": {"ref": "phone"}},
            # ↓ Replace with a real website + LinkedIn profile to test scraping
            {"type": "url", "url": "https://example.com", "field": {"ref": "website"}},
            {"type": "url", "url": "https://www.linkedin.com/in/williamhgates", "field": {"ref": "li"}},
        ]
    },
}

if __name__ == "__main__":
    resp = httpx.post(URL, json=SAMPLE, timeout=30)
    print("Status:", resp.status_code)
    print("Body:", resp.json())
    print("\nNow watch the uvicorn logs — scraping + Claude run in the background,")
    print("then a row is appended to your Google Sheet.")
