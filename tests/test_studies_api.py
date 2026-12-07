"""Studies through the HTTP API (ticket study-ui/02).

A Study has an id, a name and its own visible folder. Existing ledger runs
appear as one read-only "early runs" Study. Names are checked and every
folder stays inside the Studies location.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from agoraiq.storage import ProvenanceStorage
from agoraiq.web.api import create_app


class Env:
    def __init__(self, tmp_path: Path) -> None:
        self.root = tmp_path / "studies"
        self.storage = ProvenanceStorage(tmp_path / "ledger.db")
        self.tmp_path = tmp_path
        self.client = self.open()

    def open(self) -> TestClient:
        app = create_app(
            self.storage,
            self.tmp_path / "workspace",
            studies_root=self.root,
        )
        return TestClient(app)


@pytest.fixture
def env(tmp_path: Path) -> Env:
    return Env(tmp_path)


def _create(env: Env, name: str) -> dict:
    res = env.client.post("/api/studies", json={"name": name})
    assert res.status_code == 201, res.text
    return res.json()


def test_a_new_install_has_no_studies(env: Env) -> None:
    res = env.client.get("/api/studies")
    assert res.status_code == 200
    assert res.json() == {"studies": []}


def test_create_then_list_and_get(env: Env) -> None:
    made = _create(env, "AI in Congress")
    assert made["name"] == "AI in Congress"
    assert made["id"]
    assert made["read_only"] is False
    assert made["next_step"] == "sources"
    assert made["created_at"] and made["updated_at"]

    listed = env.client.get("/api/studies").json()["studies"]
    assert [s["id"] for s in listed] == [made["id"]]
    got = env.client.get(f"/api/studies/{made['id']}")
    assert got.status_code == 200
    assert got.json() == made


def test_each_study_gets_its_own_visible_folder(env: Env) -> None:
    made = _create(env, "AI in Congress")
    folders = [p for p in env.root.iterdir() if p.is_dir()]
    assert len(folders) == 1
    meta = json.loads((folders[0] / "study.json").read_text("utf-8"))
    assert meta["id"] == made["id"]
    assert meta["name"] == "AI in Congress"


def test_studies_survive_a_restart(env: Env) -> None:
    made = _create(env, "Persisted")
    reopened = env.open()
    ids = [s["id"] for s in reopened.get("/api/studies").json()["studies"]]
    assert ids == [made["id"]]


def test_newest_activity_comes_first(env: Env) -> None:
    first = _create(env, "First")
    second = _create(env, "Second")
    env.client.patch(f"/api/studies/{first['id']}", json={"name": "First!"})
    ids = [s["id"] for s in env.client.get("/api/studies").json()["studies"]]
    assert ids == [first["id"], second["id"]]


def test_rename_keeps_id_and_folder(env: Env) -> None:
    made = _create(env, "Old name")
    before = sorted(p.name for p in env.root.iterdir())
    res = env.client.patch(
        f"/api/studies/{made['id']}", json={"name": "New name"}
    )
    assert res.status_code == 200
    assert res.json()["id"] == made["id"]
    assert res.json()["name"] == "New name"
    assert sorted(p.name for p in env.root.iterdir()) == before
    got = env.client.get(f"/api/studies/{made['id']}").json()
    assert got["name"] == "New name"


def test_chinese_names_work(env: Env) -> None:
    made = _create(env, "国会中的人工智能")
    assert made["name"] == "国会中的人工智能"
    assert any(p.is_dir() for p in env.root.iterdir())


@pytest.mark.parametrize(
    "name", ["", "   ", "x" * 81, "bad\x00name", "line\nbreak"]
)
def test_bad_names_get_a_plain_message(env: Env, name: str) -> None:
    res = env.client.post("/api/studies", json={"name": name})
    assert res.status_code in (400, 422)
    assert not env.root.exists() or not list(env.root.iterdir())


def test_a_duplicate_name_is_refused_in_plain_words(env: Env) -> None:
    _create(env, "Same")
    res = env.client.post("/api/studies", json={"name": " same "})
    assert res.status_code == 409
    assert "already" in res.json()["detail"].lower()
    other = _create(env, "Other")
    res = env.client.patch(f"/api/studies/{other['id']}", json={"name": "SAME"})
    assert res.status_code == 409


def test_names_that_share_a_folder_name_still_work(env: Env) -> None:
    a = _create(env, "A b")
    b = _create(env, "a-b")
    assert a["id"] != b["id"]
    assert len([p for p in env.root.iterdir() if p.is_dir()]) == 2


@pytest.mark.parametrize("name", ["../escape", "a/b", "..\\win", "/abs"])
def test_path_like_names_cannot_leave_the_studies_folder(
    env: Env, name: str
) -> None:
    _create(env, name)
    root = env.root.resolve()
    for child in env.root.iterdir():
        assert child.resolve().parent == root
    assert not (env.tmp_path / "escape").exists()


def test_unknown_or_unsafe_ids_are_not_found(env: Env) -> None:
    for sid in ("nope", "..", "%2e%2e", "a" * 200):
        assert env.client.get(f"/api/studies/{sid}").status_code == 404
        res = env.client.patch(f"/api/studies/{sid}", json={"name": "X"})
        assert res.status_code == 404


def test_a_damaged_study_file_does_not_break_the_list(env: Env) -> None:
    _create(env, "Good")
    broken = env.root / "broken"
    broken.mkdir()
    (broken / "study.json").write_text("{not json", encoding="utf-8")
    (env.root / "stray-file.txt").write_text("x", encoding="utf-8")
    listed = env.client.get("/api/studies").json()["studies"]
    names = [s["name"] for s in listed]
    assert names == ["Good"]


def test_early_runs_study_appears_only_when_the_ledger_has_runs(
    env: Env,
) -> None:
    assert env.client.get("/api/studies").json() == {"studies": []}
    env.storage.create_run("An older run", str(env.tmp_path / "corpus"))
    env.storage.create_run("Another run", str(env.tmp_path / "corpus"))
    studies = env.client.get("/api/studies").json()["studies"]
    early = [s for s in studies if s["id"] == "early-runs"]
    assert len(early) == 1
    assert early[0]["read_only"] is True
    assert early[0]["run_count"] == 2


def test_early_runs_study_is_read_only(env: Env) -> None:
    env.storage.create_run("An older run", str(env.tmp_path / "corpus"))
    got = env.client.get("/api/studies/early-runs")
    assert got.status_code == 200
    res = env.client.patch("/api/studies/early-runs", json={"name": "Mine"})
    assert res.status_code == 403
    assert "read-only" in res.json()["detail"].lower()
    res = env.client.post("/api/studies", json={"name": "Early runs"})
    assert res.status_code == 409


def test_early_runs_comes_last_in_the_list(env: Env) -> None:
    env.storage.create_run("An older run", str(env.tmp_path / "corpus"))
    mine = _create(env, "Mine")
    ids = [s["id"] for s in env.client.get("/api/studies").json()["studies"]]
    assert ids == [mine["id"], "early-runs"]


def test_studies_location_comes_from_the_environment(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    where = tmp_path / "from-env"
    monkeypatch.setenv("AGORAIQ_STUDIES_DIR", str(where))
    storage = ProvenanceStorage(tmp_path / "ledger.db")
    client = TestClient(create_app(storage, tmp_path / "workspace"))
    res = client.post("/api/studies", json={"name": "Env study"})
    assert res.status_code == 201
    assert (where / "env-study" / "study.json").exists()


def test_listing_never_creates_the_studies_folder(env: Env) -> None:
    env.client.get("/api/studies")
    assert not env.root.exists()
