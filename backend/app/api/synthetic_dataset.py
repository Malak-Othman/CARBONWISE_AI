from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict, Field

from backend.app.api.auth import require_csrf
from backend.app.api.deps import get_current_user
from backend.app.models.user import User
from backend.app.services.synthetic_dataset_import import validate_synthetic_dataset


router = APIRouter(prefix="/synthetic-datasets", tags=["synthetic-data-import"])


class SyntheticDatasetRequest(BaseModel):
    model_config = ConfigDict(extra="allow")

    dataset_version: str = Field(min_length=1)
    data_classification: str


@router.get("/schema")
def synthetic_dataset_schema() -> dict[str, Any]:
    path = Path(__file__).resolve().parents[3] / "docs" / "synthetic-engineering-dataset.schema.json"
    if not path.exists():
        return {
            "status": "blocked",
            "missing_contract": str(path),
        }
    return {
        "status": "ready",
        "schema": __import__("json").loads(path.read_text(encoding="utf-8")),
    }


@router.post("/validate", dependencies=[Depends(require_csrf)])
def validate_synthetic_dataset_payload(
    payload: dict[str, Any],
    _user: User = Depends(get_current_user),
) -> dict[str, Any]:
    return validate_synthetic_dataset(payload)
