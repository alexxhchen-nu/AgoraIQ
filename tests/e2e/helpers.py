"""Shared opaque-box helpers and artifact validators for AgoraIQ E2E tests.

All imports of ``agoraiq`` v0.3.0 modules, ``typer``, and ``fastapi`` are kept
lazy inside functions so ``pytest tests/e2e --collect-only`` always succeeds
even when concurrent milestones are still under development.
"""

from __future__ import annotations

import csv
import hashlib
import json
import re
import sqlite3
from pathlib import Path
from typing import Any, Callable

LLM_API_KEY_ENV_VARS: tuple[str, ...] = (
    "OPENAI_API_KEY",
    "ANTHROPIC_API_KEY",
    "GEMINI_API_KEY",
    "GOOGLE_API_KEY",
    "OPENROUTER_API_KEY",
    "DEEPSEEK_API_KEY",
    "LITELLM_API_KEY",
    "AGORAIQ_API_BASE",
    "OPENAI_API_BASE",
    "AGORAIQ_OAUTH_TOKEN",
    "GOOGLE_APPLICATION_CREDENTIALS",
    "AGORAIQ_MODEL",
)

BUILTIN_DATASET_IDS: tuple[str, ...] = (
    "municipal_ai_hearings",
    "climate_grid_forum",
    "civic_housing_survey",
)

DYNAMICS_MODEL_NAMES: tuple[str, ...] = (
    "hegselmann_krause",
    "deffuant_weisbuch",
    "friedkin_johnsen",
    "backfire_polarization",
)

INTERVENTION_STRATEGY_NAMES: tuple[str, ...] = (
    "framing_shock",
    "bridge_tie_injection",
    "hub_inoculation",
    "norm_broadcast",
)

EXTERNAL_URL_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r'src\s*=\s*["\']?(?:https?:)?//', re.IGNORECASE),
    re.compile(r'href\s*=\s*["\']?(?:https?:)?//', re.IGNORECASE),
    re.compile(r"url\(\s*['\"]?(?:https?:)?//", re.IGNORECASE),
    re.compile(r"@import\s+['\"]?(?:https?:)?//", re.IGNORECASE),
)

XSS_SCRIPT_BREAKOUT = '</script><script>alert("xss")</script>'
XSS_IMG_PAYLOAD = "<img src=x onerror=alert(1)>"


def extract_ingested_records(result: Any) -> list[dict[str, Any]]:
    """Normalize ``ingest_and_redact_corpus`` output to a list of records.

    Handles both the v0.2.0 wrapper dict (``{"records": [...], ...}``) and a
    direct ``list[dict]`` return value per PROJECT.md Interface Contract #1.
    """
    if isinstance(result, dict):
        assert "records" in result, "Expected 'records' key in ingestion dict"
        records = result["records"]
    else:
        records = result
    assert isinstance(records, list), f"Expected list, got {type(records)}"
    return records


def extract_dataset_id(summary: Any) -> str:
    """Extract canonical dataset identifier from a DatasetSummary or dict."""
    if isinstance(summary, dict):
        val = summary.get("dataset_id") or summary.get("id")
    else:
        val = getattr(summary, "dataset_id", None) or getattr(
            summary, "id", None
        )
    assert isinstance(val, str) and val, f"Missing dataset id in {summary!r}"
    return val


def extract_dataset_doc_count(summary: Any) -> int:
    """Extract document count from a DatasetSummary or dict."""
    if isinstance(summary, dict):
        for key in ("doc_count", "document_count", "num_docs", "size"):
            if key in summary:
                return int(summary[key])
    else:
        for attr in ("doc_count", "document_count", "num_docs", "size"):
            val = getattr(summary, attr, None)
            if val is not None:
                return int(val)
    raise AssertionError(f"Could not find doc count field in {summary!r}")


