"""FastAPI routes for background jobs."""

from __future__ import annotations

import re
from pathlib import Path

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from agoraiq.jobs import Job, JobHooks, JobManager
from agoraiq.storage import ProvenanceStorage
from agoraiq.studies import StudyError, StudyStore, default_studies_root
from agoraiq.study_jobs import hearings_job

_STATUS = {
    "invalid": 400,
    "duplicate": 409,
    "read_only": 403,
    "not_found": 404,
}
_JOB_ID = re.compile(r"^[0-9a-f]{12}$")


class HearingsRequest(BaseModel):
    """Fetch hearings for a Study. No path can be given."""

    model_config = ConfigDict(extra="forbid")
    query: str = Field(min_length=1, max_length=200)
    count: int = Field(ge=1, le=20)


class JobListResponse(BaseModel):
    """Jobs of one Study."""

    jobs: list[Job]


class ActiveJob(Job):
    """A running job with the name of its Study, for the top bar."""

    study_name: str = ""


class ActiveJobsResponse(BaseModel):
    """Jobs running anywhere."""

    jobs: list[ActiveJob]


def register_job_routes(
    app: FastAPI,
    storage: ProvenanceStorage,
    studies_root: Path | None = None,
    hooks: JobHooks | None = None,
) -> None:
    """Add the job endpoints."""
    manager = JobManager()
    job_hooks = hooks or JobHooks()

    def studies() -> StudyStore:
        root = studies_root if studies_root else default_studies_root()
        return StudyStore(root, storage)

    def folder_of(study_id: str) -> Path:
        try:
            return studies().folder(study_id)
        except StudyError as err:
            raise HTTPException(
                status_code=_STATUS.get(err.kind, 400), detail=err.message
            ) from err

    @app.post(
        "/api/studies/{study_id}/jobs/hearings",
        response_model=Job,
        status_code=202,
    )
    def start_hearings(study_id: str, body: HearingsRequest) -> Job:
        folder = folder_of(study_id)
        run = hearings_job(
            folder=folder,
            study_id=study_id,
            studies=studies(),
            query=body.query.strip(),
            count=body.count,
            hooks=job_hooks,
        )
        return manager.start(folder, study_id, "hearings", run)

    @app.get("/api/studies/{study_id}/jobs", response_model=JobListResponse)
    def list_jobs(study_id: str) -> JobListResponse:
        return JobListResponse(jobs=manager.list(folder_of(study_id)))

    @app.get("/api/studies/{study_id}/jobs/{job_id}", response_model=Job)
    def get_job(study_id: str, job_id: str) -> Job:
        folder = folder_of(study_id)
        job = manager.read(folder, job_id) if _JOB_ID.match(job_id) else None
        if job is None:
            raise HTTPException(status_code=404, detail="No such job.")
        return job

    @app.post(
        "/api/studies/{study_id}/jobs/{job_id}/cancel", response_model=Job
    )
    def cancel_job(study_id: str, job_id: str) -> Job:
        folder = folder_of(study_id)
        job = manager.cancel(folder, job_id) if _JOB_ID.match(job_id) else None
        if job is None:
            raise HTTPException(status_code=404, detail="No such job.")
        return job

    @app.get("/api/jobs/active", response_model=ActiveJobsResponse)
    def active_jobs() -> ActiveJobsResponse:
        out: list[ActiveJob] = []
        for job in manager.active():
            try:
                name = studies().get(job.study_id).name
            except StudyError:
                name = ""
            out.append(ActiveJob(**job.model_dump(), study_name=name))
        return ActiveJobsResponse(jobs=out)
