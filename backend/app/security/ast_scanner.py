"""Python AST Static Security & Policy Scanner for AI-generated connectors.

Enforces rules SEC-001 through SEC-006 before any connector code may execute
even inside the sandbox.
"""

from __future__ import annotations

import ast
import math
import re
from collections import Counter

from app.models.schemas import AstFinding, SecurityAuditReport

BLOCKED_IMPORT_ROOTS = {
    "os",
    "sys",
    "subprocess",
    "socket",
    "shutil",
    "pickle",
    "ctypes",
    "importlib",
    "requests",
    "urllib",
    "http",
    "pathlib",
    "tempfile",
    "multiprocessing",
    "threading",
    "pty",
    "builtins",
    "marshal",
    "shelve",
    "webbrowser",
    "ftplib",
    "telnetlib",
    "smtplib",
    "sqlite3",
    "aiohttp",
}

ALLOWED_IMPORT_ROOTS = {
    "__future__",
    "typing",
    "datetime",
    "re",
    "json",
    "math",
    "collections",
    "dataclasses",
    "enum",
    "itertools",
    "functools",
    "time",
    "app",
    "pydantic",
}

BLOCKED_BUILTINS = {
    "eval",
    "exec",
    "compile",
    "__import__",
    "open",
    "globals",
    "locals",
    "vars",
    "breakpoint",
    "input",
    "memoryview",
}

DANGEROUS_DUNDERS = {
    "__subclasses__",
    "__globals__",
    "__builtins__",
    "__code__",
    "__closure__",
    "__import__",
    "__mro__",
    "__bases__",
}

FORBIDDEN_SDK_PRIVATE_ATTRS = {
    "_client",
    "_auth_token",
    "_transport",
    "_secrets",
    "_max_retries",
}

ALLOWED_APP_IMPORT_MODULES = {
    "app.sdk.base_connector",
    "app.models.schemas",
}

FORBIDDEN_SDK_OVERRIDES = {
    "validate_url",
    "validate_method",
    "http_request",
    "paginate",
    "close",
}

MUTATING_HTTP_METHODS = {"DELETE", "PUT", "PATCH"}

SECRET_VALUE_PATTERNS = [
    re.compile(r"Bearer\s+[A-Za-z0-9\-._~+/=]{8,}", re.IGNORECASE),
    re.compile(r"eyJ[A-Za-z0-9_-]{6,}\.[A-Za-z0-9_-]{6,}"),
    re.compile(r"\b(?:sk-|pk_live_|rk_live_|ghp_|gho_|AIza|xox[bp]-|AKIA)[A-Za-z0-9_-]{8,}\b"),
]

SENSITIVE_VAR_NAMES = re.compile(
    r"(api_key|apikey|secret|password|auth_token|access_token|refresh_token|bearer_token|client_secret|private_key)",
    re.IGNORECASE,
)


def _shannon_entropy(text: str) -> float:
    if not text:
        return 0.0
    counts = Counter(text)
    length = len(text)
    return -sum((c / length) * math.log2(c / length) for c in counts.values())


def _looks_like_high_entropy_secret(value: str) -> bool:
    if len(value) < 24 or " " in value:
        return False
    lowered = value.lower()
    if lowered.startswith(("http://", "https://", "/", "bearer ")):
        return False
    # Ignore typical snake_case / camelCase / path identifiers
    if re.fullmatch(r"[a-z0-9_./:-]+", value):
        return False
    has_upper = any(c.isupper() for c in value)
    has_lower = any(c.islower() for c in value)
    has_digit = any(c.isdigit() for c in value)
    return (has_upper and has_lower and has_digit) and _shannon_entropy(value) >= 3.8


def _get_line_snippet(lines: list[str], lineno: int) -> str:
    if 1 <= lineno <= len(lines):
        return lines[lineno - 1].strip()[:140]
    return ""


def _resolve_dotted_name(node: ast.AST) -> str:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        parent = _resolve_dotted_name(node.value)
        return f"{parent}.{node.attr}" if parent else node.attr
    return ""


