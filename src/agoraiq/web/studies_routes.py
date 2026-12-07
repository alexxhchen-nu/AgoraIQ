"""FastAPI routes for Studies."""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from agoraiq.storage import ProvenanceStorage
from agoraiq.studies import (
    Study,
    StudyError,
    StudyStore,
    default_studies_root,
)

_STATUS = {
    "invalid": 400,
    "duplicate": 409,
    "read_only": 403,
    "not_found": 404,
}


class StudyListResponse(BaseModel):
    """Response payload for GET /api/studies."""

    studies: list[Study]


class StudyNameRequest(BaseModel):
    """Request payload for creating or renaming a Study."""

    name: str


def _refuse(err: StudyError) -> HTTPException:
    return HTTPException(
        status_code=_STATUS.get(err.kind, 400), detail=err.message
    )


def register_study_routes(
    app: FastAPI,
    storage: ProvenanceStorage,
    studies_root: Path | None = None,
) -> None:
    """Add the Studies endpoints. The folder is resolved on each request so
    ``AGORAIQ_STUDIES_DIR`` is honoured and nothing is created by listing.
    """

    def store() -> StudyStore:
        root = studies_root if studies_root else default_studies_root()
        return StudyStore(root, storage)

    @app.get("/api/studies", response_model=StudyListResponse)
    def list_studies() -> StudyListResponse:
        return StudyListResponse(studies=store().list())

    @app.post("/api/studies", response_model=Study, status_code=201)
    def create_study(body: StudyNameRequest) -> Study:
        try:
            return store().create(body.name)
        except StudyError as err:
            raise _refuse(err) from err

    @app.get("/api/studies/{study_id}", response_model=Study)
    def get_study(study_id: str) -> Study:
        try:
            return store().get(study_id)
        except StudyError as err:
            raise _refuse(err) from err

    @app.patch("/api/studies/{study_id}", response_model=Study)
    def rename_study(study_id: str, body: StudyNameRequest) -> Study:
        try:
            return store().rename(study_id, body.name)
        except StudyError as err:
            raise _refuse(err) from err
