"""Independent post-step disk and scientific invariant verifier."""

from __future__ import annotations

import html
import json
import re
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

from agoraiq.models import (
    AblationResult,
    ActionType,
    CodingAnnotation,
    DiscourseGraph,
    EvaluationReport,
    IRRReport,
    SimulationComparisonResult,
    SocialAgentProfile,
    VerificationResult,
    WorkflowStep,
)

_EXTERNAL_URL_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r'src\s*=\s*["\']?\s*(?:https?:)?//', re.IGNORECASE),
    re.compile(r'srcset\s*=\s*["\'][^"\']*(?:https?:)?//', re.IGNORECASE),
    re.compile(r'srcset\s*=\s*(?:https?:)?//', re.IGNORECASE),
    re.compile(r'href\s*=\s*["\']?\s*(?:https?:)?//', re.IGNORECASE),
    re.compile(r'url\(\s*["\']?\s*(?:https?:)?//', re.IGNORECASE),
    re.compile(r'@import\s+["\']?\s*(?:https?:)?//', re.IGNORECASE),
)


class _InertJsonScriptStripper(HTMLParser):
    """Strip character data only inside inert application/json script tags."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=False)
        self.parts: list[str] = []
        self._skip_script_data = False

    def _append_decoded_url_attrs(
        self, attrs: list[tuple[str, str | None]]
    ) -> None:
        for k, v in attrs:
            if k is None or v is None:
                continue
            key = k.lower()
            if key in {"src", "href", "srcset"}:
                decoded = html.unescape(v).replace('"', " ")
                self.parts.append(f' {key}="{decoded}"')
            elif key == "style":
                self.parts.append(f" {html.unescape(v)}")

    def handle_starttag(
        self, tag: str, attrs: list[tuple[str, str | None]]
    ) -> None:
        raw_tag = self.get_starttag_text()
        self.parts.append(raw_tag if raw_tag is not None else f"<{tag}>")
        self._append_decoded_url_attrs(attrs)
        if tag.lower() == "script":
            attr_map: dict[str, str] = {}
            for k, v in attrs:
                if k is None:
                    continue
                key = k.lower()
                if key not in attr_map:
                    attr_map[key] = html.unescape(v or "")
            is_json = (
                attr_map.get("type", "").strip().lower() == "application/json"
            )
            has_src = "src" in attr_map
            self._skip_script_data = is_json and not has_src

    def handle_startendtag(
        self, tag: str, attrs: list[tuple[str, str | None]]
    ) -> None:
        raw_tag = self.get_starttag_text()
        self.parts.append(raw_tag if raw_tag is not None else f"<{tag}/>")
        self._append_decoded_url_attrs(attrs)

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() == "script":
            self._skip_script_data = False
        self.parts.append(f"</{tag}>")

    def handle_data(self, data: str) -> None:
        if not self._skip_script_data:
            self.parts.append(data)

    def handle_comment(self, data: str) -> None:
        self.parts.append(f"<!--{data}-->")

    def handle_decl(self, decl: str) -> None:
        self.parts.append(f"<!{decl}>")

    def handle_pi(self, data: str) -> None:
        self.parts.append(f"<?{data}>")

    def handle_entityref(self, name: str) -> None:
        if not self._skip_script_data:
            self.parts.append(f"&{name};")

    def handle_charref(self, name: str) -> None:
        if not self._skip_script_data:
            self.parts.append(f"&#{name};")


def _has_external_urls(html_text: str) -> bool:
    """Return True if HTML contains any external CDN or network URL refs.

    Uses ``HTMLParser`` to strip only the inner body of inert
    ``type="application/json"`` script blocks without a ``src`` attribute,
    while preserving opening tags and all executable script/DOM/CSS content.
    """
    stripper = _InertJsonScriptStripper()
    stripper.feed(html_text)
    stripper.close()
    scrubbed = "".join(stripper.parts)
    return any(pat.search(scrubbed) for pat in _EXTERNAL_URL_PATTERNS)


def _check_non_empty_file(path_str: str) -> tuple[bool, Path, str]:
    """Verify that path_str exists on disk and has size > 0 bytes."""
    path = Path(path_str)
    if not path.exists() or not path.is_file():
        return False, path, f"Missing expected artifact file: {path}"
    if path.stat().st_size == 0:
        return False, path, f"Artifact file is empty (0 bytes): {path}"
    return True, path, ""


def _verify_ingest_and_redact(
    execution_output: dict[str, Any],
) -> VerificationResult:
    """Verify sanitized corpus JSONL records and SHA-256 hashes."""
    c_str = str(execution_output.get("sanitized_corpus_path", ""))
    ok, c_path, err = _check_non_empty_file(c_str)
    if not ok:
        return VerificationResult(verified=False, message=err)
    checked = [str(c_path)]
    try:
        corpus_text = c_path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        return VerificationResult(
            verified=False,
            message=f"Unreadable sanitized corpus artifact: {exc}",
            checked_paths=checked,
        )
    lines = [ln for ln in corpus_text.split("\n") if ln.strip()]
    if not lines:
        return VerificationResult(
            verified=False,
            message="Sanitized corpus JSONL has zero records.",
            checked_paths=checked,
        )
    for ln in lines:
        try:
            obj = json.loads(ln)
        except (json.JSONDecodeError, ValueError, TypeError) as exc:
            return VerificationResult(
                verified=False,
                message=f"Malformed sanitized corpus JSONL: {exc}",
                checked_paths=checked,
            )
        if (
            not isinstance(obj, dict)
            or "sha256" not in obj
            or "sanitized_text" not in obj
        ):
            return VerificationResult(
                verified=False,
                message="Sanitized record missing sha256 or text.",
                checked_paths=checked,
            )
    return VerificationResult(
        verified=True,
        message=(
            f"[✓] Verified {len(lines)} SHA-256 hashed records in {c_path.name}"
        ),
        checked_paths=checked,
    )


def _verify_annotation_spans(
    ann_lines: list[str],
    docs_by_id: dict[str, str],
    checked: list[str],
) -> VerificationResult | None:
    """Return a failing VerificationResult if any span fails grounding."""
    for ln in ann_lines:
        try:
            ann = CodingAnnotation.model_validate_json(ln)
        except (json.JSONDecodeError, ValueError, KeyError, TypeError) as exc:
            return VerificationResult(
                verified=False,
                message=f"Malformed qualitative annotation: {exc}",
                checked_paths=checked,
            )
        if ann.doc_id not in docs_by_id:
            return VerificationResult(
                verified=False,
                message=f"Annotation references unknown doc_id: {ann.doc_id}",
                checked_paths=checked,
            )
        src_text = docs_by_id[ann.doc_id]
        if not (0 <= ann.start_char < ann.end_char <= len(src_text)):
            return VerificationResult(
                verified=False,
                message=(
                    f"Verbatim quote span [{ann.start_char}:{ann.end_char}]"
                    f" out of bounds for {ann.doc_id} (len={len(src_text)})"
                ),
                checked_paths=checked,
            )
        if src_text[ann.start_char : ann.end_char] != ann.quote:
            return VerificationResult(
                verified=False,
                message=(
                    f"Verbatim quote mismatch in {ann.doc_id} at "
                    f"[{ann.start_char}:{ann.end_char}]"
                ),
                checked_paths=checked,
            )
    return None


def _verify_qualitative_coding(
    execution_output: dict[str, Any],
) -> VerificationResult:
    """Verify IRR report bounds and verbatim span grounding of annotations."""
    checked: list[str] = []
    c_str = str(execution_output.get("sanitized_corpus_path", ""))
    a_str = str(execution_output.get("annotations_path", ""))
    i_str = str(execution_output.get("irr_report_path", ""))
    for p_str in (c_str, i_str):
        ok, p_obj, err = _check_non_empty_file(p_str)
        if not ok:
            return VerificationResult(verified=False, message=err)
        checked.append(str(p_obj))

    a_path = Path(a_str)
    if not a_path.exists() or not a_path.is_file():
        return VerificationResult(
            verified=False,
            message=f"Missing annotations file: {a_path}",
            checked_paths=checked,
        )
    checked.append(str(a_path))

    try:
        irr = IRRReport.model_validate_json(
            Path(i_str).read_text(encoding="utf-8")
        )
    except (
        OSError,
        UnicodeDecodeError,
        json.JSONDecodeError,
        ValueError,
        KeyError,
        TypeError,
    ) as exc:
        return VerificationResult(
            verified=False,
            message=f"Malformed IRR report artifact: {exc}",
            checked_paths=checked,
        )
    if not (-1.0 <= irr.cohens_kappa <= 1.0):
        return VerificationResult(
            verified=False,
            message=f"Cohen's kappa out of bounds: {irr.cohens_kappa}",
            checked_paths=checked,
        )

    docs_by_id: dict[str, str] = {}
    try:
        for ln in Path(c_str).read_text(encoding="utf-8").split("\n"):
            if ln.strip():
                rec = json.loads(ln)
                docs_by_id[str(rec["doc_id"])] = str(rec["sanitized_text"])
    except (
        OSError,
        UnicodeDecodeError,
        json.JSONDecodeError,
        ValueError,
        KeyError,
        TypeError,
    ) as exc:
        return VerificationResult(
            verified=False,
            message=f"Malformed sanitized corpus artifact: {exc}",
            checked_paths=checked,
        )

    try:
        ann_text = a_path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        return VerificationResult(
            verified=False,
            message=f"Unreadable annotations artifact: {exc}",
            checked_paths=checked,
        )
    ann_lines = [ln for ln in ann_text.split("\n") if ln.strip()]
    span_failure = _verify_annotation_spans(ann_lines, docs_by_id, checked)
    if span_failure is not None:
        return span_failure

    return VerificationResult(
        verified=True,
        message=(
            f"[✓] Verified {len(ann_lines)} span-grounded annotations & "
            f"Cohen's κ={irr.cohens_kappa:.3f}"
        ),
        checked_paths=checked,
    )


def _verify_discourse_graph(
    execution_output: dict[str, Any],
) -> VerificationResult:
    """Verify discourse graph, edge CSV, and grounded agent profiles."""
    checked: list[str] = []
    g_str = str(execution_output.get("discourse_graph_path", ""))
    e_str = str(execution_output.get("discourse_edges_csv_path", ""))
    ag_str = str(execution_output.get("grounded_agents_path", ""))
    for p_str in (g_str, e_str, ag_str):
        ok, p_obj, err = _check_non_empty_file(p_str)
        if not ok:
            return VerificationResult(verified=False, message=err)
        checked.append(str(p_obj))

    try:
        graph = DiscourseGraph.model_validate_json(
            Path(g_str).read_text(encoding="utf-8")
        )
        raw_agents = json.loads(Path(ag_str).read_text(encoding="utf-8"))
        if not isinstance(raw_agents, list):
            raise ValueError("Grounded agents JSON must be a list.")
        agents = [
            SocialAgentProfile.model_validate(item) for item in raw_agents
        ]
    except (
        OSError,
        UnicodeDecodeError,
        json.JSONDecodeError,
        ValueError,
        KeyError,
        TypeError,
    ) as exc:
        return VerificationResult(
            verified=False,
            message=f"Malformed discourse or agents artifact: {exc}",
            checked_paths=checked,
        )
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


def _verify_social_simulation(
    execution_output: dict[str, Any],
) -> VerificationResult:
    """Verify twin-world simulation JSON schema and tick count."""
    s_str = str(execution_output.get("simulation_results_path", ""))
    ok, s_path, err = _check_non_empty_file(s_str)
    if not ok:
        return VerificationResult(verified=False, message=err)
    checked = [str(s_path)]

    try:
        sim = SimulationComparisonResult.model_validate_json(
            s_path.read_text(encoding="utf-8")
        )
    except (
        OSError,
        UnicodeDecodeError,
        json.JSONDecodeError,
        ValueError,
        KeyError,
        TypeError,
    ) as exc:
        return VerificationResult(
            verified=False,
            message=f"Malformed simulation artifact: {exc}",
            checked_paths=checked,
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
            f"({sim.dynamics_model.value}, "
            f"ΔPol={sim.delta_polarization:+.4f})"
        ),
        checked_paths=checked,
    )


def _verify_replication_package(
    execution_output: dict[str, Any],
) -> VerificationResult:
    """Verify Markdown replication report and optional air-gapped HTML."""
    r_str = str(execution_output.get("replication_report_path", ""))
    ok, r_path, err = _check_non_empty_file(r_str)
    if not ok:
        return VerificationResult(verified=False, message=err)
    checked = [str(r_path)]
    try:
        content = r_path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        return VerificationResult(
            verified=False,
            message=f"Unreadable replication report artifact: {exc}",
            checked_paths=checked,
        )
    if "Cohen's Kappa" not in content or "Simulation" not in content:
        return VerificationResult(
            verified=False,
            message="Replication Markdown report missing required sections.",
            checked_paths=checked,
        )

    e_str = str(execution_output.get("explorer_html_path", ""))
    if not e_str:
        return VerificationResult(
            verified=True,
            message=f"[✓] Verified replication report ({r_path.name})",
            checked_paths=checked,
        )

    ok_e, e_path, err_e = _check_non_empty_file(e_str)
    if not ok_e:
        return VerificationResult(
            verified=False, message=err_e, checked_paths=checked
        )
    checked.append(str(e_path))
    try:
        html_txt = e_path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        return VerificationResult(
            verified=False,
            message=f"Unreadable observatory HTML artifact: {exc}",
            checked_paths=checked,
        )
    if "<!DOCTYPE html>" not in html_txt and (
        "<!doctype html>" not in html_txt
    ):
        return VerificationResult(
            verified=False,
            message="Observatory HTML missing DOCTYPE header.",
            checked_paths=checked,
        )
    if _has_external_urls(html_txt):
        return VerificationResult(
            verified=False,
            message=(
                "Observatory HTML violates air-gapped zero-CDN invariant."
            ),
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


_STEP_VERIFIERS = {
    ActionType.INGEST_AND_REDACT: _verify_ingest_and_redact,
    ActionType.QUALITATIVE_CODING: _verify_qualitative_coding,
    ActionType.BUILD_DISCOURSE_GRAPH: _verify_discourse_graph,
    ActionType.RUN_SOCIAL_SIMULATION: _verify_social_simulation,
    ActionType.EXPORT_REPLICATION_PACKAGE: _verify_replication_package,
}


def verify_step_execution(
    step: WorkflowStep,
    execution_output: dict[str, Any],
) -> VerificationResult:
    """Independently verify disk artifacts and CSS invariants for a step."""
    handler = _STEP_VERIFIERS.get(step.action_type, _verify_replication_package)
    return handler(execution_output)


def verify_evaluation_report(path: Path | str) -> VerificationResult:
    """Independently verify a persisted evaluation_report.json artifact."""
    ok, report_path, err = _check_non_empty_file(str(path))
    if not ok:
        return VerificationResult(verified=False, message=err)
    checked = [str(report_path)]
    try:
        report = EvaluationReport.model_validate_json(
            report_path.read_text(encoding="utf-8")
        )
    except Exception as exc:
        return VerificationResult(
            verified=False,
            message=f"Invalid EvaluationReport JSON: {exc}",
            checked_paths=checked,
        )
    if not (
        0.0 <= report.macro_f1 <= 1.0
        and 0.0 <= report.micro_f1 <= 1.0
        and 0.0 <= report.span_grounding_fidelity <= 1.0
        and -1.0 <= report.cohens_kappa <= 1.0
        and -1.0 <= report.krippendorffs_alpha <= 1.0
    ):
        return VerificationResult(
            verified=False,
            message="EvaluationReport contains out-of-bounds metric values.",
            checked_paths=checked,
        )
    return VerificationResult(
        verified=True,
        message=(
            f"[✓] Verified evaluation report ({report_path.name}: "
            f"Macro F1={report.macro_f1:.3f}, κ={report.cohens_kappa:.3f})"
        ),
        checked_paths=checked,
    )


def verify_ablation_result(path: Path | str) -> VerificationResult:
    """Independently verify a persisted ablation_results.json artifact."""
    ok, ablation_path, err = _check_non_empty_file(str(path))
    if not ok:
        return VerificationResult(verified=False, message=err)
    checked = [str(ablation_path)]
    try:
        result = AblationResult.model_validate_json(
            ablation_path.read_text(encoding="utf-8")
        )
    except Exception as exc:
        return VerificationResult(
            verified=False,
            message=f"Invalid AblationResult JSON: {exc}",
            checked_paths=checked,
        )
    if not result.cells:
        return VerificationResult(
            verified=False,
            message="AblationResult contains zero experimental cells.",
            checked_paths=checked,
        )
    expected_runs = len(result.cells) * len(result.spec.seeds)
    if result.total_runs != expected_runs:
        return VerificationResult(
            verified=False,
            message=(
                f"AblationResult total_runs ({result.total_runs}) != "
                f"cells * seeds ({expected_runs})."
            ),
            checked_paths=checked,
        )
    return VerificationResult(
        verified=True,
        message=(
            f"[✓] Verified ablation results ({ablation_path.name}: "
            f"{len(result.cells)} cells, {result.total_runs} runs)"
        ),
        checked_paths=checked,
    )