class _SecurityAstVisitor(ast.NodeVisitor):
    def __init__(self, lines: list[str]) -> None:
        self.lines = lines
        self.findings: list[AstFinding] = []
        self.connector_classes: list[str] = []
        self.defined_methods: set[str] = set()
        self.detected_http_methods: set[str] = set()
        self.has_pagination_guard: bool = False
        self.uses_paginate_helper: bool = False

    def _add(
        self,
        rule_id: str,
        severity: str,
        lineno: int,
        message: str,
    ) -> None:
        self.findings.append(
            AstFinding(
                rule_id=rule_id,
                severity=severity,  # type: ignore[arg-type]
                line=lineno,
                message=message,
                snippet=_get_line_snippet(self.lines, lineno),
            )
        )

    def visit_Import(self, node: ast.Import) -> None:
        for alias in node.names:
            root = alias.name.split(".")[0]
            if root in BLOCKED_IMPORT_ROOTS:
                self._add(
                    "SEC-001",
                    "CRITICAL",
                    node.lineno,
                    f"Blocked dangerous module import '{alias.name}'.",
                )
            elif root == "app" and alias.name not in ALLOWED_APP_IMPORT_MODULES:
                self._add(
                    "SEC-001",
                    "CRITICAL",
                    node.lineno,
                    f"Import of internal module '{alias.name}' is forbidden.",
                )
            elif root not in ALLOWED_IMPORT_ROOTS:
                self._add(
                    "SEC-001",
                    "HIGH",
                    node.lineno,
                    f"Unapproved module import '{alias.name}' outside SDK allowlist.",
                )
        self.generic_visit(node)

    def visit_ImportFrom(self, node: ast.ImportFrom) -> None:
        module = node.module or ""
        root = module.split(".")[0] if module else ""
        if root in BLOCKED_IMPORT_ROOTS:
            self._add(
                "SEC-001",
                "CRITICAL",
                node.lineno,
                f"Blocked dangerous import from '{module}'.",
            )
        elif root == "app" and module not in ALLOWED_APP_IMPORT_MODULES:
            self._add(
                "SEC-001",
                "CRITICAL",
                node.lineno,
                f"Import from internal module '{module}' is forbidden; only SDK & schemas allowed.",
            )
        elif root and root not in ALLOWED_IMPORT_ROOTS:
            self._add(
                "SEC-001",
                "HIGH",
                node.lineno,
                f"Unapproved import from '{module}' outside SDK allowlist.",
            )
        self.generic_visit(node)

    def visit_ClassDef(self, node: ast.ClassDef) -> None:
        is_base_connector = False
        for base in node.bases:
            name = _resolve_dotted_name(base)
            if name == "BaseConnector" or name.endswith(".BaseConnector"):
                is_base_connector = True
        if is_base_connector:
            self.connector_classes.append(node.name)
            for item in node.body:
                if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    self.defined_methods.add(item.name)
                    if item.name in FORBIDDEN_SDK_OVERRIDES:
                        self._add(
                            "SEC-003",
                            "CRITICAL",
                            item.lineno,
                            f"Connector must not override hardened SDK method '{item.name}'.",
                        )
        self.generic_visit(node)

    def visit_Attribute(self, node: ast.Attribute) -> None:
        if node.attr in DANGEROUS_DUNDERS or node.attr in FORBIDDEN_SDK_PRIVATE_ATTRS:
            self._add(
                "SEC-002",
                "CRITICAL",
                node.lineno,
                f"Blocked access to protected attribute '{node.attr}'.",
            )
        if node.attr == "max_pages":
            self.has_pagination_guard = True
        self.generic_visit(node)

    def visit_Call(self, node: ast.Call) -> None:
        dotted = _resolve_dotted_name(node.func)

        # SEC-002: Dangerous builtins
        if isinstance(node.func, ast.Name) and node.func.id in BLOCKED_BUILTINS:
            self._add(
                "SEC-002",
                "CRITICAL",
                node.lineno,
                f"Blocked dangerous builtin '{node.func.id}()'.",
            )

        # SEC-002: getattr accessing dunder attributes
        if isinstance(node.func, ast.Name) and node.func.id == "getattr" and len(node.args) >= 2:
            attr_arg = node.args[1]
            if isinstance(attr_arg, ast.Constant) and isinstance(attr_arg.value, str):
                if attr_arg.value.startswith("__"):
                    self._add(
                        "SEC-002",
                        "CRITICAL",
                        node.lineno,
                        f"Blocked getattr() access to dunder attribute '{attr_arg.value}'.",
                    )

        # SEC-005: Forbidden print()
        if isinstance(node.func, ast.Name) and node.func.id == "print":
            self._add(
                "SEC-005",
                "MEDIUM",
                node.lineno,
                "Direct print() is forbidden; use self.logger for redacted structured logs.",
            )

        # Track SDK pagination helper
        if dotted.endswith(".paginate") or dotted == "self.paginate":
            self.uses_paginate_helper = True
            self.has_pagination_guard = True

        # SEC-005: Check HTTP method calls on self.http_request or direct .delete/.put/.patch
        if dotted.endswith(".http_request"):
            method_val = None
            if node.args and isinstance(node.args[0], ast.Constant) and isinstance(node.args[0].value, str):
                method_val = node.args[0].value.strip().upper()
            for kw in node.keywords:
                if kw.arg == "method" and isinstance(kw.value, ast.Constant) and isinstance(kw.value.value, str):
                    method_val = kw.value.value.strip().upper()
            if method_val:
                self.detected_http_methods.add(method_val)
                if method_val in MUTATING_HTTP_METHODS:
                    self._add(
                        "SEC-005",
                        "CRITICAL",
                        node.lineno,
                        f"Mutating HTTP method '{method_val}' is forbidden in generated connectors.",
                    )
            else:
                self._add(
                    "SEC-005",
                    "HIGH",
                    node.lineno,
                    "http_request() must pass a static string literal HTTP method.",
                )

        if isinstance(node.func, ast.Attribute) and node.func.attr.lower() in {"delete", "put", "patch"}:
            if dotted not in {"self.logger.delete"}:
                self._add(
                    "SEC-005",
                    "CRITICAL",
                    node.lineno,
                    f"Direct mutating call '.{node.func.attr}()' is forbidden.",
                )

        # SEC-005: Check unsafe secret interpolation in logger calls (positional & keyword args)
        if "logger." in dotted:
            for arg in list(node.args) + [kw.value for kw in node.keywords]:
                if self._contains_sensitive_interpolation(arg):
                    self._add(
                        "SEC-005",
                        "HIGH",
                        node.lineno,
                        "Unsafe interpolation of auth token/secret into logger message.",
                    )

        self.generic_visit(node)

    def _contains_sensitive_interpolation(self, node: ast.AST) -> bool:
        for child in ast.walk(node):
            if isinstance(child, ast.Name) and SENSITIVE_VAR_NAMES.search(child.id):
                return True
            if isinstance(child, ast.Attribute) and SENSITIVE_VAR_NAMES.search(child.attr):
                return True
        return False

    def visit_Assign(self, node: ast.Assign) -> None:
        if isinstance(node.value, ast.Constant) and isinstance(node.value.value, str):
            val = node.value.value
            for target in node.targets:
                target_name = _resolve_dotted_name(target)
                if SENSITIVE_VAR_NAMES.search(target_name) and len(val) >= 8 and val != "[REDACTED]":
                    self._add(
                        "SEC-004",
                        "CRITICAL",
                        node.lineno,
                        f"Potential hardcoded credential assigned to '{target_name}'.",
                    )
        self.generic_visit(node)

    def visit_Constant(self, node: ast.Constant) -> None:
        if isinstance(node.value, str):
            val = node.value
            for pattern in SECRET_VALUE_PATTERNS:
                if pattern.search(val):
                    self._add(
                        "SEC-004",
                        "CRITICAL",
                        node.lineno,
                        "Hardcoded Bearer token, JWT, or API secret literal detected.",
                    )
                    break
            else:
                if _looks_like_high_entropy_secret(val):
                    self._add(
                        "SEC-004",
                        "HIGH",
                        node.lineno,
                        "High-entropy literal resembling a hardcoded secret detected.",
                    )
        self.generic_visit(node)

    def visit_While(self, node: ast.While) -> None:
        loop_text = ast.unparse(node) if hasattr(ast, "unparse") else ""
        has_guard = "max_pages" in loop_text or "self.max_pages" in loop_text
        if has_guard:
            self.has_pagination_guard = True
        else:
            self._add(
                "SEC-006",
                "HIGH",
                node.lineno,
                "Unbounded while loop detected without explicit max_pages safety guard.",
            )
        self.generic_visit(node)


