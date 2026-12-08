"""FastAPI routes for the sources of a Study."""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, File, HTTPException, UploadFile
from pydantic import BaseModel, ConfigDict

from agoraiq.storage import ProvenanceStorage
from agoraiq.studies import (
    EARLY_RUNS_ID,
    StudyError,
    StudyStore,
    default_studies_root,
)
from agoraiq.study_sources import (
    MAX_FILE_BYTES,
    AddResult,
    SourcesStore,
    summary_of,
)

_STATUS = {
    "invalid": 400,
    "duplicate": 409,
    "read_only": 403,
    "not_found": 404,
}


class AddResponse(BaseModel):
    """Result of adding one or more sources."""

    results: list[AddResult]


class DatasetRequest(BaseModel):
    """Add a built-in dataset. No path can be given."""

    model_config = ConfigDict(extra="forbid")
    dataset_id: str


def _refuse(err: StudyError) -> HTTPException:
    return HTTPException(
        status_code=_STATUS.get(err.kind, 400), detail=err.message
    )


def register_study_sources_routes(
    app: FastAPI,
    storage: ProvenanceStorage,
    studies_root: Path | None = None,
) -> None:
    """Add the Study sources endpoints."""

    def studies() -> StudyStore:
        root = studies_root if studies_root else default_studies_root()
        return StudyStore(root, storage)

    def sources_for(study_id: str) -> SourcesStore:
        folder = studies().folder(study_id)  # raises read_only / not_found
        return SourcesStore(folder)

    @app.get("/api/studies/{study_id}/sources")
    def get_sources(study_id: str) -> dict:
        if study_id == EARLY_RUNS_ID:
            return summary_of([])
        try:
            return sources_for(study_id).summary()
        except StudyError as err:
            raise _refuse(err) from err

    def _done(study_id: str, results: list[AddResult]) -> None:
        if any(r.status == "added" for r in results):
            studies().complete_step(study_id, "sources")

    @app.post(
        "/api/studies/{study_id}/sources/files", response_model=AddResponse
    )
    def upload_sources(
        study_id: str, files: list[UploadFile] = File(...)
    ) -> AddResponse:
        try:
            store = sources_for(study_id)
            results = [
                store.add_upload(
                    f.filename or "file", f.file.read(MAX_FILE_BYTES + 1)
                )
                for f in files
            ]
            _done(study_id, results)
        except StudyError as err:
            raise _refuse(err) from err
        return AddResponse(results=results)

    @app.post(
        "/api/studies/{study_id}/sources/datasets", response_model=AddResponse
    )
    def add_dataset(study_id: str, body: DatasetRequest) -> AddResponse:
        try:
            result = sources_for(study_id).add_dataset(body.dataset_id)
            _done(study_id, [result])
        except StudyError as err:
            raise _refuse(err) from err
        return AddResponse(results=[result])
