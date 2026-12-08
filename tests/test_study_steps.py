"""Study steps and the suggested next step (ticket study-ui/03).

Every Study has the five Study steps. A step is done, up next (the first step
that is not done) or not started. Nothing is ever locked: a later step can be
done before an earlier one.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from agoraiq.storage import ProvenanceStorage
from agoraiq.studies import EARLY_RUNS_ID, STEPS, StudyError, StudyStore
from agoraiq.web.api import create_app


class Env:
    def __init__(self, tmp_path: Path) -> None:
        self.root = tmp_path / "studies"
        self.storage = ProvenanceStorage(tmp_path / "ledger.db")
        self.tmp_path = tmp_path
        self.client = self.open()

    def open(self) -> TestClient:
        app = create_app(
            self.storage, self.tmp_path / "ws", studies_root=self.root
        )
        return TestClient(app)

    def store(self) -> StudyStore:
        return StudyStore(self.root, self.storage)

    def make(self, name: str = "S") -> str:
        res = self.client.post("/api/studies", json={"name": name})
        return res.json()["id"]

    def get(self, study_id: str) -> dict:
        return self.client.get(f"/api/studies/{study_id}").json()


@pytest.fixture
def env(tmp_path: Path) -> Env:
    return Env(tmp_path)


def _status(study: dict) -> dict[str, str]:
    return {s["id"]: s["status"] for s in study["steps"]}


def test_the_five_steps_are_fixed_and_in_order() -> None:
    assert STEPS == (
        "sources",
        "coding",
        "adjudication",
        "twin_world",
        "report",
    )


def test_a_new_study_starts_at_sources(env: Env) -> None:
    study = env.get(env.make())
    assert [s["id"] for s in study["steps"]] == list(STEPS)
    assert _status(study) == {
        "sources": "next",
        "coding": "todo",
        "adjudication": "todo",
        "twin_world": "todo",
        "report": "todo",
    }
    assert study["next_step"] == "sources"
    assert study["done_count"] == 0


def test_finishing_a_step_moves_the_next_step_on(env: Env) -> None:
    sid = env.make()
    env.store().complete_step(sid, "sources")
    study = env.get(sid)
    assert _status(study)["sources"] == "done"
    assert _status(study)["coding"] == "next"
    assert study["next_step"] == "coding"
    assert study["done_count"] == 1


def test_steps_are_never_locked(env: Env) -> None:
    sid = env.make()
    env.store().complete_step(sid, "adjudication")
    study = env.get(sid)
    assert _status(study) == {
        "sources": "next",
        "coding": "todo",
        "adjudication": "done",
        "twin_world": "todo",
        "report": "todo",
    }
    assert study["next_step"] == "sources"
    assert study["done_count"] == 1


def test_a_study_with_every_step_done_points_at_the_report(env: Env) -> None:
    sid = env.make()
    for step in STEPS:
        env.store().complete_step(sid, step)
    study = env.get(sid)
    assert set(_status(study).values()) == {"done"}
    assert study["next_step"] == "report"
    assert study["done_count"] == 5


def test_finishing_a_step_twice_counts_once(env: Env) -> None:
    sid = env.make()
    env.store().complete_step(sid, "sources")
    env.store().complete_step(sid, "sources")
    assert env.get(sid)["done_count"] == 1


def test_finishing_a_step_counts_as_activity(env: Env) -> None:
    sid = env.make()
    before = env.get(sid)["updated_at"]
    env.store().complete_step(sid, "sources")
    assert env.get(sid)["updated_at"] > before


def test_progress_survives_a_restart(env: Env) -> None:
    sid = env.make()
    env.store().complete_step(sid, "sources")
    reopened = env.open()
    study = reopened.get(f"/api/studies/{sid}").json()
    assert study["done_count"] == 1
    listed = reopened.get("/api/studies").json()["studies"]
    assert listed[0]["next_step"] == "coding"


def test_an_unknown_step_is_refused(env: Env) -> None:
    sid = env.make()
    with pytest.raises(StudyError) as err:
        env.store().complete_step(sid, "magic")
    assert err.value.kind == "invalid"


def test_a_missing_study_is_not_found(env: Env) -> None:
    with pytest.raises(StudyError) as err:
        env.store().complete_step("0123456789ab", "sources")
    assert err.value.kind == "not_found"


def test_early_runs_has_no_steps_and_cannot_change(env: Env) -> None:
    env.storage.create_run("Old run", str(env.tmp_path / "corpus"))
    early = env.get(EARLY_RUNS_ID)
    assert early["steps"] == []
    assert early["done_count"] == 0
    with pytest.raises(StudyError) as err:
        env.store().complete_step(EARLY_RUNS_ID, "sources")
    assert err.value.kind == "read_only"


def test_the_list_carries_the_same_progress(env: Env) -> None:
    sid = env.make()
    env.store().complete_step(sid, "sources")
    listed = env.client.get("/api/studies").json()["studies"]
    assert listed[0]["id"] == sid
    assert listed[0]["done_count"] == 1
    assert [s["status"] for s in listed[0]["steps"]][:2] == ["done", "next"]
