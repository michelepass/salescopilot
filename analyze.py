"""Claude analysis — turn scraped data into a qualified lead brief.

Feeds the scraped LinkedIn profile + website content to Claude Sonnet 4.6,
using CLAUDE.md as the system prompt (the agent's "brain" / ICP rubric) and
structured outputs to guarantee a clean, parseable result.
"""

import json
import logging
import os
from pathlib import Path

import anthropic

log = logging.getLogger("salescopilot.analyze")

MODEL = os.environ.get("CLAUDE_MODEL", "claude-sonnet-4-6")
_CLAUDE_MD = Path(__file__).with_name("CLAUDE.md")

# The exact shape Claude must return (see CLAUDE.md → Output Contract).
OUTPUT_SCHEMA = {
    "type": "object",
    "properties": {
        "niche_industry": {
            "type": "string",
            "description": "The lead's niche and industry, short phrase.",
        },
        "primary_service": {
            "type": "string",
            "description": "The lead's main service/offer, short phrase.",
        },
        "icp_fit_score": {
            "type": "integer",
            "description": "ICP fit score from 1 (poor) to 10 (bullseye).",
        },
        "icp_fit_reason": {
            "type": "string",
            "description": "2-4 sentences justifying the score against our offer.",
        },
        "icebreaker": {
            "type": "string",
            "description": "1-2 sentence personalized opener for the sales rep.",
        },
    },
    "required": [
        "niche_industry",
        "primary_service",
        "icp_fit_score",
        "icp_fit_reason",
        "icebreaker",
    ],
    "additionalProperties": False,
}


def _system_prompt() -> str:
    return _CLAUDE_MD.read_text(encoding="utf-8")


def analyze_lead(lead: dict, linkedin: dict, website_text: str) -> dict:
    """Return the structured brief: niche, service, ICP score/reason, icebreaker."""
    client = anthropic.Anthropic()  # reads ANTHROPIC_API_KEY from env

    linkedin_json = json.dumps(linkedin, ensure_ascii=False, indent=2)
    if len(linkedin_json) > 24000:
        linkedin_json = linkedin_json[:24000] + "\n...[truncated]"

    user_content = (
        f"# Lead form submission\n"
        f"- Full name: {lead.get('full_name', '')}\n"
        f"- Email: {lead.get('email', '')}\n"
        f"- Phone: {lead.get('phone', '')}\n"
        f"- Website: {lead.get('website', '')}\n"
        f"- LinkedIn: {lead.get('linkedin_url', '')}\n\n"
        f"# Scraped LinkedIn profile (JSON)\n{linkedin_json or '(none)'}\n\n"
        f"# Scraped website content\n{website_text or '(none)'}\n\n"
        f"Analyze this lead per your instructions and return the structured result."
    )

    response = client.messages.create(
        model=MODEL,
        max_tokens=4096,
        thinking={"type": "adaptive"},  # better ICP reasoning; Sonnet 4.6 supports it
        system=_system_prompt(),
        messages=[{"role": "user", "content": user_content}],
        output_config={
            "format": {"type": "json_schema", "schema": OUTPUT_SCHEMA},
        },
    )

    # With output_config.format, the response text is guaranteed valid JSON.
    text = next(b.text for b in response.content if b.type == "text")
    result = json.loads(text)
    log.info("Analyzed lead %s → ICP %s", lead.get("email"), result.get("icp_fit_score"))
    return result
