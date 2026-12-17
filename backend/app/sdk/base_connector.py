"""Hardened BaseConnector SDK owned by CloudEagle Security Engineering.

AI-generated connectors MUST subclass BaseConnector. The SDK owns:
1. Egress domain allowlisting & SSRF prevention (blocking localhost, RFC1918, link-local, metadata IPs)
2. HTTP method restriction (GET-only by default; DELETE/PUT/PATCH blocked)
3. Retry-After (429) & exponential backoff (5xx) + typed 401/403/404 errors
4. Hard pagination cap (max_pages / max_records) & cursor cycle guard
5. Structured JSON logging with automatic PII & secret redaction
"""

from __future__ import annotations

import ipaddress
import re
import socket
import time
from abc import ABC, abstractmethod
from datetime import datetime, timezone
from typing import Any, Callable, Optional
from urllib.parse import urljoin, urlparse

import httpx

from app.models.schemas import CanonicalUsageEvent, CanonicalUser


class ConnectorError(Exception):
    """Base exception for connector failures."""


class ConnectorSecurityError(ConnectorError):
    """Raised when SSRF, domain allowlist, or HTTP method policy is violated."""


class ConnectorAuthError(ConnectorError):
    """Raised on HTTP 401 or 403 authentication/authorization failures."""


class ConnectorNotFoundError(ConnectorError):
    """Raised on HTTP 404 resource not found."""


class ConnectorRateLimitError(ConnectorError):
    """Raised when HTTP 429 retries are exhausted."""


class ConnectorHttpError(ConnectorError):
    """Raised on non-recoverable HTTP errors."""


_BLOCKED_HOSTNAMES = {
    "localhost",
    "localhost.localdomain",
    "ip6-localhost",
    "ip6-loopback",
    "metadata",
    "metadata.google.internal",
    "169.254.169.254",
    "0.0.0.0",
}

_MUTATING_METHODS = {"DELETE", "PUT", "PATCH"}

_BEARER_RE = re.compile(r"(Bearer\s+)[A-Za-z0-9\-._~+/=]{4,}", re.IGNORECASE)
_JWT_RE = re.compile(r"eyJ[A-Za-z0-9_-]{6,}\.[A-Za-z0-9_-]{6,}\.[A-Za-z0-9_-]{2,}")
_KEY_VAL_RE = re.compile(
    r"((?:authorization|x-api-key|api_key|apikey|access_token|refresh_token|auth_token|token|secret|password)\s*[:=]\s*['\"]?)([^'\"\s,;}{]{4,})(['\"]?)",
    re.IGNORECASE,
)
_KNOWN_PREFIX_RE = re.compile(
    r"\b(?:sk-[A-Za-z0-9_-]{8,}|ghp_[A-Za-z0-9]{10,}|AIza[A-Za-z0-9_-]{12,}|xox[bp]-[A-Za-z0-9-]{10,}|AKIA[0-9A-Z]{12,})\b"
)
_EMAIL_RE = re.compile(r"\b([A-Za-z0-9._%+-])[A-Za-z0-9._%+-]*@([A-Za-z0-9.-]+\.[A-Za-z]{2,})\b")


def _is_forbidden_ip(ip_str: str) -> bool:
    """Return True if ip_str is private, loopback, link-local, multicast, or reserved."""
    try:
        ip_obj = ipaddress.ip_address(ip_str)
    except ValueError:
        return False
    if isinstance(ip_obj, ipaddress.IPv6Address) and ip_obj.ipv4_mapped is not None:
        if _is_forbidden_ip(str(ip_obj.ipv4_mapped)):
            return True
    return (
        ip_obj.is_private
        or ip_obj.is_loopback
        or ip_obj.is_link_local
        or ip_obj.is_multicast
        or ip_obj.is_reserved
        or ip_obj.is_unspecified
    )


