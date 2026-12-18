from fastapi import APIRouter, HTTPException

from backend.incident_replay import build_incident_replay


router = APIRouter()


@router.get("/investigations/{investigation_id}/replay")
def read_incident_replay(investigation_id: str):
    result = build_incident_replay(investigation_id)

    if result is None:
        raise HTTPException(
            status_code=404,
            detail="Investigation not found"
        )

    return result
