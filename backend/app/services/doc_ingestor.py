"""API documentation ingestion service with SSRF protection and Calendly snapshot fallback."""

from __future__ import annotations

import ipaddress
import json
import re
from html import unescape
from urllib.parse import urlparse

import httpx

from app.models.schemas import DocIngestRequest, DocIngestResponse
from app.sdk.base_connector import _BLOCKED_HOSTNAMES, _is_forbidden_ip

CALENDLY_DOCS_URL = "https://developer.calendly.com/api-docs/4b402d5ab3edd-calendly-developer"

CALENDLY_OPENAPI_SNAPSHOT = """# Calendly API v2: Official Developer Reference Snapshot
Base URL: https://api.calendly.com
Authentication: OAuth 2.0 Bearer Token or Personal Access Token (Header: `Authorization: Bearer <token>`)
Required Read-Only Scopes: `default`, `users:read`, `organization_memberships:read`, `scheduled_events:read`
Pagination: Cursor-based using `page_token` query parameter and `count` (1-100); response returns `pagination.next_page_token`.
Rate Limits: Standard tier 100 req/min; HTTP 429 includes `Retry-After` header in seconds.

## Endpoints

### 1. GET /users/me
Description: Returns basic information about the authenticated user and their `current_organization` URI.
Response fields:
- `resource.uri`: User URI
- `resource.name`: Full display name
- `resource.email`: Primary email address
- `resource.current_organization`: Organization URI needed for organization-wide queries

### 2. GET /organization_memberships
Description: Lists all users belonging to the organization (used for CloudEagle SaaS license inventory).
Query Parameters:
- `organization` (string, optional/recommended): Organization URI
- `count` (integer, default 20, max 100): Number of rows per page
- `page_token` (string, optional): Cursor for next page
Response fields:
- `collection[].uri`: Membership URI
- `collection[].role`: Role (`owner`, `admin`, `user`)
- `collection[].user.uri`: User URI
- `collection[].user.name`: Full name
- `collection[].user.email`: Email address
- `collection[].updated_at`: Last membership update timestamp
- `pagination.next_page_token`: Cursor token for next page (null when done)

### 3. GET /scheduled_events
Description: Lists scheduled Calendly events across the organization (used for CloudEagle 30-day usage & active license detection).
Query Parameters:
- `organization` (string, optional): Organization URI
- `status` (string, optional): `active` or `canceled`
- `count` (integer, default 20, max 100): Number of events per page
- `page_token` (string, optional): Cursor for next page
Response fields:
- `collection[].uri`: Event URI
- `collection[].name`: Event title (e.g. "Product Discovery Call")
- `collection[].status`: Event status (`active` / `canceled`)
- `collection[].start_time`: ISO-8601 UTC start timestamp
- `collection[].end_time`: ISO-8601 UTC end timestamp
- `collection[].event_memberships[].user`: Host user URI
- `collection[].event_memberships[].user_email`: Host user email
- `pagination.next_page_token`: Cursor token for next page
"""

_ENDPOINT_RE = re.compile(r"\b(?:GET|POST)\s+/[A-Za-z0-9_/{}/.-]+")


def _validate_doc_url(url: str) -> None:
    parsed = urlparse(url.strip())
    if parsed.scheme.lower() not in {"http", "https"}:
        raise ValueError("Documentation URL must use http:// or https://.")
    host = (parsed.hostname or "").lower().strip().rstrip(".")
    if not host or host in _BLOCKED_HOSTNAMES or _is_forbidden_ip(host):
        raise ValueError(f"Blocked restricted documentation host '{host}'.")