class RedactingLogger:
    """Structured JSON logger that redacts secrets, tokens, auth headers, and email PII."""

    SENSITIVE_KEYS = {
        "authorization",
        "x-api-key",
        "api_key",
        "apikey",
        "token",
        "auth_token",
        "access_token",
        "refresh_token",
        "secret",
        "client_secret",
        "password",
    }

    def __init__(self, connector_name: str, secrets: Optional[list[str]] = None) -> None:
        self.connector_name = connector_name
        self._secrets: list[str] = []
        self.records: list[dict[str, Any]] = []
        if secrets:
            for s in secrets:
                self.register_secret(s)

    def register_secret(self, secret: Optional[str]) -> None:
        if secret and len(secret.strip()) >= 4 and secret not in self._secrets:
            self._secrets.append(secret)

    def redact_text(self, text: str) -> str:
        if not text:
            return text
        sanitized = text
        for secret in sorted(self._secrets, key=len, reverse=True):
            if secret in sanitized:
                sanitized = sanitized.replace(secret, "[REDACTED]")
        sanitized = _BEARER_RE.sub(r"\1[REDACTED]", sanitized)
        sanitized = _JWT_RE.sub("[REDACTED]", sanitized)
        sanitized = _KNOWN_PREFIX_RE.sub("[REDACTED]", sanitized)
        sanitized = _KEY_VAL_RE.sub(r"\1[REDACTED]\3", sanitized)
        sanitized = _EMAIL_RE.sub(r"\1***@\2", sanitized)
        return sanitized

    def _redact_value(self, value: Any, key_hint: str = "") -> Any:
        if key_hint.lower() in self.SENSITIVE_KEYS:
            return "[REDACTED]"
        if isinstance(value, str):
            return self.redact_text(value)
        if isinstance(value, dict):
            return {k: self._redact_value(v, str(k)) for k, v in value.items()}
        if isinstance(value, list):
            return [self._redact_value(item) for item in value]
        return value

    def log(self, level: str, message: str, **extra: Any) -> dict[str, Any]:
        entry: dict[str, Any] = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": level.upper(),
            "connector": self.connector_name,
            "message": self.redact_text(str(message)),
        }
        if extra:
            entry["context"] = self._redact_value(extra)
        self.records.append(entry)
        return entry

    def info(self, message: str, **extra: Any) -> dict[str, Any]:
        return self.log("INFO", message, **extra)

    def warning(self, message: str, **extra: Any) -> dict[str, Any]:
        return self.log("WARNING", message, **extra)

    def error(self, message: str, **extra: Any) -> dict[str, Any]:
        return self.log("ERROR", message, **extra)


