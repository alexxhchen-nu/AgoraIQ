"""Independent post-step disk and scientific invariant verifier."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from agoraiq.models import (
    ActionType,
    CodingAnnotation,
    DiscourseGraph,
    IRRReport,
    SimulationComparisonResult,
    SocialAgentProfile,
    VerificationResult,
    WorkflowStep,
)


def _check_non_empty_file(path_str: str) -> tuple[bool, Path, str]:
    """Verify that path_str exists on disk and has size > 0 bytes."""
    path = Path(path_str)
    if not path.exists() or not path.is_file():
        return False, path, f"Missing expected artifact file: {path}"
    if path.stat().st_size == 0:
        return False, path, f"Artifact file is empty (0 bytes): {path}"
    return True, path, ""


def verify_step_execution(
    step: WorkflowStep,
    execution_output: dict[str, Any],
) -> VerificationResult:
    """Independently verify disk artifacts and CSS invariants for a step."""
    checked: list[str] = []

    if step.action_type == ActionType.INGEST_AND_REDACT:
        c_str = str(execution_output.get("sanitized_corpus_path", ""))
        ok, c_path, err = _check_non_empty_file(c_str)
        if not ok:
            return VerificationResult(verified=False, message=err)
        checked.append(str(c_path))
        lines = [
            ln
            for ln in c_path.read_text(encoding="utf-8").splitlines()
            if ln.strip()
        ]
        if not lines:
            return VerificationResult(
                verified=False,
                message="Sanitized corpus JSONL has zero records.",
                checked_paths=checked,
            )
        for ln in lines:
            obj = json.loads(ln)
            if "sha256" not in obj or "sanitized_text" not in obj:
                return VerificationResult(
                    verified=False,
                    message="Sanitized record missing sha256 or text.",
                    checked_paths=checked,
                )
        return VerificationResult(
            verified=True,
            message=(
                f"[✓] Verified {len(lines)} SHA-256 hashed records in "
                f"{c_path.name}"
            ),
            checked_paths=checked,
        )

    if step.action_type == ActionType.QUALITATIVE_CODING:
        c_str = str(execution_output.get("sanitized_corpus_path", ""))
        a_str = str(execution_output.get("annotations_path", ""))
        i_str = str(execution_output.get("irr_report_path", ""))
        for p_str in (c_str, i_str):
            ok, p_obj, err = _check_non_empty_file(p_str)
            if not ok:
                return VerificationResult(verified=False, message=err)
            checked.append(str(p_obj))

        a_path = Path(a_str)
        if not a_path.exists():
            return VerificationResult(
                verified=False,
                message=f"Missing annotations file: {a_path}",
                checked_paths=checked,
            )
        checked.append(str(a_path))

        irr = IRRReport.model_validate_json(
            Path(i_str).read_text(encoding="utf-8")
        )
        if not (-1.0 <= irr.cohens_kappa <= 1.0):
            return VerificationResult(
                verified=False,
                message=f"Cohen's kappa out of bounds: {irr.cohens_kappa}",
                checked_paths=checked,
            )

        docs_by_id: dict[str, str] = {}
        for ln in Path(c_str).read_text(encoding="utf-8").splitlines():
            if ln.strip():
                rec = json.loads(ln)
                docs_by_id[str(rec["doc_id"])] = str(rec["sanitized_text"])

        ann_lines = [
            ln
            for ln in a_path.read_text(encoding="utf-8").splitlines()
            if ln.strip()
        ]
        for ln in ann_lines:
            ann = CodingAnnotation.model_validate_json(ln)
            src_text = docs_by_id.get(ann.doc_id, "")
            actual_slice = src_text[ann.start_char : ann.end_char]
            if actual_slice != ann.quote:
                return VerificationResult(
                    verified=False,
                    message=(
                        f"Verbatim quote mismatch in {ann.doc_id} at "
                        f"[{ann.start_char}:{ann.end_char}]"
                    ),
                    checked_paths=checked,
                )

        return VerificationResult(
            verified=True,
            message=(
                f"[✓] Verified {len(ann_lines)} span-grounded annotations & "
                f"Cohen's κ={irr.cohens_kappa:.3f}"
            ),
            checked_paths=checked,
        )

    if step.action_type == ActionType.BUILD_DISCOURSE_GRAPH:
        g_str = str(execution_output.get("discourse_graph_path", ""))
        e_str = str(execution_output.get("discourse_edges_csv_path", ""))
        ag_str = str(execution_output.get("grounded_agents_path", ""))
        for p_str in (g_str, e_str, ag_str):
            ok, p_obj, err = _check_non_empty_file(p_str)
            if not ok:
                return VerificationResult(verified=False, message=err)
            checked.append(str(p_obj))

        graph = DiscourseGraph.model_validate_json(
            Path(g_str).read_text(encoding="utf-8")
        )
        agents = [
            SocialAgentProfile.model_validate(item)
            for item in json.loads(Path(ag_str).read_text(encoding="utf-8"))
        ]
        if not agents:
            return VerificationResult(
                verified=False,
                message="Grounded agents list is empty.",
                checked_paths=checked,
            )
        return VerificationResult(
            verified=True,
            message=(
                f"[✓] Verified {len(graph.nodes)} discourse nodes & "
                f"{len(agents)} grounded agents"
            ),
            checked_paths=checked,
        )

    if step.action_type == ActionType.RUN_SOCIAL_SIMULATION:
        s_str = str(execution_output.get("simulation_results_path", ""))
        ok, s_path, err = _check_non_empty_file(s_str)
        if not ok:
            return VerificationResult(verified=False, message=err)
        checked.append(str(s_path))

        sim = SimulationComparisonResult.model_validate_json(
            s_path.read_text(encoding="utf-8")
        )
        if len(sim.baseline_trajectory) != sim.ticks + 1 or len(
            sim.counterfactual_trajectory
        ) != sim.ticks + 1:
            return VerificationResult(
                verified=False,
                message="Simulation trajectory tick count mismatch.",
                checked_paths=checked,
            )
        return VerificationResult(
            verified=True,
            message=(
                f"[✓] Verified twin-world trajectories "
                f"(ΔPol={sim.delta_polarization:+.4f})"
            ),
            checked_paths=checked,
        )

    # ActionType.EXPORT_REPLICATION_PACKAGE
    r_str = str(execution_output.get("replication_report_path", ""))
    ok, r_path, err = _check_non_empty_file(r_str)
    if not ok:
        return VerificationResult(verified=False, message=err)
    checked.append(str(r_path))
    content = r_path.read_text(encoding="utf-8")
    if "Cohen's Kappa" not in content or "Simulation" not in content:
        return VerificationResult(
            verified=False,
            message="Replication Markdown report missing required sections.",
            checked_paths=checked,
        )

    e_str = str(execution_output.get("explorer_html_path", ""))
    if e_str:
        ok_e, e_path, err_e = _check_non_empty_file(e_str)
        if not ok_e:
            return VerificationResult(
                verified=False, message=err_e, checked_paths=checked
            )
        checked.append(str(e_path))
        html_txt = e_path.read_text(encoding="utf-8")
        if "<!DOCTYPE html>" not in html_txt:
            return VerificationResult(
                verified=False,
                message="Observatory HTML missing DOCTYPE header.",
                checked_paths=checked,
            )
        return VerificationResult(
            verified=True,
            message=(
                f"[✓] Verified replication report ({r_path.name}) & "
                f"observatory ({e_path.name})"
            ),
            checked_paths=checked,
        )

    return VerificationResult(
        verified=True,
        message=f"[✓] Verified replication report ({r_path.name})",
        checked_paths=checked,
    )
