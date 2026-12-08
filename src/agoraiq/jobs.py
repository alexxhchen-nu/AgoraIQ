"""Background jobs for a Study.

A job runs on a worker thread, reports progress, can be cancelled, and ends
in ``done``, ``failed`` or ``cancelled``. Each job keeps a small JSON file in
its Study's ``jobs`` folder, so a reload (or a restart) still finds it. A job
that was running when the app closed is shown as interrupted.

Cancelling is cooperative: a job calls ``ctx.check()`` between units of work
and must change the Study only at its very end, so a cancelled job leaves the
Study as it was.
"""

from __future__ import annotations

import logging
import threading
import time
import uuid
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from pydantic import BaseModel

from agoraiq.hearings import fetch_hearing_text
from agoraiq.sources import search_hearings

log = logging.getLogger("agoraiq.jobs")

ACTIVE = ("queued", "running")
_RECENT_KEEP = 200


class JobCancelled(Exception):
    """Raised inside a job when the user asked to stop."""


class JobError(Exception):
    """A failure with a code the interface words itself and a plain line."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


@dataclass
class JobHooks:
    """The outside calls a job makes. Tests replace them."""

    search: Callable[..., list[dict[str, Any]]] = search_hearings
    fetch_text: Callable[..., str] = fetch_hearing_text


class Job(BaseModel):
    """A job as the interface sees it."""

    id: str
    study_id: str
    kind: str
    status: str  # queued, running, done, failed, cancelled
    progress: float | None = None
    message_code: str = ""
    result: dict[str, Any] | None = None
    error_code: str = ""
    error: str = ""
    created_at: str
    updated_at: str


def _now() -> str:
    return datetime.now(UTC).isoformat()


class JobContext:
    """What a running job can do."""

    def __init__(self, manager: JobManager, job_id: str) -> None:
        self._manager = manager
        self.job_id = job_id

    def report(self, fraction: float | None, code: str) -> None:
        self._manager._update(
            self.job_id, progress=fraction, message_code=code
        )

    def check(self) -> None:
        if self._manager._cancelled(self.job_id):
            raise JobCancelled


@dataclass
class _Live:
    job: Job
    folder: Path
    cancel: threading.Event


_ID = r"^[0-9a-f]{12}$"


class JobManager:
    """Runs jobs and remembers them."""

    def __init__(self, max_workers: int = 2) -> None:
        self._pool = ThreadPoolExecutor(
            max_workers=max_workers, thread_name_prefix="agoraiq-job"
        )
        self._live: dict[str, _Live] = {}
        # Finished jobs stay here too: on Windows a file being replaced
        # cannot be read for a moment, and memory is the truth anyway.
        self._recent: dict[str, Job] = {}
        self._lock = threading.Lock()

    # ── persistence ──────────────────────────────────────────────────
    @staticmethod
    def _path(folder: Path, job_id: str) -> Path:
        return folder / "jobs" / f"{job_id}.json"

    def _save(self, folder: Path, job: Job) -> None:
        path = self._path(folder, job.id)
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(f".{threading.get_ident()}.tmp")
        tmp.write_text(job.model_dump_json(indent=2), encoding="utf-8")
        for attempt in range(8):
            try:
                tmp.replace(path)
                return
            except PermissionError:  # a reader has it open (Windows)
                time.sleep(0.02 * (attempt + 1))
        log.warning("could not save job %s", job.id)
        tmp.unlink(missing_ok=True)

    def _load(self, folder: Path, job_id: str) -> Job | None:
        job: Job | None = None
        for attempt in range(5):
            try:
                job = Job.model_validate_json(
                    self._path(folder, job_id).read_text(encoding="utf-8")
                )
                break
            except FileNotFoundError:
                return None
            except (OSError, ValueError):
                time.sleep(0.02 * (attempt + 1))
        if job is None:
            return None
        if job.status in ACTIVE and job_id not in self._live:
            # It was running when the app closed.
            job = job.model_copy(
                update={
                    "status": "failed",
                    "error_code": "interrupted",
                    "error": "This job was interrupted when AgoraIQ closed.",
                }
            )
        return job

    # ── running ──────────────────────────────────────────────────────
    def start(
        self,
        folder: Path,
        study_id: str,
        kind: str,
        fn: Callable[[JobContext], dict[str, Any]],
    ) -> Job:
        now = _now()
        job = Job(
            id=uuid.uuid4().hex[:12],
            study_id=study_id,
            kind=kind,
            status="queued",
            created_at=now,
            updated_at=now,
        )
        with self._lock:
            self._live[job.id] = _Live(job, folder, threading.Event())
        self._save(folder, job)
        self._pool.submit(self._run, job.id, fn)
        return job

    def _update(self, job_id: str, **changes: Any) -> None:
        with self._lock:
            live = self._live.get(job_id)
            if live is None:
                return
            live.job = live.job.model_copy(
                update={**changes, "updated_at": _now()}
            )
            snapshot, folder = live.job, live.folder
        self._save(folder, snapshot)

    def _cancelled(self, job_id: str) -> bool:
        live = self._live.get(job_id)
        return bool(live and live.cancel.is_set())

    def _run(
        self, job_id: str, fn: Callable[[JobContext], dict[str, Any]]
    ) -> None:
        try:
            if self._cancelled(job_id):
                raise JobCancelled
            self._update(job_id, status="running", progress=0.0)
            result = fn(JobContext(self, job_id))
            self._update(
                job_id, status="done", progress=1.0, result=result
            )
        except JobCancelled:
            self._update(job_id, status="cancelled")
        except JobError as err:
            self._update(
                job_id,
                status="failed",
                error_code=err.code,
                error=err.message,
            )
        except Exception:  # noqa: BLE001 - never show a trace to the user
            log.exception("job %s failed", job_id)
            self._update(
                job_id,
                status="failed",
                error_code="unknown",
                error="Something went wrong. Try again.",
            )
        finally:
            with self._lock:
                live = self._live.pop(job_id, None)
                if live is not None:
                    self._recent[job_id] = live.job
                    while len(self._recent) > _RECENT_KEEP:
                        self._recent.pop(next(iter(self._recent)))

    # ── reading and stopping ─────────────────────────────────────────
    def read(self, folder: Path, job_id: str) -> Job | None:
        live = self._live.get(job_id)
        if live is not None:
            return live.job
        if job_id in self._recent:
            return self._recent[job_id]
        return self._load(folder, job_id)

    def list(self, folder: Path) -> list[Job]:
        jobs_dir = folder / "jobs"
        if not jobs_dir.is_dir():
            return []
        found = [
            j
            for p in jobs_dir.glob("*.json")
            if (j := self.read(folder, p.stem)) is not None
        ]
        return sorted(found, key=lambda j: j.created_at, reverse=True)

    def active(self) -> list[Job]:
        with self._lock:
            return [
                x.job for x in self._live.values() if x.job.status in ACTIVE
            ]

    def cancel(self, folder: Path, job_id: str) -> Job | None:
        live = self._live.get(job_id)
        if live is not None:
            live.cancel.set()
            return live.job
        if job_id in self._recent:
            return self._recent[job_id]
        return self._load(folder, job_id)
