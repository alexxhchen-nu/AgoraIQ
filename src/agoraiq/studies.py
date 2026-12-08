"""Studies: a named piece of research with its own visible folder.

A Study is one folder under the Studies location (``~/AgoraIQ`` by default)
holding a small ``study.json``. The provenance ledger and API keys stay in
the hidden ``~/.agoraiq`` folder (ADR 0003). Runs that existed before
Studies are shown as one read-only "early runs" Study.
"""

from __future__ import annotations

import json
import os
import re
import uuid
from datetime import UTC, datetime
from pathlib import Path

from pydantic import BaseModel, Field, computed_field

from agoraiq.storage import ProvenanceStorage

EARLY_RUNS_ID = "early-runs"
EARLY_RUNS_NAME = "Early runs"
MAX_NAME = 80
# The five Study steps, in the order a Researcher usually meets them.
STEPS = ("sources", "coding", "adjudication", "twin_world", "report")
_META = "study.json"
_ID = re.compile(r"^[0-9a-f]{12}$")


class StepState(BaseModel):
    """One Study step and where it stands."""

    id: str
    status: str  # "done", "next" (the first step not done) or "todo"


class Study(BaseModel):
    """One Study as the interface sees it."""

    id: str
    name: str
    created_at: str
    updated_at: str
    read_only: bool = False
    run_count: int | None = None
    done_steps: list[str] = Field(default_factory=list)

    @computed_field  # type: ignore[prop-decorator]
    @property
    def steps(self) -> list[StepState]:
        """Status of each step. Read-only Studies have none."""
        if self.read_only:
            return []
        first_open = next(
            (x for x in STEPS if x not in self.done_steps), None
        )
        return [
            StepState(
                id=x,
                status=(
                    "done"
                    if x in self.done_steps
                    else "next"
                    if x == first_open
                    else "todo"
                ),
            )
            for x in STEPS
        ]

    @computed_field  # type: ignore[prop-decorator]
    @property
    def next_step(self) -> str:
        """The first step not done, or the report when all are done."""
        if self.read_only:
            return "report"
        return next((x for x in STEPS if x not in self.done_steps), "report")

    @computed_field  # type: ignore[prop-decorator]
    @property
    def done_count(self) -> int:
        """How many steps are done."""
        return 0 if self.read_only else len(set(self.done_steps) & set(STEPS))


class StudyError(Exception):
    """A refusal with a plain-language message. ``kind`` picks the status."""

    def __init__(self, kind: str, message: str) -> None:
        super().__init__(message)
        self.kind = kind
        self.message = message


def default_studies_root() -> Path:
    """Where Studies live: ``AGORAIQ_STUDIES_DIR`` or ``~/AgoraIQ``."""
    env = os.environ.get("AGORAIQ_STUDIES_DIR", "").strip()
    return Path(env).expanduser() if env else Path.home() / "AgoraIQ"


def _now() -> str:
    return datetime.now(UTC).isoformat()


def clean_name(raw: str) -> str:
    """Trim and check a Study name; raise ``StudyError`` in plain words."""
    name = raw.strip()
    if not name:
        raise StudyError("invalid", "Give the Study a name.")
    if len(name) > MAX_NAME:
        raise StudyError(
            "invalid", f"Use {MAX_NAME} characters or fewer for the name."
        )
    if not name.isprintable():
        raise StudyError(
            "invalid", "The name has characters that cannot be shown."
        )
    return name


def _slug(name: str) -> str:
    """A folder name from a Study name. Never contains a path separator."""
    s = re.sub(r"[^\w]+", "-", name.casefold(), flags=re.UNICODE)
    s = s.replace("_", "-").strip("-")
    return s[:60].strip("-") or "study"


def _same(a: str, b: str) -> bool:
    return a.strip().casefold() == b.strip().casefold()


