"""REST API endpoints for the CloudEagle AI Integration Builder lifecycle."""

from __future__ import annotations

import hashlib

from fastapi import APIRouter, HTTPException

from app.models.schemas import (
    AuditCodeRequest,
    AuditCodeResponse,
    BlueprintRequest,
    ConnectorArtifact,
    DocIngestRequest,
    DocIngestResponse,
    GenerateCodeRequest,
    GenerateCodeResponse,
    IntegrationBlueprint,
    KillSwitchRequest,
    PromoteRequest,
    SandboxRunRequest,
    SandboxResult,
)
from app.security.ast_scanner import scan_connector_code
from app.services.ai_generator import generate_blueprint, generate_connector_code
from app.services.doc_ingestor import ingest_documentation
from app.services.registry import compute_risk_tier, registry
from app.services.sandbox_runner import run_in_sandbox

router = APIRouter(prefix="/api/integrations", tags=["integrations"])


@router.post("/ingest", response_model=DocIngestResponse)
def ingest_docs_endpoint(req: DocIngestRequest) -> DocIngestResponse:
    try:
        return ingest_documentation(req)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/blueprint", response_model=IntegrationBlueprint)
def create_blueprint_endpoint(req: BlueprintRequest) -> IntegrationBlueprint:
    return generate_blueprint(
        app_name=req.app_name,
        doc_text=req.doc_text,
        source_url=req.source_url,
    )


@router.post("/generate", response_model=GenerateCodeResponse)
def generate_code_endpoint(req: GenerateCodeRequest) -> GenerateCodeResponse:
    generated = generate_connector_code(
        blueprint=req.blueprint,
        simulate_broken_first_attempt=req.simulate_broken_first_attempt,
    )
    registry.register_generated(generated, req.blueprint)
    return generated


@router.post("/audit", response_model=AuditCodeResponse)
def audit_code_endpoint(req: AuditCodeRequest) -> AuditCodeResponse:
    if req.connector_id:
        try:
            art = registry.update_code(req.connector_id, req.code, manual_edit=req.manual_edit)
            return AuditCodeResponse(
                sha256_hash=art.sha256_hash,
                audit_report=art.audit_report,
                risk_tier=art.risk_tier,
            )
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    audit = scan_connector_code(req.code)
    sha = hashlib.sha256(req.code.encode("utf-8")).hexdigest()
    tier = "TIER_2_MANUAL_APPROVAL" if (req.manual_edit or not audit.passed) else "TIER_1_AUTO"
    return AuditCodeResponse(sha256_hash=sha, audit_report=audit, risk_tier=tier)  # type: ignore[arg-type]


@router.post("/sandbox/run", response_model=SandboxResult)
def run_sandbox_endpoint(req: SandboxRunRequest) -> SandboxResult:
    code = req.code
    blueprint = req.blueprint

    if req.connector_id:
        art = registry.get(req.connector_id)
        if not art:
            raise HTTPException(status_code=404, detail=f"Connector '{req.connector_id}' not found.")
        if req.code and hashlib.sha256(req.code.encode("utf-8")).hexdigest() != art.sha256_hash:
            raise HTTPException(
                status_code=400,
                detail="Submitted code does not match registered connector SHA-256. Run /audit first.",
            )
        code = art.code
        blueprint = req.blueprint or art.blueprint

    if not code or not blueprint:
        raise HTTPException(
            status_code=400,
            detail="Provide connector_id or both code and blueprint to execute in sandbox.",
        )

    result = run_in_sandbox(
        code=code,
        blueprint=blueprint,
        mode=req.mode,
        api_token=req.api_token,
        max_pages=req.max_pages,
        max_records=req.max_records,
    )
    if req.connector_id:
        registry.record_sandbox_result(req.connector_id, result)
    return result


@router.post("/promote", response_model=ConnectorArtifact)
def promote_connector_endpoint(req: PromoteRequest) -> ConnectorArtifact:
    try:
        return registry.promote(req)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/{connector_id}/kill-switch", response_model=ConnectorArtifact)
def kill_switch_endpoint(connector_id: str, req: KillSwitchRequest) -> ConnectorArtifact:
    try:
        return registry.toggle_kill_switch(connector_id, req)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/registry", response_model=list[ConnectorArtifact])
def list_registry_endpoint() -> list[ConnectorArtifact]:
    return registry.list_all()


@router.get("/registry/{connector_id}", response_model=ConnectorArtifact)
def get_registry_item_endpoint(connector_id: str) -> ConnectorArtifact:
    art = registry.get(connector_id)
    if not art:
        raise HTTPException(status_code=404, detail=f"Connector '{connector_id}' not found.")
    return art