def sha256_file(path: Path) -> str:
    """Compute hex SHA-256 digest for a file on disk."""
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_structured_csv(
    target_dir: Path,
    filename: str,
    rows: list[dict[str, Any]],
    fieldnames: list[str] | None = None,
) -> Path:
    """Write a deterministic UTF-8 CSV file into ``target_dir``."""
    target_dir.mkdir(parents=True, exist_ok=True)
    out_path = target_dir / filename
    cols = fieldnames or (list(rows[0].keys()) if rows else ["doc_id", "text"])
    with out_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=cols)
        writer.writeheader()
        for row in rows:
            writer.writerow(row)
    return out_path


def write_structured_jsonl(
    target_dir: Path,
    filename: str,
    rows: list[dict[str, Any]],
) -> Path:
    """Write a deterministic UTF-8 JSONL file into ``target_dir``."""
    target_dir.mkdir(parents=True, exist_ok=True)
    out_path = target_dir / filename
    lines = [json.dumps(row, ensure_ascii=False) for row in rows]
    out_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return out_path


def write_custom_codebook_json(
    path: Path,
    *,
    name: str = "Civic Policy Custom Codebook",
    domain: str = "municipal_policy",
    codes: list[dict[str, Any]] | None = None,
) -> Path:
    """Write a custom JSON codebook file conforming to ``Codebook``."""
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "name": name,
        "domain": domain,
        "codes": codes
        if codes is not None
        else [
            {
                "code_id": "PUBLIC_TRANSIT",
                "label": "Public Transit Investment",
                "description": "Support for rail, buses, and commuter equity.",
                "keywords": ["transit", "rail", "commuter", "bus"],
                "polarity_weight": 0.65,
            },
            {
                "code_id": "HOUSING_COST",
                "label": "Housing Affordability Pressure",
                "description": "Concerns about rent, zoning, and eviction.",
                "keywords": ["rent", "housing", "zoning", "eviction"],
                "polarity_weight": -0.55,
            },
            {
                "code_id": "OVERSIGHT_DEMAND",
                "label": "Democratic Oversight",
                "description": "Calls for audits, hearings, and transparency.",
                "keywords": ["audit", "oversight", "transparency", "hearing"],
                "polarity_weight": 0.35,
            },
        ],
    }
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return path


def build_polarized_corpus_records() -> list[dict[str, Any]]:
    """Return a deterministic 4-doc polarized corpus for simulation tests."""
    texts = [
        (
            "doc_pro_1",
            "Civic deliberation and transparent public oversight build deep "
            "institutional trust and collective equity across neighborhoods.",
        ),
        (
            "doc_pro_2",
            "Community innovation and technology optimism create fair shared "
            "prosperity when democratic deliberation guides public hearings.",
        ),
        (
            "doc_con_1",
            "Economic precarity, rising rent, and elite skepticism fuel "
            "anger against unaccountable insiders ignoring working families.",
        ),
        (
            "doc_con_2",
            "Working residents face severe economic precarity and reject "
            "closed-door elite policies that worsen neighborhood inequality.",
        ),
    ]
    records: list[dict[str, Any]] = []
    for doc_id, text in texts:
        records.append(
            {
                "doc_id": doc_id,
                "filename": f"{doc_id}.txt",
                "sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(),
                "char_length": len(text),
                "redaction_counts": {
                    "email": 0,
                    "id": 0,
                    "phone": 0,
                    "handle": 0,
                },
                "sanitized_text": text,
            }
        )
    return records


def make_polarized_agents(
    n: int = 12,
    seed: int = 42,
) -> list[Any]:
    """Compile grounded polarized agents using public v0.2.0+ APIs."""
    from agoraiq.codebook import run_dual_pass_coding
    from agoraiq.simulator import compile_grounded_agents

    records = build_polarized_corpus_records()
    annotations, _ = run_dual_pass_coding(records, force_offline=True)
    return compile_grounded_agents(
        records, annotations, min_agents=n, seed=seed
    )


