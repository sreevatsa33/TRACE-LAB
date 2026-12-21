from backend.security_hardening import SecurityHeadersMiddleware
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel, Field

from agent.engine import InvestigationEngine
from agent.providers.openai_compatible import OpenAICompatibleProvider
from backend.config import settings
from backend.evidence_graph import build_evidence_graph
from backend.failure_autopsy import build_failure_autopsy
from backend.observability import initialize_sentry, sentry_enabled
from backend.storage import (
    get_dashboard_summary,
    get_investigation,
    get_trace,
    initialize_database,
    list_investigations,
    save_investigation
)


app = FastAPI(
    title="TRACE-LAB",
    description="AI Agent Reliability Workbench",
    version="0.4.0"
)


class InvestigationRequest(BaseModel):
    repository_path: str = Field(min_length=1, max_length=1000)
    issue: str = Field(min_length=5, max_length=5000)


@app.on_event("startup")
def startup():
    initialize_database()
    initialize_sentry(
        settings.sentry_dsn,
        settings.sentry_environment
    )


@app.get("/health")
def health():
    return {
        "status": "healthy",
        "application": settings.app_name,
        "provider": settings.model_provider,
        "sentry_enabled": sentry_enabled()
    }


@app.get("/dashboard/summary")
def dashboard_summary():
    return get_dashboard_summary()


@app.get("/investigations")
def read_investigations(
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    search: str | None = Query(default=None, max_length=200),
    status: str | None = Query(default=None, max_length=64)
):
    return list_investigations(
        limit=limit,
        offset=offset,
        search=search,
        status=status
    )


@app.post("/investigations")
async def create_investigation(request: InvestigationRequest):
    try:
        repository = str(
            Path(request.repository_path).expanduser().resolve(strict=True)
        )

        if not Path(repository).is_dir():
            raise ValueError("Repository path must be a directory")

        config = settings.provider_config()
        provider = OpenAICompatibleProvider(**config)
        engine = InvestigationEngine(provider)

        result = await engine.investigate(repository, request.issue)
        save_investigation(repository, request.issue, result)

        return result

    except FileNotFoundError:
        raise HTTPException(status_code=400, detail="Repository path does not exist")
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))
    except Exception as error:
        raise HTTPException(status_code=502, detail=f"Investigation failed: {error}")


@app.get("/investigations/{investigation_id}/autopsy")
def read_failure_autopsy(investigation_id: str):
    investigation = get_investigation(investigation_id)

    if investigation is None:
        raise HTTPException(status_code=404, detail="Investigation not found")

    trace = get_trace(investigation_id)

    return build_failure_autopsy(
        investigation.get("result") or {},
        trace
    )


@app.get("/investigations/{investigation_id}/trace")
def read_trace(investigation_id: str):
    result = get_trace(investigation_id)

    if result is None:
        raise HTTPException(status_code=404, detail="Trace not found")

    return result


@app.get("/investigations/{investigation_id}/graph")
def read_evidence_graph(investigation_id: str):
    result = build_evidence_graph(investigation_id)

    if result is None:
        raise HTTPException(status_code=404, detail="Investigation not found")

    return result


@app.get("/investigations/{investigation_id}")
def read_investigation(investigation_id: str):
    result = get_investigation(investigation_id)

    if result is None:
        raise HTTPException(status_code=404, detail="Investigation not found")

    return result


from backend.replay_api import router as replay_router

app.include_router(replay_router)


from .counterfactual_experiments import router as counterfactual_experiments_router
app.include_router(counterfactual_experiments_router)


from backend.reliability_fingerprint import router as reliability_fingerprint_router
app.include_router(reliability_fingerprint_router)


from backend.reports import router as reports_router
app.include_router(reports_router)

app.add_middleware(SecurityHeadersMiddleware)
