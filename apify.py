"""Apify scraper helpers — scrape a LinkedIn profile and a company website.

Uses the Apify "run-sync-get-dataset-items" endpoint, which runs an actor and
returns its dataset items in one synchronous HTTP call. Docs:
https://docs.apify.com/api/v2#/reference/actors/run-actor-synchronously-with-input-and-get-dataset-items
"""

import logging

import httpx

log = logging.getLogger("salescopilot.apify")

# Actor IDs. In the API URL, the "/" in an actor name is written as "~".
LINKEDIN_ACTOR = "harvestapi~linkedin-profile-scraper"
WEBSITE_ACTOR = "apify~website-content-crawler"

# Apify sync runs are capped server-side (~300s). Give httpx room to wait.
_TIMEOUT = httpx.Timeout(300.0)


def _run_actor(actor_id: str, token: str, run_input: dict) -> list[dict]:
    """Run an actor synchronously and return its dataset items (list of dicts)."""
    url = f"https://api.apify.com/v2/acts/{actor_id}/run-sync-get-dataset-items"
    resp = httpx.post(
        url,
        params={"token": token},
        json=run_input,
        timeout=_TIMEOUT,
    )
    resp.raise_for_status()
    items = resp.json()
    return items if isinstance(items, list) else []


def scrape_linkedin(profile_url: str, token: str) -> dict:
    """Scrape a single LinkedIn profile. Returns the first profile object, or {}."""
    run_input = {
        # "no email" mode is the cheapest; switch in the Apify console if you
        # need email enrichment.
        "profileScraperMode": "Profile details no email ($4 per 1k)",
        "urls": [profile_url],
    }
    items = _run_actor(LINKEDIN_ACTOR, token, run_input)
    if not items:
        log.warning("LinkedIn scraper returned no items for %s", profile_url)
        return {}
    return items[0]


def scrape_website(website_url: str, token: str, max_pages: int = 5) -> str:
    """Crawl a website and return its combined text content (truncated)."""
    run_input = {
        "startUrls": [{"url": website_url}],
        "maxCrawlPages": max_pages,
        "maxCrawlDepth": 1,
        "proxyConfiguration": {"useApifyProxy": True},
    }
    items = _run_actor(WEBSITE_ACTOR, token, run_input)
    if not items:
        log.warning("Website crawler returned no items for %s", website_url)
        return ""

    # Each item is one crawled page; prefer markdown, fall back to text.
    parts = []
    for page in items:
        content = page.get("markdown") or page.get("text") or ""
        url = page.get("url", "")
        if content:
            parts.append(f"## Page: {url}\n{content}")

    combined = "\n\n".join(parts)
    return _truncate(combined)


def _truncate(text: str, max_chars: int = 24000) -> str:
    """Keep payloads to Claude bounded. ~24k chars ≈ a few thousand tokens."""
    if len(text) <= max_chars:
        return text
    return text[:max_chars] + "\n\n[...content truncated...]"