def assert_valid_simulation_result(
    sim: Any,
    *,
    expected_ticks: int,
    expected_model: str | None = None,
) -> None:
    """Assert scientific and structural invariants on a simulation result."""
    assert sim.ticks == expected_ticks
    assert len(sim.baseline_trajectory) == expected_ticks + 1
    assert len(sim.counterfactual_trajectory) == expected_ticks + 1
    if expected_model is not None:
        assert str(sim.dynamics_model) == expected_model

    base0 = sim.baseline_trajectory[0]
    cf0 = sim.counterfactual_trajectory[0]
    assert base0.tick == 0 and cf0.tick == 0
    assert base0.mean_opinion == cf0.mean_opinion
    assert base0.polarization_index == cf0.polarization_index

    for traj in (sim.baseline_trajectory, sim.counterfactual_trajectory):
        for idx, m in enumerate(traj):
            assert m.tick == idx
            assert -1.0 <= m.mean_opinion <= 1.0
            assert m.opinion_std >= 0.0
            assert 0.0 <= m.polarization_index <= 1.0
            assert m.consensus_clusters >= 1
            assert m.active_edges >= 0


def assert_exact_span_grounding(
    records: list[dict[str, Any]],
    annotations: list[Any],
) -> None:
    """Verify every annotation quote matches its exact source char span."""
    by_doc = {r["doc_id"]: r["sanitized_text"] for r in records}
    for ann in annotations:
        text = by_doc[ann.doc_id]
        assert ann.start_char >= 0
        assert ann.end_char > ann.start_char
        assert text[ann.start_char : ann.end_char] == ann.quote


def assert_air_gapped_html(html: str) -> None:
    """Verify HTML has zero external CDN/network resource references."""
    assert "<!DOCTYPE html>" in html or "<!doctype html>" in html
    for pattern in EXTERNAL_URL_PATTERNS:
        match = pattern.search(html)
        assert match is None, f"External URL reference found: {match.group(0)}"


def assert_no_raw_pii(text: str, raw_tokens: list[str]) -> None:
    """Assert none of the raw PII tokens appear anywhere in ``text``."""
    for token in raw_tokens:
        assert token not in text, f"Raw PII token leaked: {token!r}"


def extract_embedded_json(html: str) -> dict[str, Any]:
    """Parse embedded ``<script id="agora-data">`` JSON payload from HTML."""
    match = re.search(
        r'<script[^>]*id=["\']agora-data["\'][^>]*>(.*?)</script>',
        html,
        flags=re.DOTALL | re.IGNORECASE,
    )
    assert match is not None, "Missing <script id='agora-data'> in HTML"
    raw_json = match.group(1).strip().replace(r"<\/", "</")
    data = json.loads(raw_json)
    assert isinstance(data, dict)
    return data


def invoke_agora(
    args: list[str],
    *,
    db_path: Path,
    extra_env: dict[str, str] | None = None,
) -> Any:
    """Invoke the Typer ``agora`` CLI app with isolated DB and offline env."""
    from typer.testing import CliRunner

    from agoraiq.cli import app

    env = {"AGORAIQ_DB_PATH": str(db_path), "CI": "true"}
    if extra_env:
        env.update(extra_env)
    runner = CliRunner()
    return runner.invoke(app, args, env=env)


def make_web_client(workspace_root: Path, db_path: Path) -> Any:
    """Lazily instantiate a FastAPI ``TestClient`` for the local workbench."""
    from fastapi.testclient import TestClient

    from agoraiq.storage import ProvenanceStorage
    from agoraiq.web.api import create_app

    storage = ProvenanceStorage(db_path=db_path)
    app = create_app(storage=storage, workspace_root=workspace_root)
    return TestClient(app)