def scan_connector_code(code: str) -> SecurityAuditReport:
    """Parse and statically analyze connector Python code against SEC-001..SEC-006."""
    lines = code.splitlines()
    try:
        tree = ast.parse(code)
    except SyntaxError as exc:
        finding = AstFinding(
            rule_id="SEC-000",
            severity="CRITICAL",
            line=exc.lineno or 1,
            message=f"Python SyntaxError: {exc.msg}",
            snippet=_get_line_snippet(lines, exc.lineno or 1),
        )
        return SecurityAuditReport(
            passed=False,
            risk_score=100,
            findings=[finding],
            checks_summary={
                "SEC-001": False,
                "SEC-002": False,
                "SEC-003": False,
                "SEC-004": False,
                "SEC-005": False,
                "SEC-006": False,
            },
            detected_methods=[],
            subclass_verified=False,
        )

    visitor = _SecurityAstVisitor(lines)
    visitor.visit(tree)

    # SEC-003: Verify BaseConnector subclass + required methods
    subclass_ok = bool(visitor.connector_classes)
    if not subclass_ok:
        visitor._add(
            "SEC-003",
            "CRITICAL",
            1,
            "Connector must define a class inheriting from BaseConnector.",
        )
    else:
        for required_method in ("fetch_users", "fetch_usage"):
            if required_method not in visitor.defined_methods:
                visitor._add(
                    "SEC-003",
                    "HIGH",
                    1,
                    f"BaseConnector subclass must implement '{required_method}()'.",
                )

    # SEC-006: Ensure pagination safety pattern exists if not using self.paginate or max_pages
    if not visitor.has_pagination_guard:
        visitor._add(
            "SEC-006",
            "MEDIUM",
            1,
            "Connector must use self.paginate(...) or reference self.max_pages to bound pagination.",
        )

    failed_rules = {f.rule_id for f in visitor.findings}
    checks_summary = {
        rule: (rule not in failed_rules)
        for rule in ("SEC-001", "SEC-002", "SEC-003", "SEC-004", "SEC-005", "SEC-006")
    }

    severity_weights = {"CRITICAL": 40, "HIGH": 25, "MEDIUM": 15, "LOW": 5}
    risk_score = min(100, sum(severity_weights.get(f.severity, 10) for f in visitor.findings))

    return SecurityAuditReport(
        passed=len(visitor.findings) == 0,
        risk_score=risk_score,
        findings=visitor.findings,
        checks_summary=checks_summary,
        detected_methods=sorted(visitor.detected_http_methods),
        subclass_verified=subclass_ok and ("SEC-003" not in failed_rules),
    )
