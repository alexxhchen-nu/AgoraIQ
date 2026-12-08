"""Sources of a Study: uploaded files and built-in datasets.

Files are stored byte for byte under the Study's own folder, one sub-folder
per source, and are never changed afterwards. A small ``sources.json`` lists
what was added, where it came from and how many documents it holds. Counting
runs the usual ingestion (which also masks personal data in memory only).
"""

from __future__ import annotations

import hashlib
import json
import re
import shutil
import uuid
from datetime import UTC, datetime
from pathlib import Path

from pydantic import BaseModel

from agoraiq.datasets import list_builtin_datasets, materialize_dataset
from agoraiq.pii import ingest_and_redact_corpus
from agoraiq.studies import StudyError

MAX_FILE_BYTES = 20 * 1024 * 1024
TYPES = (
    ".txt",
    ".md",
    ".csv",
    ".json",
    ".jsonl",
    ".html",
    ".htm",
    ".pdf",
    ".docx",
)
_MANIFEST = "sources.json"
_DIR = "sources"


class SourceRecord(BaseModel):
    """One source that was added to a Study."""

    id: str
    name: str
    origin: str  # "upload", "dataset" or "hearings"
    size_bytes: int
    documents: int
    added_at: str
    key: str  # sha-256 of an upload, or "dataset:<id>"


class AddResult(BaseModel):
    """What happened to one file or dataset."""

    name: str
    status: str  # "added", "failed" or "duplicate"
    code: str = ""  # why, for the interface to word in its own language
    reason: str = ""
    size_bytes: int = 0
    documents: int = 0


def safe_name(raw: str) -> str:
    """The last part of a file name, with nothing that could leave a folder."""
    name = re.split(r"[\\/]", raw)[-1]
    name = "".join(c for c in name if c.isprintable() and c not in '<>:"|?*')
    name = name.strip().lstrip(".")
    return name[:120] or "file"


def summary_of(items: list[SourceRecord]) -> dict:
    """Totals and limits for a list of sources (also used when empty)."""
    return {
        "sources": [i.model_dump(exclude={"key"}) for i in items],
        "totals": {
            "sources": len(items),
            "documents": sum(i.documents for i in items),
            "bytes": sum(i.size_bytes for i in items),
        },
        "limits": {
            "max_file_mb": MAX_FILE_BYTES // (1024 * 1024),
            "types": list(TYPES),
        },
    }


def _now() -> str:
    return datetime.now(UTC).isoformat()


class SourcesStore:
    """The sources of one Study folder."""

    def __init__(self, folder: Path) -> None:
        self.folder = folder
        self._manifest = folder / _MANIFEST
        self._dir = folder / _DIR

    # ── reading ──────────────────────────────────────────────────────
    def _read(self) -> list[SourceRecord]:
        try:
            data = json.loads(self._manifest.read_text(encoding="utf-8"))
            return [SourceRecord.model_validate(x) for x in data]
        except (OSError, ValueError):
            return []

    def summary(self) -> dict:
        return summary_of(self._read())

    # ── writing ──────────────────────────────────────────────────────
    def _save(self, items: list[SourceRecord]) -> None:
        self.folder.mkdir(parents=True, exist_ok=True)
        tmp = self._manifest.with_suffix(".json.tmp")
        tmp.write_text(
            json.dumps(
                [i.model_dump() for i in items],
                ensure_ascii=False,
                indent=2,
            ),
            encoding="utf-8",
        )
        tmp.replace(self._manifest)

    def add_upload(
        self, raw_name: str, data: bytes, origin: str = "upload"
    ) -> AddResult:
        name = safe_name(raw_name)
        suffix = Path(name).suffix.lower()
        if suffix not in TYPES:
            kind = suffix.lstrip(".") or "unknown"
            return AddResult(
                name=name,
                status="failed",
                code="unsupported_type",
                reason=(
                    f"Files of type {kind} are not supported. Use "
                    + ", ".join(t.lstrip(".") for t in TYPES)
                    + "."
                ),
            )
        if len(data) == 0:
            return AddResult(
                name=name,
                status="failed",
                code="empty",
                reason="The file is empty.",
            )
        if len(data) > MAX_FILE_BYTES:
            mb = MAX_FILE_BYTES // (1024 * 1024)
            return AddResult(
                name=name,
                status="failed",
                code="too_large",
                reason=f"The file is too large. The limit is {mb} MB.",
                size_bytes=len(data),
            )
        key = hashlib.sha256(data).hexdigest()
        items = self._read()
        if any(i.key == key for i in items):
            return AddResult(
                name=name,
                status="duplicate",
                code="duplicate",
                reason="This file is already in the Study.",
                size_bytes=len(data),
            )
        sid = uuid.uuid4().hex[:12]
        target = self._dir / sid
        target.mkdir(parents=True, exist_ok=True)
        (target / name).write_bytes(data)
        try:
            documents = int(ingest_and_redact_corpus(target)["document_count"])
        except Exception:  # noqa: BLE001 - any reader failure is a plain message
            shutil.rmtree(target, ignore_errors=True)
            return AddResult(
                name=name,
                status="failed",
                code="unreadable",
                reason="This file could not be read.",
                size_bytes=len(data),
            )
        if documents < 1:
            shutil.rmtree(target, ignore_errors=True)
            return AddResult(
                name=name,
                status="failed",
                code="no_text",
                reason="No readable text was found in this file.",
                size_bytes=len(data),
            )
        items.append(
            SourceRecord(
                id=sid,
                name=name,
                origin=origin,
                size_bytes=len(data),
                documents=documents,
                added_at=_now(),
                key=key,
            )
        )
        self._save(items)
        return AddResult(
            name=name,
            status="added",
            size_bytes=len(data),
            documents=documents,
        )

    def add_dataset(self, dataset_id: str) -> AddResult:
        known = {d.dataset_id: d for d in list_builtin_datasets()}
        if dataset_id not in known:
            raise StudyError(
                "invalid", "That built-in dataset does not exist."
            )
        meta = known[dataset_id]
        key = f"dataset:{dataset_id}"
        items = self._read()
        if any(i.key == key for i in items):
            return AddResult(
                name=meta.title,
                status="duplicate",
                code="duplicate",
                reason="This dataset is already in the Study.",
            )
        sid = uuid.uuid4().hex[:12]
        target = self._dir / sid
        out = materialize_dataset(dataset_id, target)
        size = out.stat().st_size
        items.append(
            SourceRecord(
                id=sid,
                name=meta.title,
                origin="dataset",
                size_bytes=size,
                documents=meta.document_count,
                added_at=_now(),
                key=key,
            )
        )
        self._save(items)
        return AddResult(
            name=meta.title,
            status="added",
            size_bytes=size,
            documents=meta.document_count,
        )