def create_v020_sqlite_db(db_path: Path, run_id: str = "run_v020_001") -> None:
    """Create a pure v0.2.0 SQLite provenance database with one legacy row."""
    db_path.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(db_path) as conn:
        conn.executescript(
            """
            CREATE TABLE workflow_runs (
                run_id TEXT PRIMARY KEY,
                goal TEXT NOT NULL,
                target_directory TEXT NOT NULL,
                topology TEXT NOT NULL,
                seed INTEGER NOT NULL,
                status TEXT NOT NULL,
                cohens_kappa REAL,
                delta_polarization REAL,
                irr_json TEXT,
                simulation_json TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );
            CREATE TABLE step_executions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                run_id TEXT NOT NULL,
                step_id INTEGER NOT NULL,
                title TEXT NOT NULL,
                action_type TEXT NOT NULL,
                risk_level TEXT NOT NULL,
                status TEXT NOT NULL,
                verified INTEGER NOT NULL,
                verification_message TEXT NOT NULL,
                output_summary TEXT NOT NULL,
                executed_at TEXT NOT NULL,
                FOREIGN KEY (run_id) REFERENCES workflow_runs(run_id)
            );
            CREATE INDEX idx_steps_run_id
                ON step_executions(run_id, step_id);
            """
        )
        irr_payload = json.dumps(
            {
                "total_documents": 2,
                "total_codes": 6,
                "percent_agreement": 1.0,
                "cohens_kappa": 1.0,
                "per_code_kappa": {"INST_TRUST": 1.0},
                "adjudication_needed": [],
            }
        )
        sim_payload = json.dumps(
            {
                "seed": 42,
                "topology": "echo_chamber",
                "agent_count": 12,
                "ticks": 5,
                "delta_polarization": -0.05,
                "delta_mean_opinion": 0.02,
            }
        )
        conn.execute(
            """
            INSERT INTO workflow_runs (
                run_id, goal, target_directory, topology, seed, status,
                cohens_kappa, delta_polarization, irr_json, simulation_json,
                created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                run_id,
                "Legacy v0.2.0 study",
                "/tmp/legacy",
                "echo_chamber",
                42,
                "COMPLETED",
                1.0,
                -0.05,
                irr_payload,
                sim_payload,
                "2026-01-01T00:00:00Z",
                "2026-01-01T00:05:00Z",
            ),
        )
        conn.commit()


def patch_litellm_completion(
    monkeypatch: Any,
    fake_completion: Callable[..., Any],
) -> None:
    """Patch ``litellm.completion`` and any bound module references safely."""
    import litellm

    monkeypatch.setattr(litellm, "completion", fake_completion)
    for mod_name in (
        "agoraiq.llm",
        "agoraiq.deliberation",
        "agoraiq.planner",
    ):
        try:
            mod = __import__(mod_name, fromlist=["litellm"])
        except ImportError:
            continue
        if hasattr(mod, "litellm"):
            monkeypatch.setattr(mod.litellm, "completion", fake_completion)
        if hasattr(mod, "completion"):
            monkeypatch.setattr(mod, "completion", fake_completion)


def make_mock_litellm_response(
    content: str,
    *,
    prompt_tokens: int = 120,
    completion_tokens: int = 45,
) -> Any:
    """Build a minimal LiteLLM-compatible completion response object."""

    class _Msg:
        def __init__(self, text: str) -> None:
            self.content = text

    class _Choice:
        def __init__(self, text: str) -> None:
            self.message = _Msg(text)

    class _Usage:
        def __init__(self, p: int, c: int) -> None:
            self.prompt_tokens = p
            self.completion_tokens = c
            self.total_tokens = p + c

    class _Response:
        def __init__(self, text: str, p: int, c: int) -> None:
            self.choices = [_Choice(text)]
            self.usage = _Usage(p, c)

    return _Response(content, prompt_tokens, completion_tokens)


def resolve_eval_callable() -> Callable[..., Any]:
    """Resolve the public coding evaluation function in ``agoraiq.evaluation``.

    Raises ``AssertionError`` if no public evaluator function is exported.
    """
    import agoraiq.evaluation as eval_mod

    for name in (
        "evaluate_coding",
        "run_evaluation",
        "evaluate_corpus",
        "evaluate_annotations",
    ):
        fn = getattr(eval_mod, name, None)
        if callable(fn):
            return fn
    raise AssertionError(
        "No public evaluation entrypoint found in agoraiq.evaluation"
    )


def resolve_ablation_callable() -> Callable[..., Any]:
    """Resolve the public ablation runner function in ``agoraiq.ablation``.

    Raises ``AssertionError`` if no public ablation runner is exported.
    """
    import agoraiq.ablation as abl_mod

    for name in (
        "run_ablation",
        "run_ablation_experiment",
        "execute_ablation",
    ):
        fn = getattr(abl_mod, name, None)
        if callable(fn):
            return fn
    raise AssertionError(
        "No public ablation entrypoint found in agoraiq.ablation"
    )
