from pathlib import Path

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from agent.engine import InvestigationEngine
from agent.providers.openai_compatible import OpenAICompatibleProvider
from backend.config import settings
from backend.observability import initialize_sentry, sentry_enabled
from backend.storage import (
    get_investigation,
    get_trace,
    initialize_database,
    save_investigation
)


app = FastAPI(
    title="TRACE-LAB",
    description="AI Agent Reliability Workbench",
    version="0.3.0"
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


@app.get("/investigations/{investigation_id}/trace")
def read_trace(investigation_id: str):
    result = get_trace(investigation_id)

    if result is None:
        raise HTTPException(status_code=404, detail="Trace not found")

    return result


@app.get("/investigations/{investigation_id}")
def read_investigation(investigation_id: str):
    result = get_investigation(investigation_id)

    if result is None:
        raise HTTPException(status_code=404, detail="Investigation not found")

    return result
