"""Sources of a Study through the HTTP API (ticket study-ui/04).

Material arrives by upload or by choosing a built-in dataset. There is no
way to name a local folder. Original files are stored byte for byte; the
summary reports counts and where each source came from.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from agoraiq import study_sources
from agoraiq.datasets import list_builtin_datasets
from agoraiq.storage import ProvenanceStorage
from agoraiq.web.api import create_app


class Env:
    def __init__(self, tmp_path: Path) -> None:
        self.tmp_path = tmp_path
        self.root = tmp_path / "studies"
        self.storage = ProvenanceStorage(tmp_path / "ledger.db")
        self.client = self.open()

    def open(self) -> TestClient:
        app = create_app(
            self.storage, self.tmp_path / "ws", studies_root=self.root
        )
        return TestClient(app)

    def study(self, name: str = "S") -> str:
        return self.client.post("/api/studies", json={"name": name}).json()[
            "id"
        ]

    def upload(self, sid: str, files: list[tuple[str, bytes]]):
        return self.client.post(
            f"/api/studies/{sid}/sources/files",
            files=[
                ("files", (n, b, "application/octet-stream"))
                for n, b in files
            ],
        )

    def summary(self, sid: str) -> dict:
        return self.client.get(f"/api/studies/{sid}/sources").json()

    def study_json(self, sid: str) -> dict:
        return self.client.get(f"/api/studies/{sid}").json()


@pytest.fixture
def env(tmp_path: Path) -> Env:
    return Env(tmp_path)


def test_a_new_study_has_no_sources(env: Env) -> None:
    sid = env.study()
    data = env.summary(sid)
    assert data["sources"] == []
    assert data["totals"] == {"sources": 0, "documents": 0, "bytes": 0}
    assert data["limits"]["max_file_mb"] == 20
    assert ".txt" in data["limits"]["types"]


def test_uploading_a_text_file_adds_a_source(env: Env) -> None:
    sid = env.study()
    body = b"Speaker one said hello. Mail me at jane@example.com today."
    res = env.upload(sid, [("notes.txt", body)])
    assert res.status_code == 200
    item = res.json()["results"][0]
    assert item["name"] == "notes.txt"
    assert item["status"] == "added"
    assert item["documents"] == 1
    data = env.summary(sid)
    assert data["totals"]["sources"] == 1
    assert data["totals"]["documents"] == 1
    assert data["sources"][0]["origin"] == "upload"
    assert data["sources"][0]["name"] == "notes.txt"


def test_the_original_file_is_kept_byte_for_byte(env: Env) -> None:
    sid = env.study()
    body = b"Contact jane@example.com\r\nSecond line\n"
    env.upload(sid, [("notes.txt", body)])
    stored = [p for p in env.root.rglob("notes.txt")]
    assert len(stored) == 1
    assert stored[0].read_bytes() == body


def test_a_csv_with_a_text_column_counts_every_row(env: Env) -> None:
    sid = env.study()
    csv = b"speaker,text\nA,first remark\nB,second remark\nA,third remark\n"
    res = env.upload(sid, [("turns.csv", csv)])
    assert res.json()["results"][0]["documents"] == 3
    assert env.summary(sid)["totals"]["documents"] == 3


def test_adding_a_source_finishes_the_sources_step(env: Env) -> None:
    sid = env.study()
    assert env.study_json(sid)["next_step"] == "sources"
    env.upload(sid, [("a.txt", b"hello world")])
    study = env.study_json(sid)
    assert study["done_count"] == 1
    assert study["next_step"] == "coding"


def test_an_unsupported_type_is_refused_in_plain_words(env: Env) -> None:
    sid = env.study()
    res = env.upload(sid, [("image.png", b"\x89PNG....")])
    item = res.json()["results"][0]
    assert item["status"] == "failed"
    assert "png" in item["reason"].lower()
    assert env.summary(sid)["totals"]["sources"] == 0
    assert env.study_json(sid)["done_count"] == 0
    assert not list(env.root.rglob("image.png"))


def test_an_empty_file_is_refused(env: Env) -> None:
    sid = env.study()
    item = env.upload(sid, [("empty.txt", b"")]).json()["results"][0]
    assert item["status"] == "failed"
    assert "empty" in item["reason"].lower()


def test_a_file_over_the_limit_is_refused(
    env: Env, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(study_sources, "MAX_FILE_BYTES", 100)
    sid = env.study()
    item = env.upload(sid, [("big.txt", b"x" * 101)]).json()["results"][0]
    assert item["status"] == "failed"
    assert "too large" in item["reason"].lower()
    assert env.summary(sid)["totals"]["sources"] == 0


def test_the_same_content_twice_is_skipped_as_a_duplicate(env: Env) -> None:
    sid = env.study()
    env.upload(sid, [("one.txt", b"same words here")])
    res = env.upload(sid, [("two.txt", b"same words here")])
    item = res.json()["results"][0]
    assert item["status"] == "duplicate"
    assert env.summary(sid)["totals"]["sources"] == 1


def test_each_file_in_a_batch_succeeds_or_fails_on_its_own(env: Env) -> None:
    sid = env.study()
    res = env.upload(
        sid,
        [("good.txt", b"fine"), ("bad.exe", b"MZ"), ("also.md", b"# fine")],
    ).json()["results"]
    assert [r["status"] for r in res] == ["added", "failed", "added"]
    assert env.summary(sid)["totals"]["sources"] == 2


def test_file_names_cannot_escape_the_study_folder(env: Env) -> None:
    sid = env.study()
    env.upload(sid, [("../../evil.txt", b"x y z"), ("..\\..\\evil2.txt", b"q")])
    for name in ("evil.txt", "evil2.txt"):
        assert not (env.tmp_path / name).exists()
        assert not (env.root.parent / name).exists()
    for child in env.root.rglob("*"):
        assert env.root.resolve() in child.resolve().parents or (
            child.resolve() == env.root.resolve()
        )


def test_sources_survive_a_restart(env: Env) -> None:
    sid = env.study()
    env.upload(sid, [("a.txt", b"persist me")])
    reopened = env.open()
    data = reopened.get(f"/api/studies/{sid}/sources").json()
    assert data["totals"]["sources"] == 1


def test_a_built_in_dataset_can_be_added_once(env: Env) -> None:
    sid = env.study()
    ds = list_builtin_datasets()[0]
    res = env.client.post(
        f"/api/studies/{sid}/sources/datasets",
        json={"dataset_id": ds.dataset_id},
    )
    assert res.status_code == 200
    item = res.json()["results"][0]
    assert item["status"] == "added"
    assert item["documents"] == ds.document_count
    again = env.client.post(
        f"/api/studies/{sid}/sources/datasets",
        json={"dataset_id": ds.dataset_id},
    )
    assert again.json()["results"][0]["status"] == "duplicate"
    data = env.summary(sid)
    assert data["totals"]["sources"] == 1
    assert data["sources"][0]["origin"] == "dataset"
    assert env.study_json(sid)["done_count"] == 1


def test_an_unknown_dataset_is_refused(env: Env) -> None:
    sid = env.study()
    res = env.client.post(
        f"/api/studies/{sid}/sources/datasets", json={"dataset_id": "nope"}
    )
    assert res.status_code == 400


def test_no_request_can_name_a_local_folder(env: Env) -> None:
    sid = env.study()
    ds = list_builtin_datasets()[0]
    res = env.client.post(
        f"/api/studies/{sid}/sources/datasets",
        json={
            "dataset_id": ds.dataset_id,
            "target_directory": str(env.tmp_path / "x"),
        },
    )
    assert res.status_code == 422
    assert not (env.tmp_path / "x").exists()


def test_early_runs_and_unknown_studies_cannot_take_sources(
    env: Env,
) -> None:
    env.storage.create_run("Old", str(env.tmp_path / "c"))
    res = env.upload("early-runs", [("a.txt", b"x")])
    assert res.status_code == 403
    assert env.upload("0123456789ab", [("a.txt", b"x")]).status_code == 404
    missing = env.client.get("/api/studies/0123456789ab/sources")
    assert missing.status_code == 404
    assert env.client.get("/api/studies/early-runs/sources").status_code == 200


def test_uploading_nothing_is_a_plain_error(env: Env) -> None:
    sid = env.study()
    res = env.client.post(f"/api/studies/{sid}/sources/files")
    assert res.status_code in (400, 422)
