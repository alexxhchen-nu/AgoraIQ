"""Background jobs through the HTTP API (ticket study-ui/05).

A job runs in the background. It reports progress, can be cancelled, ends in
done, failed or cancelled, and leaves the Study as it was unless it finished.
The first real job fetches hearings; the network calls are replaced here.
"""

from __future__ import annotations

import json
import threading
import time
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from agoraiq.jobs import JobHooks
from agoraiq.storage import ProvenanceStorage
from agoraiq.web.api import create_app

SENTENCE = (
    "We should measure how artificial intelligence systems affect public "
    "services and report the results openly to everyone. "
)
# One turn per line, indented four spaces, as GovInfo transcripts are.
HEARING = "\n".join(
    f"    Mr. Smith. {SENTENCE * 4}" for _ in range(3)
)


def _hits(n: int) -> list[dict[str, Any]]:
    return [
        {"packageId": f"CHRG-1{i}hhrg0000{i}", "title": f"Hearing {i}"}
        for i in range(n)
    ]


class Fakes:
    """Replacements for the two GovInfo calls, with hooks for timing."""

    def __init__(self) -> None:
        self.hits = _hits(3)
        self.search_error: Exception | None = None
        self.fetch_error: Exception | None = None
        self.text = HEARING
        self.started = threading.Event()
        self.proceed = threading.Event()
        self.proceed.set()
        self.calls = 0

    def search(self, query: str, *, limit: int, api_key: str | None = None):
        if self.search_error:
            raise self.search_error
        return self.hits[:limit]

    def fetch_text(self, package_id: str, *, api_key: str) -> str:
        self.calls += 1
        self.started.set()
        self.proceed.wait(5)
        if self.fetch_error:
            raise self.fetch_error
        return self.text


class Env:
    def __init__(self, tmp_path: Path) -> None:
        self.tmp_path = tmp_path
        self.root = tmp_path / "studies"
        self.storage = ProvenanceStorage(tmp_path / "ledger.db")
        self.fakes = Fakes()
        self.client = self.open()

    def open(self) -> TestClient:
        hooks = JobHooks(
            search=self.fakes.search, fetch_text=self.fakes.fetch_text
        )
        app = create_app(
            self.storage,
            self.tmp_path / "ws",
            studies_root=self.root,
            job_hooks=hooks,
        )
        return TestClient(app)

    def study(self, name: str = "S") -> str:
        res = self.client.post("/api/studies", json={"name": name})
        return res.json()["id"]

    def start(self, sid: str, query: str = "ai", count: int = 3):
        return self.client.post(
            f"/api/studies/{sid}/jobs/hearings",
            json={"query": query, "count": count},
        )

    def job(self, sid: str, jid: str) -> dict:
        return self.client.get(f"/api/studies/{sid}/jobs/{jid}").json()

    def wait(self, sid: str, jid: str, until: set[str], secs: float = 8):
        end = time.time() + secs
        while time.time() < end:
            j = self.job(sid, jid)
            if j["status"] in until:
                return j
            time.sleep(0.05)
        raise AssertionError(f"job stayed {self.job(sid, jid)['status']}")


@pytest.fixture
def env(tmp_path: Path) -> Env:
    return Env(tmp_path)


def test_a_hearings_job_runs_to_done_and_adds_a_source(env: Env) -> None:
    sid = env.study()
    res = env.start(sid)
    assert res.status_code == 202
    job = res.json()
    assert job["kind"] == "hearings"
    assert job["status"] in ("queued", "running", "done")
    done = env.wait(sid, job["id"], {"done"})
    assert done["progress"] == 1.0
    assert done["result"]["hearings"] == 3
    assert done["result"]["documents"] >= 3
    sources = env.client.get(f"/api/studies/{sid}/sources").json()
    assert sources["totals"]["sources"] == 1
    assert sources["sources"][0]["origin"] == "hearings"
    study = env.client.get(f"/api/studies/{sid}").json()
    assert study["next_step"] == "coding"


def test_progress_is_reported_while_the_job_runs(env: Env) -> None:
    env.fakes.proceed.clear()
    sid = env.study()
    job = env.start(sid).json()
    assert env.fakes.started.wait(5)
    running = env.client.get(f"/api/studies/{sid}/jobs/{job['id']}").json()
    assert running["status"] == "running"
    assert running["message_code"]
    env.fakes.proceed.set()
    env.wait(sid, job["id"], {"done"})


def test_the_active_list_shows_running_jobs_and_empties_when_idle(
    env: Env,
) -> None:
    assert env.client.get("/api/jobs/active").json() == {"jobs": []}
    env.fakes.proceed.clear()
    sid = env.study("Named study")
    job = env.start(sid).json()
    assert env.fakes.started.wait(5)
    active = env.client.get("/api/jobs/active").json()["jobs"]
    assert [j["id"] for j in active] == [job["id"]]
    assert active[0]["study_name"] == "Named study"
    env.fakes.proceed.set()
    env.wait(sid, job["id"], {"done"})
    end = time.time() + 5
    while time.time() < end:
        if not env.client.get("/api/jobs/active").json()["jobs"]:
            break
        time.sleep(0.05)
    assert env.client.get("/api/jobs/active").json() == {"jobs": []}


