"""Isolated Dual-Layer Sandbox Runner.

Pre-checks AST security policy, then executes the connector inside a separate
subprocess with stripped environment variables and strict wall-clock timeout.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

from app.config import get_settings
from app.models.schemas import IntegrationBlueprint, SandboxResult
from app.security.ast_scanner import scan_connector_code

_BACKEND_DIR = str(Path(__file__).resolve().parents[2])


def _build_restricted_env() -> dict[str, str]:
    """Build minimal subprocess environment, explicitly stripping host/API secrets."""
    allowed_os_vars = (
        "PATH",
        "SYSTEMROOT",
        "WINDIR",
        "COMSPEC",
        "TEMP",
        "TMP",
        "PATHEXT",
        "LD_LIBRARY_PATH",
        "LANG",
        "LC_ALL",
    )
    clean_env: dict[str, str] = {}
    for key in allowed_os_vars:
        if key in os.environ:
            clean_env[key] = os.environ[key]
    clean_env["PYTHONPATH"] = _BACKEND_DIR
    clean_env["PYTHONDONTWRITEBYTECODE"] = "1"
    return clean_env


def run_in_sandbox(
    code: str,
    blueprint: IntegrationBlueprint,
    mode: str = "mock",
    api_token: str | None = None,
    max_pages: int | None = None,
    max_records: int | None = None,
    timeout_seconds: int | None = None,
) -> SandboxResult:
    """Execute AST-verified connector code in an isolated subprocess."""
    settings = get_settings()

    # Defense-in-depth: never execute code that fails AST policy
    audit = scan_connector_code(code)
    if not audit.passed:
        reasons = "; ".join(f"[{f.rule_id}] {f.message}" for f in audit.findings)
        return SandboxResult(
            success=False,
            mode=mode,  # type: ignore[arg-type]
            execution_time_ms=0,
            pages_fetched=0,
            retries_triggered=0,
            error_message=f"AST security gate rejected execution: {reasons}",
        )

    if mode == "live_dry_run" and not (api_token and api_token.strip()):
        return SandboxResult(
            success=False,
            mode="live_dry_run",
            execution_time_ms=0,
            pages_fetched=0,
            retries_triggered=0,
            error_message="Layer 2 Live Dry-Run requires a scoped read-only API token (held in memory only).",
        )

    eff_max_pages = min(max_pages or settings.sandbox_max_pages, 5)
    eff_max_records = min(max_records or settings.sandbox_max_records, 100)
    eff_timeout = timeout_seconds or settings.sandbox_timeout_seconds

    worker_payload = {
        "code": code,
        "blueprint": blueprint.model_dump(),
        "mode": mode,
        "api_token": api_token if mode == "live_dry_run" else None,
        "max_pages": eff_max_pages,
        "max_records": eff_max_records,
    }

    try:
        proc = subprocess.run(
            [sys.executable, "-m", "app.services._sandbox_worker"],
            input=json.dumps(worker_payload),
            capture_output=True,
            text=True,
            cwd=_BACKEND_DIR,
            env=_build_restricted_env(),
            timeout=eff_timeout,
        )
    except subprocess.TimeoutExpired:
        return SandboxResult(
            success=False,
            mode=mode,  # type: ignore[arg-type]
            execution_time_ms=eff_timeout * 1000,
            pages_fetched=0,
            retries_triggered=0,
            error_message=f"Sandbox execution exceeded {eff_timeout}s timeout and was terminated.",
        )

    stdout = (proc.stdout or "").strip()
    if not stdout:
        stderr = (proc.stderr or "").strip()[:400]
        return SandboxResult(
            success=False,
            mode=mode,  # type: ignore[arg-type]
            execution_time_ms=0,
            pages_fetched=0,
            retries_triggered=0,
            error_message=f"Sandbox process exited ({proc.returncode}) without output: {stderr}",
        )

    try:
        data = json.loads(stdout)
        data["mode"] = mode
        return SandboxResult(**data)
    except Exception as exc:
        return SandboxResult(
            success=False,
            mode=mode,  # type: ignore[arg-type]
            execution_time_ms=0,
            pages_fetched=0,
            retries_triggered=0,
            error_message=f"Failed to parse sandbox output: {exc}",
        )