def _html_to_text(html: str) -> str:
    cleaned = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", html, flags=re.IGNORECASE | re.DOTALL)
    cleaned = re.sub(r"<[^>]+>", " ", cleaned)
    cleaned = unescape(cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned


def _infer_app_name(url: str | None, text: str) -> str:
    if url:
        host = (urlparse(url).hostname or "").lower()
        if "calendly" in host or "calendly" in url.lower():
            return "Calendly"
        parts = [p for p in host.split(".") if p not in {"www", "developer", "developers", "docs", "api", "com", "io", "org"}]
        if parts:
            return parts[0].replace("-", " ").title()
    m = re.search(r"^#\s+([A-Za-z0-9 _-]{2,40})", text, re.MULTILINE)
    if m:
        return m.group(1).strip().split()[0]
    return "CustomSaaS"


def _count_endpoints(text: str) -> int:
    matches = set(_ENDPOINT_RE.findall(text))
    if matches:
        return len(matches)
    try:
        parsed = json.loads(text)
        if isinstance(parsed, dict) and isinstance(parsed.get("paths"), dict):
            return len(parsed["paths"])
    except Exception:
        pass
    path_candidates = {
        p for p in re.findall(r"(?<![A-Za-z0-9.])/(?:v\d+/)?[a-z][a-z0-9_/-]{2,}", text)
        if not p.endswith((".txt", ".md", ".html", ".js", ".css", ".png", ".svg"))
    }
    return max(1, len(path_candidates))


def ingest_documentation(req: DocIngestRequest) -> DocIngestResponse:
    """Ingest API documentation from raw text, preset, or live URL."""
    if req.raw_text and req.raw_text.strip():
        text = req.raw_text.strip()
        fmt = "openapi_json" if text.lstrip().startswith("{") else "markdown_or_text"
        app_name = _infer_app_name(req.url, text)
        return DocIngestResponse(
            app_name=app_name,
            source_url=req.url,
            source_mode="raw_text_input",
            detected_format=fmt,
            endpoints_discovered=_count_endpoints(text),
            content_excerpt=text[:600],
            full_text=text,
        )

    is_calendly = (req.preset or "").lower() == "calendly" or (
        bool(req.url) and "calendly" in (req.url or "").lower()
    )
    target_url = (req.url or "").strip() or (CALENDLY_DOCS_URL if is_calendly else "")

    if not target_url:
        raise ValueError("Provide a documentation URL, preset, or raw OpenAPI/Markdown text.")

    _validate_doc_url(target_url)

    live_text = ""
    live_fmt = "html"
    live_usable = False

    try:
        with httpx.Client(timeout=5.0, follow_redirects=False) as client:
            resp = client.get(
                target_url,
                headers={"User-Agent": "CloudEagle-DocIngestor/1.0"},
            )
            if resp.is_redirect and resp.headers.get("location"):
                redirect_target = resp.headers["location"]
                if redirect_target.startswith("/"):
                    parsed_orig = urlparse(target_url)
                    redirect_target = f"{parsed_orig.scheme}://{parsed_orig.netloc}{redirect_target}"
                _validate_doc_url(redirect_target)
                resp = client.get(
                    redirect_target,
                    headers={"User-Agent": "CloudEagle-DocIngestor/1.0"},
                )
            if resp.status_code == 200 and resp.text:
                ctype = resp.headers.get("content-type", "").lower()
                if "json" in ctype or resp.text.lstrip().startswith("{"):
                    live_fmt = "openapi_json"
                    live_text = resp.text[:40000]
                    live_usable = True
                elif "yaml" in ctype or "markdown" in ctype or "text/plain" in ctype:
                    live_fmt = "markdown_or_yaml"
                    live_text = resp.text[:40000]
                    live_usable = True
                else:
                    extracted = _html_to_text(resp.text)
                    # Require concrete REST endpoint paths/schemas, not just overview HTML or navigation links
                    has_concrete_paths = bool(
                        re.search(r"\b(?:GET|POST)\s+/[a-z0-9_/{}/.-]+", extracted)
                        or (
                            "/organization_memberships" in extracted.lower()
                            and "/scheduled_events" in extracted.lower()
                        )
                        or '"openapi"' in extracted.lower()
                    )
                    if len(extracted) > 400 and has_concrete_paths:
                        live_fmt = "html_extracted"
                        live_text = extracted[:40000]
                        live_usable = True
    except httpx.HTTPError:
        live_usable = False

    if live_usable:
        app_name = _infer_app_name(target_url, live_text)
        return DocIngestResponse(
            app_name=app_name,
            source_url=target_url,
            source_mode="live_fetch",
            detected_format=live_fmt,
            endpoints_discovered=_count_endpoints(live_text),
            content_excerpt=live_text[:600],
            full_text=live_text,
        )

    if is_calendly:
        return DocIngestResponse(
            app_name="Calendly",
            source_url=target_url,
            source_mode="cached_openapi_snapshot",
            detected_format="openapi_markdown_snapshot",
            endpoints_discovered=_count_endpoints(CALENDLY_OPENAPI_SNAPSHOT),
            content_excerpt=CALENDLY_OPENAPI_SNAPSHOT[:600],
            full_text=CALENDLY_OPENAPI_SNAPSHOT,
        )

    raise ValueError(
        f"Unable to extract structured API endpoints from '{target_url}'. "
        "The site may require JavaScript rendering or block automated crawlers. "
        "Please paste the OpenAPI JSON/YAML or Markdown API reference directly."
    )