def test_cancel_stops_the_job_and_leaves_the_study_as_it_was(env: Env) -> None:
    env.fakes.proceed.clear()
    sid = env.study()
    job = env.start(sid).json()
    assert env.fakes.started.wait(5)
    res = env.client.post(f"/api/studies/{sid}/jobs/{job['id']}/cancel")
    assert res.status_code == 200
    env.fakes.proceed.set()
    cancelled = env.wait(sid, job["id"], {"cancelled"})
    assert cancelled["error_code"] == ""
    assert env.client.get(f"/api/studies/{sid}/sources").json()["totals"][
        "sources"
    ] == 0
    study = env.client.get(f"/api/studies/{sid}").json()
    assert study["done_count"] == 0
    assert env.fakes.calls < 3  # it did not carry on to the last hearing


def test_cancelling_a_finished_job_changes_nothing(env: Env) -> None:
    sid = env.study()
    job = env.start(sid).json()
    env.wait(sid, job["id"], {"done"})
    res = env.client.post(f"/api/studies/{sid}/jobs/{job['id']}/cancel")
    assert res.status_code == 200
    assert env.job(sid, job["id"])["status"] == "done"


def test_no_hearings_found_is_a_plain_failure(env: Env) -> None:
    env.fakes.search_error = ValueError("GovInfo found no hearings for 'x'.")
    sid = env.study()
    job = env.start(sid).json()
    failed = env.wait(sid, job["id"], {"failed"})
    assert failed["error_code"] == "no_results"
    assert "no hearings" in failed["error"].lower()
    assert env.client.get(f"/api/studies/{sid}").json()["done_count"] == 0


def test_every_hearing_failing_is_a_plain_failure(env: Env) -> None:
    env.fakes.fetch_error = RuntimeError("socket exploded at 0xDEADBEEF")
    sid = env.study()
    job = env.start(sid).json()
    failed = env.wait(sid, job["id"], {"failed"})
    assert failed["error_code"] == "no_text"
    assert "0xDEADBEEF" not in json.dumps(failed)


def test_an_unexpected_error_never_leaks_a_stack_trace(env: Env) -> None:
    env.fakes.search_error = RuntimeError("Traceback secret detail")
    sid = env.study()
    job = env.start(sid).json()
    failed = env.wait(sid, job["id"], {"failed"})
    assert failed["error_code"] == "unknown"
    text = json.dumps(failed)
    assert "Traceback" not in text and "secret detail" not in text


def test_jobs_survive_a_reload_and_a_restart(env: Env) -> None:
    sid = env.study()
    job = env.start(sid).json()
    env.wait(sid, job["id"], {"done"})
    reopened = env.open()
    listed = reopened.get(f"/api/studies/{sid}/jobs").json()["jobs"]
    assert [j["id"] for j in listed] == [job["id"]]
    assert listed[0]["status"] == "done"


def test_a_job_that_was_running_when_the_app_closed_shows_as_interrupted(
    env: Env,
) -> None:
    sid = env.study()
    folder = next(p for p in env.root.iterdir() if p.is_dir())
    jobs = folder / "jobs"
    jobs.mkdir()
    (jobs / "abc123abc123.json").write_text(
        json.dumps(
            {
                "id": "abc123abc123",
                "study_id": sid,
                "kind": "hearings",
                "status": "running",
                "progress": 0.4,
                "message_code": "fetching",
                "created_at": "2026-01-01T00:00:00+00:00",
                "updated_at": "2026-01-01T00:00:00+00:00",
            }
        ),
        encoding="utf-8",
    )
    job = env.job(sid, "abc123abc123")
    assert job["status"] == "failed"
    assert job["error_code"] == "interrupted"
    assert env.client.get("/api/jobs/active").json() == {"jobs": []}


def test_early_runs_and_unknown_studies_cannot_start_jobs(env: Env) -> None:
    env.storage.create_run("Old", str(env.tmp_path / "c"))
    assert env.start("early-runs").status_code == 403
    assert env.start("0123456789ab").status_code == 404


@pytest.mark.parametrize(
    "body",
    [
        {"query": "", "count": 3},
        {"query": "x" * 201, "count": 3},
        {"query": "ai", "count": 0},
        {"query": "ai", "count": 21},
        {"query": "ai", "count": 3, "path": "/tmp/x"},
    ],
)
def test_bad_job_requests_are_refused(env: Env, body: dict) -> None:
    sid = env.study()
    res = env.client.post(f"/api/studies/{sid}/jobs/hearings", json=body)
    assert res.status_code == 422


def test_an_unknown_job_is_not_found(env: Env) -> None:
    sid = env.study()
    assert env.client.get(f"/api/studies/{sid}/jobs/nope").status_code == 404
    res = env.client.post(f"/api/studies/{sid}/jobs/nope/cancel")
    assert res.status_code == 404
