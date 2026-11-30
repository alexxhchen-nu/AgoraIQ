"""Tests for TerminalUI, WorkflowOrchestrator, and Typer CLI commands."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
from rich.console import Console
from typer.testing import CliRunner

from agoraiq.cli import app, create_demo_corpus
from agoraiq.models import (
    ActionType,
    RiskLevel,
    StepStatus,
    WorkflowPlan,
    WorkflowStep,
)
from agoraiq.orchestrator import WorkflowOrchestrator
from agoraiq.planner import WorkflowPlanner
from agoraiq.storage import ProvenanceStorage
from agoraiq.ui import (
    TerminalUI,
    format_risk_badge,
    translate_error_to_plain_english,
)


def test_ui_badges_error_translator_and_rendering() -> None:
    """UI helpers format risk badges and translate exceptions cleanly."""
    assert "READ_ONLY" in format_risk_badge(RiskLevel.READ_ONLY)
    assert "WRITE_SAFE" in format_risk_badge(RiskLevel.WRITE_SAFE)
    assert "DESTRUCTIVE" in format_risk_badge(RiskLevel.DESTRUCTIVE)

    assert "could not find" in translate_error_to_plain_english(
        FileNotFoundError("/missing")
    ).lower()
    assert "folder" in translate_error_to_plain_english(
        NotADirectoryError("/file.txt")
    ).lower()
    assert "permission" in translate_error_to_plain_english(
        PermissionError("denied")
    ).lower()
    assert "value" in translate_error_to_plain_english(
        ValueError("empty corpus")
    ).lower()
    assert "unexpected" in translate_error_to_plain_english(
        RuntimeError("boom")
    ).lower()

    console = Console(record=True, width=100)
    ui = TerminalUI(console=console)
    ui.show_welcome()
    ui.show_history([])

    sample_step = WorkflowStep(
        step_id=1,
        title="Sample",
        description="Sample desc",
        action_type=ActionType.INGEST_AND_REDACT,
        risk_level=RiskLevel.WRITE_SAFE,
    )
    # Non-interactive TTY path
    with patch("agoraiq.ui._is_interactive_tty", return_value=False):
        assert ui.confirm_step(sample_step) is True
        assert (
            ui.prompt_error_recovery(sample_step, RuntimeError("err"))
            == "Cancel"
        )

    # Interactive TTY path with mocked questionary
    mock_confirm = MagicMock()
    mock_confirm.ask.return_value = True
    mock_sel = MagicMock()
    mock_sel.ask.return_value = "Retry"
    with (
        patch("agoraiq.ui._is_interactive_tty", return_value=True),
        patch("agoraiq.ui.questionary.confirm", return_value=mock_confirm),
        patch("agoraiq.ui.questionary.select", return_value=mock_sel),
    ):
        assert ui.confirm_step(sample_step) is True
        assert (
            ui.prompt_error_recovery(sample_step, RuntimeError("err"))
            == "Retry"
        )

    out_text = console.export_text()
    assert "AgoraIQ" in out_text
    assert "No workflow runs recorded" in out_text


def test_orchestrator_destructive_requires_confirmation_even_with_auto_approve(
    tmp_path: Path,
) -> None:
    """DESTRUCTIVE steps always ask for confirmation even under --yes."""
    storage = ProvenanceStorage(db_path=tmp_path / "prov.db")
    ui = TerminalUI(console=Console(record=True))
    orchestrator = WorkflowOrchestrator(
        storage=storage,
        planner=WorkflowPlanner(force_offline=True),
        ui=ui,
    )

    read_step = WorkflowStep(
        step_id=1,
        title="Read",
        description="Read",
        action_type=ActionType.INGEST_AND_REDACT,
        risk_level=RiskLevel.READ_ONLY,
    )
    write_step = WorkflowStep(
        step_id=1,
        title="Write",
        description="Write",
        action_type=ActionType.INGEST_AND_REDACT,
        risk_level=RiskLevel.WRITE_SAFE,
    )
    dest_step = WorkflowStep(
        step_id=1,
        title="Destructive",
        description="Destructive",
        action_type=ActionType.INGEST_AND_REDACT,
        risk_level=RiskLevel.DESTRUCTIVE,
    )

    assert orchestrator._should_confirm_step(read_step, False) is False
    assert orchestrator._should_confirm_step(write_step, False) is True
    assert orchestrator._should_confirm_step(write_step, True) is False
    assert orchestrator._should_confirm_step(dest_step, True) is True

    # Declining a DESTRUCTIVE step marks workflow CANCELLED
    custom_plan = WorkflowPlan(
        goal="Destructive test",
        target_directory=str(tmp_path),
        steps=[dest_step],
    )
    with (
        patch.object(
            orchestrator.planner, "create_plan", return_value=custom_plan
        ),
        patch.object(ui, "confirm_step", return_value=False),
    ):
        status = orchestrator.execute_goal(
            goal="Destructive test",
            target_directory=tmp_path,
            auto_approve=True,
        )
        assert status == StepStatus.CANCELLED


def test_orchestrator_retry_skip_and_cancel_recovery(tmp_path: Path) -> None:
    """Orchestrator supports Retry, Skip, and Cancel on step errors."""
    corpus_dir = tmp_path / "demo_corpus"
    create_demo_corpus(corpus_dir)

    storage = ProvenanceStorage(db_path=tmp_path / "prov.db")
    ui = TerminalUI(console=Console(record=True))
    orchestrator = WorkflowOrchestrator(
        storage=storage,
        planner=WorkflowPlanner(force_offline=True),
        ui=ui,
    )

    # Test Retry -> succeeds on second attempt
    calls = {"count": 0}
    orig_exec = __import__(
        "agoraiq.tools", fromlist=["execute_step_action"]
    ).execute_step_action

    def flaky_exec(step: WorkflowStep) -> dict:
        if step.step_id == 1 and calls["count"] == 0:
            calls["count"] += 1
            raise RuntimeError("Transient disk glitch")
        return orig_exec(step)

    with (
        patch(
            "agoraiq.orchestrator.execute_step_action", side_effect=flaky_exec
        ),
        patch.object(ui, "prompt_error_recovery", return_value="Retry"),
    ):
        status = orchestrator.execute_goal(
            goal="Retry test",
            target_directory=corpus_dir,
            auto_approve=True,
        )
        assert status == StepStatus.COMPLETED

    # Test Skip on missing directory
    missing_dir = tmp_path / "missing_folder"
    single_plan = WorkflowPlan(
        goal="Skip test",
        target_directory=str(missing_dir),
        steps=[
            WorkflowStep(
                step_id=1,
                title="Ingest missing",
                description="Ingest",
                action_type=ActionType.INGEST_AND_REDACT,
                risk_level=RiskLevel.READ_ONLY,
                parameters={"target_dir": str(missing_dir)},
            )
        ],
    )
    with (
        patch.object(
            orchestrator.planner, "create_plan", return_value=single_plan
        ),
        patch.object(ui, "prompt_error_recovery", return_value="Skip"),
    ):
        skip_status = orchestrator.execute_goal(
            goal="Skip test",
            target_directory=missing_dir,
            auto_approve=True,
        )
        assert skip_status == StepStatus.COMPLETED

    # Test Cancel on failure
    with (
        patch.object(
            orchestrator.planner, "create_plan", return_value=single_plan
        ),
        patch.object(ui, "prompt_error_recovery", return_value="Cancel"),
    ):
        cancel_status = orchestrator.execute_goal(
            goal="Cancel test",
            target_directory=missing_dir,
            auto_approve=True,
        )
        assert cancel_status == StepStatus.CANCELLED


def test_cli_commands_end_to_end(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """CLI subcommands run, demo, code, simulate, wizard, and history pass."""
    runner = CliRunner()
    db_path = tmp_path / "cli_provenance.db"
    monkeypatch.setenv("AGORAIQ_DB_PATH", str(db_path))

    # 1. Bare invocation shows welcome/help
    res_bare = runner.invoke(app, [])
    assert res_bare.exit_code == 0
    assert "AgoraIQ" in res_bare.stdout

    # 2. `agora demo --yes`
    demo_dir = tmp_path / "sandbox"
    res_demo = runner.invoke(
        app,
        [
            "demo",
            "--dir",
            str(demo_dir),
            "--topology",
            "echo_chamber",
            "--seed",
            "42",
            "--yes",
            "--offline",
        ],
    )
    assert res_demo.exit_code == 0, res_demo.stdout
    assert (demo_dir / "agoraiq_output" / "replication_report.md").exists()

    # 3. `agora run`
    corpus_dir = tmp_path / "custom_corpus"
    create_demo_corpus(corpus_dir)
    res_run = runner.invoke(
        app,
        [
            "run",
            "Analyze AI governance and labor precarity",
            "--dir",
            str(corpus_dir),
            "--topology",
            "watts_strogatz",
            "--seed",
            "7",
            "--yes",
            "--offline",
        ],
    )
    assert res_run.exit_code == 0, res_run.stdout

    # 4. `agora code`
    code_dir = tmp_path / "code_only"
    create_demo_corpus(code_dir)
    res_code = runner.invoke(
        app,
        ["code", "--dir", str(code_dir), "--offline"],
    )
    assert res_code.exit_code == 0, res_code.stdout
    assert "Cohen" in res_code.stdout

    # 5. `agora simulate`
    res_sim = runner.invoke(
        app,
        [
            "simulate",
            "--dir",
            str(code_dir),
            "--topology",
            "barabasi_albert",
            "--ticks",
            "10",
            "--seed",
            "42",
        ],
    )
    assert res_sim.exit_code == 0, res_sim.stdout
    assert "Polarization" in res_sim.stdout

    # 6. `agora wizard`
    wizard_dir = tmp_path / "wiz_sandbox"
    mock_select = MagicMock()
    mock_select.ask.side_effect = [
        "Run interactive CSS sandbox demo",
        "echo_chamber",
    ]
    mock_text = MagicMock()
    mock_text.ask.return_value = str(wizard_dir)
    with (
        patch("agoraiq.cli.questionary.select", return_value=mock_select),
        patch("agoraiq.cli.questionary.text", return_value=mock_text),
    ):
        res_wiz = runner.invoke(app, ["wizard", "--yes", "--offline"])
        assert res_wiz.exit_code == 0, res_wiz.stdout

    # 7. `agora history`
    res_hist = runner.invoke(app, ["history", "--limit", "5"])
    assert res_hist.exit_code == 0, res_hist.stdout
    assert "echo_chamber" in res_hist.stdout


def test_cli_v030_flags_eval_ablate_report_and_errors(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """v0.3.0 CLI commands eval, ablate, report, and new flags work cleanly."""
    import json

    from agoraiq.codebook import default_css_codebook
    from agoraiq.models import AblationResult, EvaluationReport

    runner = CliRunner()
    db_path = tmp_path / "cli_v030.db"
    monkeypatch.setenv("AGORAIQ_DB_PATH", str(db_path))

    # Custom codebook JSON
    cb_path = tmp_path / "custom_cb.json"
    cb_path.write_text(
        default_css_codebook().model_dump_json(indent=2), encoding="utf-8"
    )

    # `agora run` with v0.3.0 flags
    run_dir = tmp_path / "v030_run"
    res_run = runner.invoke(
        app,
        [
            "run",
            "Evaluate housing frames under backfire dynamics",
            "--dir",
            str(run_dir),
            "--dataset",
            "civic_housing_survey",
            "--codebook",
            str(cb_path),
            "--dynamics",
            "backfire_polarization",
            "--intervention",
            "bridge_tie_injection",
            "--duration-ticks",
            "2",
            "--rewire-bridges",
            "4",
            "--ticks",
            "5",
            "--yes",
            "--offline",
        ],
    )
    assert res_run.exit_code == 0, res_run.stdout
    explorer = run_dir / "agoraiq_output" / "explorer.html"
    assert explorer.exists()
    assert "backfire_polarization" in explorer.read_text(encoding="utf-8")

    # `agora report` collision-safety
    res_rep = runner.invoke(app, ["report", "--dir", str(run_dir)])
    assert res_rep.exit_code == 0, res_rep.stdout
    assert (run_dir / "agoraiq_output" / "explorer_1.html").exists()

    # `agora code` with --inductive and invalid codebook error
    ind_dir = tmp_path / "ind_dir"
    create_demo_corpus(ind_dir)
    res_ind = runner.invoke(
        app, ["code", "--dir", str(ind_dir), "--inductive", "--offline"]
    )
    assert res_ind.exit_code == 0, res_ind.stdout
    assert (ind_dir / "agoraiq_output" / "inductive_codebook.json").exists()

    bad_cb = tmp_path / "bad_cb.json"
    bad_cb.write_text("{broken json", encoding="utf-8")
    res_bad_cb = runner.invoke(
        app, ["code", "--dir", str(ind_dir), "--codebook", str(bad_cb)]
    )
    assert res_bad_cb.exit_code != 0

    # `agora simulate` with --dynamics & --intervention
    res_sim = runner.invoke(
        app,
        [
            "simulate",
            "--dir",
            str(ind_dir),
            "--dynamics",
            "friedkin_johnsen",
            "--intervention",
            "hub_inoculation",
            "--ticks",
            "5",
        ],
    )
    assert res_sim.exit_code == 0, res_sim.stdout
    sim_json = json.loads(
        (ind_dir / "agoraiq_output" / "simulation_results.json").read_text(
            encoding="utf-8"
        )
    )
    assert sim_json["dynamics_model"] == "friedkin_johnsen"
    assert sim_json["intervention"]["strategy"] == "hub_inoculation"

    # `agora eval` valid & unknown dataset error
    eval_dir = tmp_path / "eval_out"
    res_eval = runner.invoke(
        app,
        [
            "eval",
            "--dataset",
            "municipal_ai_hearings",
            "--dir",
            str(eval_dir),
            "--offline",
        ],
    )
    assert res_eval.exit_code == 0, res_eval.stdout
    eval_file = eval_dir / "agoraiq_output" / "evaluation_report.json"
    assert eval_file.exists()
    EvaluationReport.model_validate_json(eval_file.read_text(encoding="utf-8"))

    bad_eval_dir = tmp_path / "bad_eval"
    res_bad_eval = runner.invoke(
        app,
        [
            "eval",
            "--dataset",
            "nonexistent_dataset_xyz",
            "--dir",
            str(bad_eval_dir),
        ],
    )
    assert res_bad_eval.exit_code != 0
    assert not (
        bad_eval_dir / "agoraiq_output" / "evaluation_report.json"
    ).exists()

    # `agora ablate` valid & invalid dynamics error
    abl_dir = tmp_path / "abl_out"
    res_abl = runner.invoke(
        app,
        [
            "ablate",
            "--dataset",
            "climate_grid_forum",
            "--dir",
            str(abl_dir),
            "--seeds",
            "42,43",
            "--topologies",
            "echo_chamber",
            "--dynamics",
            "hegselmann_krause",
            "--interventions",
            "framing_shock",
            "--ticks",
            "5",
        ],
    )
    assert res_abl.exit_code == 0, res_abl.stdout
    abl_file = abl_dir / "agoraiq_output" / "ablation_results.json"
    assert abl_file.exists()
    AblationResult.model_validate_json(abl_file.read_text(encoding="utf-8"))

    res_bad_abl = runner.invoke(
        app,
        [
            "ablate",
            "--dataset",
            "climate_grid_forum",
            "--dir",
            str(abl_dir),
            "--dynamics",
            "invalid_dynamics_xyz",
        ],
    )
    assert res_bad_abl.exit_code != 0

    # Verify SQLite recorded both evaluation & ablation experiments
    storage = ProvenanceStorage(db_path=db_path)
    kinds = {e["kind"] for e in storage.list_experiments()}
    assert {"evaluation", "ablation"}.issubset(kinds)


def test_cli_version_option_and_package_metadata() -> None:
    """CLI --version/-V and package metadata report agoraiq.__version__."""
    import importlib.metadata

    from agoraiq import __version__

    runner = CliRunner()
    for flag in ("--version", "-V"):
        res = runner.invoke(app, [flag])
        assert res.exit_code == 0, res.output
        assert __version__ in res.stdout

    assert importlib.metadata.version("agoraiq") == __version__