class StudyStore:
    """Reads and writes Study folders. Touches disk only when asked."""

    def __init__(self, root: Path, storage: ProvenanceStorage) -> None:
        self.root = root
        self._storage = storage

    # ── reading ──────────────────────────────────────────────────────
    def _read_all(self) -> list[tuple[Path, Study]]:
        if not self.root.is_dir():
            return []
        found: list[tuple[Path, Study]] = []
        for folder in sorted(self.root.iterdir()):
            meta = folder / _META
            if not folder.is_dir() or not meta.is_file():
                continue
            try:
                data = json.loads(meta.read_text(encoding="utf-8"))
                found.append((folder, Study.model_validate(data)))
            except (OSError, ValueError):
                continue  # a damaged file must not break the list
        return found

    def _early_runs(self) -> Study | None:
        runs = self._storage.list_runs(limit=100_000)
        if not runs:
            return None
        newest = max(r.updated_at for r in runs)
        oldest = min(r.created_at for r in runs)
        return Study(
            id=EARLY_RUNS_ID,
            name=EARLY_RUNS_NAME,
            created_at=oldest,
            updated_at=newest,
            read_only=True,
            run_count=len(runs),
        )

    def list(self) -> list[Study]:
        mine = sorted(
            (s for _, s in self._read_all()),
            key=lambda s: s.updated_at,
            reverse=True,
        )
        early = self._early_runs()
        return [*mine, early] if early else mine

    def get(self, study_id: str) -> Study:
        if study_id == EARLY_RUNS_ID:
            early = self._early_runs()
            if early:
                return early
        elif _ID.match(study_id):
            for _, study in self._read_all():
                if study.id == study_id:
                    return study
        raise StudyError("not_found", "That Study does not exist.")

    # ── writing ──────────────────────────────────────────────────────
    def _check_free(self, name: str, except_id: str | None = None) -> None:
        taken = [EARLY_RUNS_NAME] + [
            s.name for _, s in self._read_all() if s.id != except_id
        ]
        if any(_same(name, t) for t in taken):
            raise StudyError(
                "duplicate", "A Study with this name already exists."
            )

    def _free_folder(self, name: str) -> Path:
        base = _slug(name)
        taken = (
            {p.name for p in self.root.iterdir()}
            if self.root.exists()
            else set()
        )
        pick, n = base, 1
        while pick in taken:
            n += 1
            pick = f"{base}-{n}"
        return self.root / pick

    @staticmethod
    def _write(folder: Path, study: Study) -> None:
        tmp = folder / f"{_META}.tmp"
        tmp.write_text(
            json.dumps(
                study.model_dump(
                    exclude={"steps", "next_step", "done_count"}
                ),
                ensure_ascii=False,
                indent=2,
            ),
            encoding="utf-8",
        )
        tmp.replace(folder / _META)

    def create(self, raw_name: str) -> Study:
        name = clean_name(raw_name)
        self._check_free(name)
        self.root.mkdir(parents=True, exist_ok=True)
        folder = self._free_folder(name)
        folder.mkdir()
        now = _now()
        study = Study(
            id=uuid.uuid4().hex[:12],
            name=name,
            created_at=now,
            updated_at=now,
        )
        self._write(folder, study)
        return study

    def rename(self, study_id: str, raw_name: str) -> Study:
        if study_id == EARLY_RUNS_ID:
            raise StudyError(
                "read_only", "Early runs is read-only and cannot be changed."
            )
        if not _ID.match(study_id):
            raise StudyError("not_found", "That Study does not exist.")
        name = clean_name(raw_name)
        for folder, study in self._read_all():
            if study.id == study_id:
                self._check_free(name, except_id=study_id)
                updated = study.model_copy(
                    update={"name": name, "updated_at": _now()}
                )
                self._write(folder, updated)
                return updated
        raise StudyError("not_found", "That Study does not exist.")

    def complete_step(self, study_id: str, step: str) -> Study:
        """Record that a step is done. Later tickets call this when a step
        finishes. Finishing a step twice counts once."""
        if study_id == EARLY_RUNS_ID:
            raise StudyError(
                "read_only", "Early runs is read-only and cannot be changed."
            )
        if step not in STEPS:
            raise StudyError("invalid", f"Unknown step: {step}.")
        if not _ID.match(study_id):
            raise StudyError("not_found", "That Study does not exist.")
        for folder, study in self._read_all():
            if study.id == study_id:
                done = list(study.done_steps)
                if step not in done:
                    done.append(step)
                updated = study.model_copy(
                    update={"done_steps": done, "updated_at": _now()}
                )
                self._write(folder, updated)
                return updated
        raise StudyError("not_found", "That Study does not exist.")

    def folder(self, study_id: str) -> Path:
        """The folder of a Study that can take changes."""
        if study_id == EARLY_RUNS_ID:
            raise StudyError(
                "read_only", "Early runs is read-only and cannot be changed."
            )
        if not _ID.match(study_id):
            raise StudyError("not_found", "That Study does not exist.")
        for folder, study in self._read_all():
            if study.id == study_id:
                return folder
        raise StudyError("not_found", "That Study does not exist.")
