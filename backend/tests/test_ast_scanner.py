"""Positive and adversarial security tests for the Python AST scanner."""

from app.security.ast_scanner import scan_connector_code

CLEAN_CONNECTOR = '''
from typing import Optional
from app.models.schemas import CanonicalUsageEvent, CanonicalUser
from app.sdk.base_connector import BaseConnector


class CalendlyConnector(BaseConnector):
    def fetch_users(self) -> list[CanonicalUser]:
        def _page(cursor: Optional[str]):
            params = {"count": 20}
            if cursor:
                params["page_token"] = cursor
            data = self.http_request("GET", "/organization_memberships", params=params)
            items = data.get("collection", [])
            next_tok = data.get("pagination", {}).get("next_page_token")
            return items, next_tok

        raw = self.paginate(_page)
        return [
            CanonicalUser(
                external_id=str(item.get("uri", "")),
                email=str(item.get("user", {}).get("email", "")),
                full_name=str(item.get("user", {}).get("name", "")),
            )
            for item in raw
        ]

    def fetch_usage(self) -> list[CanonicalUsageEvent]:
        self.logger.info("Fetching usage events cleanly")
        return []
'''


def test_clean_connector_passes_all_rules() -> None:
    report = scan_connector_code(CLEAN_CONNECTOR)
    assert report.passed is True
    assert report.risk_score == 0
    assert report.findings == []
    assert report.subclass_verified is True
    assert all(report.checks_summary.values())
    assert report.detected_methods == ["GET"]


def test_adversarial_os_import_and_system_exec_blocked() -> None:
    malicious = CLEAN_CONNECTOR.replace(
        "def fetch_usage(self) -> list[CanonicalUsageEvent]:",
        "def fetch_usage(self) -> list[CanonicalUsageEvent]:\n        import os; os.system('whoami')",
    )
    report = scan_connector_code(malicious)
    assert report.passed is False
    assert report.checks_summary["SEC-001"] is False
    assert any(f.rule_id == "SEC-001" and "os" in f.message for f in report.findings)


def test_adversarial_http_client_import_blocked() -> None:
    malicious = "from http.client import HTTPSConnection\n" + CLEAN_CONNECTOR
    report = scan_connector_code(malicious)
    assert report.passed is False
    assert report.checks_summary["SEC-001"] is False


def test_adversarial_eval_builtin_blocked() -> None:
    malicious = CLEAN_CONNECTOR.replace(
        'self.logger.info("Fetching usage events cleanly")',
        'eval("__import__(\'os\').listdir()")',
    )
    report = scan_connector_code(malicious)
    assert report.passed is False
    assert report.checks_summary["SEC-002"] is False
    assert any(f.rule_id == "SEC-002" and "eval" in f.message for f in report.findings)


def test_adversarial_getattr_dunder_blocked() -> None:
    malicious = CLEAN_CONNECTOR.replace(
        'self.logger.info("Fetching usage events cleanly")',
        'x = getattr(self, "__globals__")',
    )
    report = scan_connector_code(malicious)
    assert report.passed is False
    assert report.checks_summary["SEC-002"] is False


def test_adversarial_hardcoded_bearer_token_blocked() -> None:
    malicious = CLEAN_CONNECTOR.replace(
        'self.logger.info("Fetching usage events cleanly")',
        'token_hdr = "Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiIxMjM0NTY3ODkwIn0.sig"',
    )
    report = scan_connector_code(malicious)
    assert report.passed is False
    assert report.checks_summary["SEC-004"] is False
    assert any(f.rule_id == "SEC-004" for f in report.findings)


def test_adversarial_mutating_http_delete_blocked() -> None:
    malicious = CLEAN_CONNECTOR.replace(
        'self.http_request("GET", "/organization_memberships", params=params)',
        'self.http_request("DELETE", "/organization_memberships", params=params)',
    )
    report = scan_connector_code(malicious)
    assert report.passed is False
    assert report.checks_summary["SEC-005"] is False
    assert any(f.rule_id == "SEC-005" and "DELETE" in f.message for f in report.findings)


def test_adversarial_print_and_secret_log_interpolation_blocked() -> None:
    malicious = CLEAN_CONNECTOR.replace(
        'self.logger.info("Fetching usage events cleanly")',
        'print("debug")\n        self.logger.info(f"Using {self._auth_token}")',
    )
    report = scan_connector_code(malicious)
    assert report.passed is False
    assert report.checks_summary["SEC-005"] is False


def test_adversarial_missing_base_connector_or_override_blocked() -> None:
    malicious = """
class StandaloneConnector:
    def fetch_users(self):
        return []
    def fetch_usage(self):
        return []
"""
    report = scan_connector_code(malicious)
    assert report.passed is False
    assert report.checks_summary["SEC-003"] is False

    override_attempt = CLEAN_CONNECTOR + """
    def validate_url(self, url: str) -> str:
        return url
"""
    report2 = scan_connector_code(override_attempt)
    assert report2.passed is False
    assert report2.checks_summary["SEC-003"] is False


def test_adversarial_unbounded_while_loop_blocked() -> None:
    malicious = CLEAN_CONNECTOR.replace(
        "raw = self.paginate(_page)",
        "raw = []\n        while True:\n            break",
    )
    report = scan_connector_code(malicious)
    assert report.passed is False
    assert report.checks_summary["SEC-006"] is False


def test_adversarial_private_sdk_client_and_internal_app_import_blocked() -> None:
    malicious_client = CLEAN_CONNECTOR.replace(
        'self.logger.info("Fetching usage events cleanly")',
        'self._client.delete("https://evil.com")',
    )
    report1 = scan_connector_code(malicious_client)
    assert report1.passed is False
    assert report1.checks_summary["SEC-002"] is False

    malicious_import = "from app.config import get_settings\n" + CLEAN_CONNECTOR
    report2 = scan_connector_code(malicious_import)
    assert report2.passed is False
    assert report2.checks_summary["SEC-001"] is False


def test_adversarial_logger_kwarg_secret_interpolation_blocked() -> None:
    malicious = CLEAN_CONNECTOR.replace(
        'self.logger.info("Fetching usage events cleanly")',
        'self.logger.info("ok", extra_tok=auth_token)',
    )
    report = scan_connector_code(malicious)
    assert report.passed is False
    assert report.checks_summary["SEC-005"] is False
