"""The jobs a Study can run. The first is fetching congressional hearings."""

from __future__ import annotations

import json
import re
from collections.abc import Callable
from pathlib import Path
from typing import Any

from agoraiq.hearings import hearing_records
from agoraiq.jobs import JobContext, JobError, JobHooks
from agoraiq.sources import resolve_api_key
from agoraiq.studies import StudyStore
from agoraiq.study_sources import SourcesStore


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.casefold()).strip("-")[:40] or "q"


def hearings_job(
    *,
    folder: Path,
    study_id: str,
    studies: StudyStore,
    query: str,
    count: int,
    hooks: JobHooks,
) -> Callable[[JobContext], dict[str, Any]]:
    """Search GovInfo, download each hearing, then add them as one source.

    Nothing in the Study changes until the last step, so cancelling earlier
    leaves it as it was.
    """

    def run(ctx: JobContext) -> dict[str, Any]:
        key = resolve_api_key("GOVINFO_API_KEY") or None
        ctx.report(0.0, "searching")
        try:
            hits = hooks.search(query, limit=count, api_key=key)
        except ValueError as exc:
            raise JobError(
                "no_results", "No hearings were found for that search."
            ) from exc
        ctx.check()

        rows: list[dict[str, Any]] = []
        for i, hit in enumerate(hits):
            ctx.check()
            ctx.report(i / (len(hits) + 1), "fetching")
            package_id = str(hit.get("packageId") or "")
            try:
                transcript = hooks.fetch_text(
                    package_id, api_key=key or "DEMO_KEY"
                )
            except Exception:  # noqa: BLE001 - one hearing, not all
                continue
            rows.extend(
                hearing_records(
                    transcript,
                    package_id=package_id,
                    title=str(hit.get("title") or package_id),
                )
            )
        ctx.check()
        if not rows:
            raise JobError(
                "no_text", "No hearing text could be downloaded."
            )

        ctx.report(len(hits) / (len(hits) + 1), "saving")
        data = "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows)
        added = SourcesStore(folder).add_upload(
            f"hearings-{_slug(query)}.jsonl",
            data.encode("utf-8"),
            origin="hearings",
        )
        if added.status == "duplicate":
            raise JobError(
                "duplicate", "These hearings are already in the Study."
            )
        if added.status != "added":
            raise JobError("no_text", "No hearing text could be used.")
        studies.complete_step(study_id, "sources")
        return {"hearings": len(hits), "documents": added.documents}

    return run