class BaseConnector(ABC):
    """Hardened base class for all CloudEagle AI-generated SaaS connectors."""

    def __init__(
        self,
        base_url: str,
        allowed_domains: list[str],
        auth_token: Optional[str] = None,
        max_pages: int = 2,
        max_records: int = 25,
        allowed_methods: Optional[set[str]] = None,
        transport: Optional[httpx.BaseTransport] = None,
        timeout: float = 10.0,
        max_retries: int = 3,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.allowed_domains = [d.strip().lower().rstrip(".") for d in allowed_domains if d.strip()]
        self._auth_token = auth_token
        self.max_pages = max(1, max_pages)
        self.max_records = max(1, max_records)
        self.allowed_methods = {m.upper() for m in (allowed_methods or {"GET"})} - _MUTATING_METHODS
        if not self.allowed_methods:
            self.allowed_methods = {"GET"}
        self._transport = transport
        self._timeout = timeout
        self._max_retries = max_retries

        self.pages_fetched: int = 0
        self.retries_triggered: int = 0

        self.logger = RedactingLogger(
            connector_name=self.__class__.__name__,
            secrets=[auth_token] if auth_token else [],
        )
        self._client = httpx.Client(
            transport=self._transport,
            timeout=self._timeout,
            follow_redirects=False,
        )

    def close(self) -> None:
        self._client.close()

    def get_auth_headers(self) -> dict[str, str]:
        """Default Bearer auth header; subclasses may override for custom header schemes."""
        if not self._auth_token:
            return {}
        return {"Authorization": f"Bearer {self._auth_token}"}

    def validate_method(self, method: str) -> str:
        upper = method.strip().upper()
        if upper in _MUTATING_METHODS:
            self.logger.error("Blocked mutating HTTP method", method=upper)
            raise ConnectorSecurityError(
                f"HTTP method '{upper}' is permanently blocked by CloudEagle SDK policy."
            )
        if upper not in self.allowed_methods:
            self.logger.error("Blocked non-allowlisted HTTP method", method=upper)
            raise ConnectorSecurityError(
                f"HTTP method '{upper}' is not permitted; allowed={sorted(self.allowed_methods)}."
            )
        return upper

    def validate_url(self, path_or_url: str) -> str:
        """Resolve URL against base_url and enforce SSRF & domain allowlist checks."""
        if path_or_url.startswith("/"):
            full_url = f"{self.base_url}{path_or_url}"
        elif "://" not in path_or_url:
            full_url = urljoin(f"{self.base_url}/", path_or_url)
        else:
            full_url = path_or_url

        parsed = urlparse(full_url)
        if parsed.scheme.lower() not in {"https", "http"}:
            raise ConnectorSecurityError(f"Unsupported URL scheme '{parsed.scheme}'.")
        if parsed.scheme.lower() == "http" and self._transport is None:
            raise ConnectorSecurityError("Plaintext HTTP egress is forbidden outside mock sandbox.")

        hostname = (parsed.hostname or "").strip().lower().rstrip(".")
        if not hostname:
            raise ConnectorSecurityError(f"URL missing valid hostname: {full_url}")

        if hostname in _BLOCKED_HOSTNAMES or _is_forbidden_ip(hostname):
            self.logger.error("SSRF target blocked", target_host=hostname)
            raise ConnectorSecurityError(
                f"SSRF protection blocked access to restricted host '{hostname}'."
            )

        if not self.allowed_domains:
            raise ConnectorSecurityError("allowed_domains is empty; egress denied by default.")

        domain_ok = False
        for allowed in self.allowed_domains:
            if allowed == "*" or not allowed:
                continue
            if hostname == allowed or hostname.endswith(f".{allowed}"):
                domain_ok = True
                break

        if not domain_ok:
            self.logger.error("Egress domain blocked", target_host=hostname)
            raise ConnectorSecurityError(
                f"Domain '{hostname}' is not in allowed_domains {self.allowed_domains}."
            )

        # In live network mode (no mock transport), also guard against DNS rebinding to private IPs.
        if self._transport is None:
            try:
                infos = socket.getaddrinfo(hostname, parsed.port or 443, type=socket.SOCK_STREAM)
                for info in infos:
                    resolved_ip = info[4][0]
                    if _is_forbidden_ip(resolved_ip):
                        raise ConnectorSecurityError(
                            f"DNS resolved '{hostname}' to restricted IP '{resolved_ip}'."
                        )
            except socket.gaierror:
                # Let httpx handle unreachable host errors cleanly if DNS lookup fails.
                pass

        return full_url

    def http_request(
        self,
        method: str,
        path_or_url: str,
        params: Optional[dict[str, Any]] = None,
        headers: Optional[dict[str, str]] = None,
        json_body: Optional[dict[str, Any]] = None,
    ) -> dict[str, Any]:
        """Execute an allowlisted HTTP request with Retry-After and backoff handling."""
        checked_method = self.validate_method(method)
        checked_url = self.validate_url(path_or_url)

        merged_headers: dict[str, str] = {
            "Accept": "application/json",
            "User-Agent": "CloudEagle-Integration-SDK/1.0",
        }
        merged_headers.update(self.get_auth_headers())
        if headers:
            merged_headers.update(headers)

        attempt = 0
        while True:
            attempt += 1
            self.logger.info(
                "Dispatching API request",
                method=checked_method,
                url=checked_url,
                attempt=attempt,
                authorization=merged_headers.get("Authorization", "none"),
            )
            try:
                response = self._client.request(
                    method=checked_method,
                    url=checked_url,
                    params=params,
                    headers=merged_headers,
                    json=json_body if checked_method == "POST" else None,
                )
            except httpx.HTTPError as exc:
                if attempt <= self._max_retries:
                    self.retries_triggered += 1
                    wait_s = min(0.05 * (2 ** (attempt - 1)), 2.0)
                    self.logger.warning(
                        "Transient transport error; retrying",
                        error=str(exc),
                        wait_seconds=wait_s,
                    )
                    time.sleep(wait_s)
                    continue
                raise ConnectorHttpError(f"Transport error after retries: {exc}") from exc

            status = response.status_code

            if status == 429:
                retry_after_raw = response.headers.get("Retry-After", "0.05")
                try:
                    retry_after = float(retry_after_raw)
                except ValueError:
                    retry_after = 0.05
                clamped_wait = max(0.01, min(retry_after, 5.0))
                if attempt <= self._max_retries:
                    self.retries_triggered += 1
                    self.logger.warning(
                        "Rate limited (429); honoring Retry-After",
                        retry_after=clamped_wait,
                        attempt=attempt,
                    )
                    time.sleep(clamped_wait)
                    continue
                raise ConnectorRateLimitError("HTTP 429 rate limit retries exhausted.")

            if 500 <= status <= 599:
                if attempt <= self._max_retries:
                    self.retries_triggered += 1
                    wait_s = min(0.05 * (2 ** (attempt - 1)), 2.0)
                    self.logger.warning(
                        "Server error (5xx); exponential backoff retry",
                        status_code=status,
                        wait_seconds=wait_s,
                    )
                    time.sleep(wait_s)
                    continue
                raise ConnectorHttpError(f"Upstream server error HTTP {status}.")

            if status in (401, 403):
                self.logger.error("Authentication/authorization failed", status_code=status)
                raise ConnectorAuthError(
                    f"Authentication failed with HTTP {status}. Verify scoped read-only credentials."
                )

            if status == 404:
                self.logger.warning("Endpoint returned 404 Not Found", url=checked_url)
                raise ConnectorNotFoundError(f"Resource not found (HTTP 404): {checked_url}")

            if status >= 400:
                raise ConnectorHttpError(f"HTTP {status}: {response.text[:200]}")

            if not response.content:
                return {}
            return response.json()

    def paginate(
        self,
        fetch_page_fn: Callable[[Optional[str]], tuple[list[Any], Optional[str]]],
    ) -> list[Any]:
        """Safely iterate paginated endpoints with hard max_pages, max_records, and cycle caps."""
        results: list[Any] = []
        cursor: Optional[str] = None
        seen_cursors: set[str] = set()
        pages_in_call = 0

        while pages_in_call < self.max_pages and len(results) < self.max_records:
            pages_in_call += 1
            self.pages_fetched += 1
            items, next_cursor = fetch_page_fn(cursor)
            if not items:
                break
            remaining = self.max_records - len(results)
            results.extend(items[:remaining])

            if not next_cursor or len(results) >= self.max_records:
                break
            if next_cursor in seen_cursors:
                self.logger.warning("Detected pagination cursor loop; terminating safely")
                break
            seen_cursors.add(next_cursor)
            cursor = next_cursor

        if pages_in_call >= self.max_pages:
            self.logger.info(
                "Reached pagination safety cap",
                max_pages=self.max_pages,
                records_collected=len(results),
            )
        return results

    @abstractmethod
    def fetch_users(self) -> list[CanonicalUser]:
        """Fetch and map SaaS users to CloudEagle CanonicalUser records."""

    @abstractmethod
    def fetch_usage(self) -> list[CanonicalUsageEvent]:
        """Fetch and map SaaS usage activity to CanonicalUsageEvent records."""
