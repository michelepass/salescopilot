"""Google Sheets writer — append one fully-enriched lead row.

Auth uses a Google service account. Setup (once):
  1. Google Cloud Console → create a project (or reuse one).
  2. Enable the "Google Sheets API".
  3. Create a Service Account → create a JSON key → download it.
  4. Save the JSON next to this file (path = GOOGLE_SERVICE_ACCOUNT_FILE in .env).
  5. Share the Google Sheet with the service account's email (…@….iam.gserviceaccount.com)
     as an Editor.
"""

import logging
import os

import gspread
from google.oauth2.service_account import Credentials

log = logging.getLogger("salescopilot.sheets")

_SCOPES = ["https://www.googleapis.com/auth/spreadsheets"]

# Must match the column order of the existing Google Sheet header.
HEADER = [
    "Full Name",
    "Email",
    "Phone Number",
    "Website",
    "LinkedIn URL",
    "Niche/Industry",
    "Primary Service",
    "ICP Fit Score (1-10)",
    "ICP Fit Reason",
    "Personalised Icebreaker",
]


def _worksheet():
    creds = Credentials.from_service_account_file(
        os.environ["GOOGLE_SERVICE_ACCOUNT_FILE"], scopes=_SCOPES
    )
    client = gspread.authorize(creds)
    sheet = client.open_by_key(os.environ["GOOGLE_SHEET_ID"])
    return sheet.sheet1


def append_lead(lead: dict, brief: dict) -> None:
    """Append a single row with the lead + Claude's brief. Creates the header if missing."""
    ws = _worksheet()

    # Write the header row once if the sheet is empty.
    if not ws.get_all_values():
        ws.append_row(HEADER, value_input_option="USER_ENTERED")

    row = [
        lead.get("full_name", ""),
        lead.get("email", ""),
        lead.get("phone", ""),
        lead.get("website", ""),
        lead.get("linkedin_url", ""),
        brief.get("niche_industry", ""),
        brief.get("primary_service", ""),
        brief.get("icp_fit_score", ""),
        brief.get("icp_fit_reason", ""),
        brief.get("icebreaker", ""),
    ]
    # RAW = store values exactly as-is (keeps the leading "+" on phone numbers;
    # USER_ENTERED would treat "+1555..." like a formula and strip it).
    ws.append_row(row, value_input_option="RAW")
    log.info("Appended lead %s to Google Sheet", lead.get("email"))
