"""The committed hearing corpus that GitHub Pages publishes.

`.github/workflows/pages.yml` runs `agora demo-site --corpus` on this file,
so these checks guard what goes public.
"""

from __future__ import annotations

import json
from pathlib import Path

from typer.testing import CliRunner

from agoraiq.cli import app

ROOT = Path(__file__).resolve().parents[1]
CORPUS = ROOT / "demo" / "corpus" / "ai-hearings.jsonl"
WORKFLOW = ROOT / ".github" / "workflows" / "pages.yml"


def _rows() -> list[dict]:
    lines = CORPUS.read_text(encoding="utf-8").splitlines()
    return [json.loads(line) for line in lines if line.strip()]


def test_corpus_names_speakers_by_role_only() -> None:
    rows = _rows()
    assert len(rows) > 100
    assert {r["speaker"] for r in rows} <= {
        "chair",
        "committee_member",
        "witness",
    }
    # Every turn comes from a GovInfo congressional hearing package.
    assert all(r["doc_id"].startswith("CHRG-") for r in rows)


def test_every_hearing_is_listed_in_the_notice() -> None:
    notice = (CORPUS.parent / "NOTICE.md").read_text(encoding="utf-8")
    packages = {r["metadata"]["package_id"] for r in _rows()}
    for package in packages:
        assert f"https://www.govinfo.gov/app/details/{package}" in notice


def test_published_page_builds_and_loads_nothing_external(
    tmp_path: Path,
) -> None:
    res = CliRunner().invoke(
        app, ["demo-site", "--corpus", str(CORPUS), "--out", str(tmp_path)]
    )
    assert res.exit_code == 0, res.stdout
    html = (tmp_path / "index.html").read_text(encoding="utf-8")
    assert "://" not in html
    assert "innerHTML" not in html


def test_pages_workflow_builds_from_the_committed_corpus() -> None:
    wf = WORKFLOW.read_text(encoding="utf-8")
    assert "demo/corpus/ai-hearings.jsonl" in wf
    assert "actions/deploy-pages" in wf
    # The optional React build is previewed next to the default page.
    assert "--ui react" in wf and "_site/react" in wf
    # No secrets are needed: the build never calls GovInfo.
    assert "secrets." not in wf
