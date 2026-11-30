"""SQLite provenance ledger for AgoraIQ workflow runs and artifacts."""

from __future__ import annotations

import json
import sqlite3
import uuid
from collections.abc import Iterator
from contextlib import closing, contextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from pydantic import BaseModel

from agoraiq.models import (
    ActionType,
    AdjudicationDecision,
    IRRReport,
    RiskLevel,
    SimulationComparisonResult,
    StepExecutionRecord,
    StepStatus,
    WorkflowRunRecord,
)

_VALID_EXPERIMENT_KINDS = frozenset({"evaluation", "ablation"})


def _default_db_path() -> Path:
    """Return the default SQLite provenance database path."""
    return Path.home() / ".agoraiq" / "provenance.db"


def _safe_json_loads(raw: str | None) -> Any:
    """Parse JSON string returning None if empty or corrupted."""
    if not raw:
        return None
    try:
        return json.loads(raw)
    except (json.JSONDecodeError, TypeError):
        return None


class ProvenanceStorage:
    """Local SQLite provenance store tracking CSS runs, IRR, and simulations."""

    def __init__(self, db_path: Path | str | None = None) -> None:
        """Initialize storage and create schema tables if needed."""
        self.db_path = (
            Path(db_path).expanduser().resolve()
            if db_path is not None
            else _default_db_path()
        )
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        """Open a SQLite connection with row factory enabled."""
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
        return conn

    @contextmanager
    def _session(self) -> Iterator[sqlite3.Connection]:
        """Yield a transactional SQLite connection and guarantee closure."""
        with closing(self._connect()) as conn:
            with conn:
                yield conn

    def _init_schema(self) -> None:
        """Create provenance tables and indices if absent."""
        with self._session() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS workflow_runs (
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
                    parent_run_id TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS step_executions (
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

                CREATE INDEX IF NOT EXISTS idx_steps_run_id
                    ON step_executions(run_id, step_id);

                CREATE TABLE IF NOT EXISTS experiment_runs (
                    experiment_id TEXT PRIMARY KEY,
                    kind TEXT NOT NULL,
                    target_directory TEXT NOT NULL,
                    summary_json TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );

                CREATE INDEX IF NOT EXISTS idx_experiments_kind_created
                    ON experiment_runs(kind, created_at DESC);

                CREATE TABLE IF NOT EXISTS adjudications (
                    run_id TEXT NOT NULL,
                    doc_id TEXT NOT NULL,
                    code_id TEXT NOT NULL,
                    decision TEXT NOT NULL,
                    resolved_stance REAL,
                    note TEXT NOT NULL DEFAULT '',
                    updated_at TEXT NOT NULL,
                    PRIMARY KEY (run_id, doc_id, code_id),
                    FOREIGN KEY (run_id) REFERENCES workflow_runs(run_id)
                );

                CREATE INDEX IF NOT EXISTS idx_adjudications_run_id
                    ON adjudications(run_id, doc_id, code_id);
                """
            )
            existing_cols = {
                row["name"]
                for row in conn.execute(
                    "PRAGMA table_info(workflow_runs)"
                ).fetchall()
            }
            if "parent_run_id" not in existing_cols:
                conn.execute(
                    "ALTER TABLE workflow_runs ADD COLUMN parent_run_id TEXT"
                )

    def create_run(
        self,
        goal: str,
        target_directory: str,
        topology: str = "echo_chamber",
        seed: int = 42,
        parent_run_id: str | None = None,
        run_id: str | None = None,
    ) -> WorkflowRunRecord:
        """Insert and return a new RUNNING workflow provenance record."""
        now = datetime.now(UTC).isoformat()
        record = WorkflowRunRecord(
            run_id=run_id or uuid.uuid4().hex[:12],
            goal=goal,
            target_directory=target_directory,
            topology=topology,
            seed=seed,
            status=StepStatus.RUNNING,
            parent_run_id=parent_run_id,
            created_at=now,
            updated_at=now,
        )
        with self._session() as conn:
            conn.execute(
                """
                INSERT INTO workflow_runs (
                    run_id, goal, target_directory, topology, seed,
                    status, parent_run_id, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    record.run_id,
                    record.goal,
                    record.target_directory,
                    record.topology,
                    record.seed,
                    record.status.value,
                    record.parent_run_id,
                    record.created_at,
                    record.updated_at,
                ),
            )
        return record

    def update_run_status(self, run_id: str, status: StepStatus) -> None:
        """Update the lifecycle status and timestamp of a workflow run."""
        now = datetime.now(UTC).isoformat()
        with self._session() as conn:
            conn.execute(
                """
                UPDATE workflow_runs
                SET status = ?, updated_at = ?
                WHERE run_id = ?
                """,
                (status.value, now, run_id),
            )

    def record_step(self, step_record: StepExecutionRecord) -> None:
        """Persist a single step execution and verification record."""
        with self._session() as conn:
            conn.execute(
                """
                INSERT INTO step_executions (
                    run_id, step_id, title, action_type, risk_level,
                    status, verified, verification_message,
                    output_summary, executed_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    step_record.run_id,
                    step_record.step_id,
                    step_record.title,
                    step_record.action_type.value,
                    step_record.risk_level.value,
                    step_record.status.value,
                    1 if step_record.verified else 0,
                    step_record.verification_message,
                    step_record.output_summary,
                    step_record.executed_at,
                ),
            )

    def save_irr_report(self, run_id: str, report: IRRReport) -> None:
        """Attach Cohen's kappa and serialized IRR report JSON to a run."""
        now = datetime.now(UTC).isoformat()
        with self._session() as conn:
            conn.execute(
                """
                UPDATE workflow_runs
                SET cohens_kappa = ?, irr_json = ?, updated_at = ?
                WHERE run_id = ?
                """,
                (
                    report.cohens_kappa,
                    report.model_dump_json(),
                    now,
                    run_id,
                ),
            )

    def save_simulation_result(
        self, run_id: str, result: SimulationComparisonResult
    ) -> None:
        """Attach delta_polarization and serialized simulation JSON to a run."""
        now = datetime.now(UTC).isoformat()
        with self._session() as conn:
            conn.execute(
                """
                UPDATE workflow_runs
                SET delta_polarization = ?, simulation_json = ?, updated_at = ?
                WHERE run_id = ?
                """,
                (
                    result.delta_polarization,
                    result.model_dump_json(),
                    now,
                    run_id,
                ),
            )

    def get_run(self, run_id: str) -> WorkflowRunRecord | None:
        """Fetch a single workflow run record by ID, or None if missing."""
        with self._session() as conn:
            row = conn.execute(
                "SELECT * FROM workflow_runs WHERE run_id = ?",
                (run_id,),
            ).fetchone()
        if row is None:
            return None
        return self._row_to_run(row)

    def list_runs(self, limit: int = 20) -> list[WorkflowRunRecord]:
        """List recent workflow runs ordered newest first."""
        safe_limit = max(1, int(limit))
        with self._session() as conn:
            rows = conn.execute(
                """
                SELECT * FROM workflow_runs
                ORDER BY created_at DESC
                LIMIT ?
                """,
                (safe_limit,),
            ).fetchall()
        return [self._row_to_run(row) for row in rows]

    def get_steps_for_run(self, run_id: str) -> list[StepExecutionRecord]:
        """Return ordered step execution records for a run."""
        with self._session() as conn:
            rows = conn.execute(
                """
                SELECT * FROM step_executions
                WHERE run_id = ?
                ORDER BY step_id ASC, id ASC
                """,
                (run_id,),
            ).fetchall()
        return [
            StepExecutionRecord(
                run_id=row["run_id"],
                step_id=row["step_id"],
                title=row["title"],
                action_type=ActionType(row["action_type"]),
                risk_level=RiskLevel(row["risk_level"]),
                status=StepStatus(row["status"]),
                verified=bool(row["verified"]),
                verification_message=row["verification_message"],
                output_summary=row["output_summary"],
                executed_at=row["executed_at"],
            )
            for row in rows
        ]

    def get_run_artifacts(self, run_id: str) -> dict[str, Any]:
        """Return run metadata alongside parsed IRR, simulation, and steps."""
        with self._session() as conn:
            row = conn.execute(
                "SELECT * FROM workflow_runs WHERE run_id = ?",
                (run_id,),
            ).fetchone()
        if row is None:
            return {}
        irr_raw = row["irr_json"]
        sim_raw = row["simulation_json"]
        steps = [
            step.model_dump(mode="json")
            for step in self.get_steps_for_run(run_id)
        ]
        parent_run_id = (
            row["parent_run_id"] if "parent_run_id" in row.keys() else None
        )
        return {
            "run_id": row["run_id"],
            "goal": row["goal"],
            "target_directory": row["target_directory"],
            "topology": row["topology"],
            "seed": row["seed"],
            "status": row["status"],
            "cohens_kappa": row["cohens_kappa"],
            "delta_polarization": row["delta_polarization"],
            "parent_run_id": parent_run_id,
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
            "irr": _safe_json_loads(irr_raw),
            "simulation": _safe_json_loads(sim_raw),
            "steps": steps,
        }

    def upsert_adjudications(
        self,
        run_id: str,
        items: list[AdjudicationDecision | dict[str, Any]],
    ) -> list[dict[str, Any]]:
        """Persist or update researcher adjudications for a workflow run."""
        validated = [
            AdjudicationDecision.model_validate(item) for item in items
        ]
        with self._session() as conn:
            for item in validated:
                conn.execute(
                    """
                    INSERT INTO adjudications (
                        run_id, doc_id, code_id, decision,
                        resolved_stance, note, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(run_id, doc_id, code_id) DO UPDATE SET
                        decision = excluded.decision,
                        resolved_stance = excluded.resolved_stance,
                        note = excluded.note,
                        updated_at = excluded.updated_at
                    """,
                    (
                        run_id,
                        item.doc_id,
                        item.code_id,
                        item.decision,
                        item.resolved_stance,
                        item.note,
                        item.updated_at,
                    ),
                )
        return self.list_adjudications(run_id)

    def list_adjudications(self, run_id: str) -> list[dict[str, Any]]:
        """List persisted adjudication decisions for a run in stable order."""
        with self._session() as conn:
            rows = conn.execute(
                """
                SELECT doc_id, code_id, decision,
                       resolved_stance, note, updated_at
                FROM adjudications
                WHERE run_id = ?
                ORDER BY doc_id ASC, code_id ASC
                """,
                (run_id,),
            ).fetchall()
        return [
            {
                "doc_id": row["doc_id"],
                "code_id": row["code_id"],
                "decision": row["decision"],
                "resolved_stance": row["resolved_stance"],
                "note": row["note"],
                "updated_at": row["updated_at"],
            }
            for row in rows
        ]

    def record_experiment(
        self,
        kind: str,
        target_directory: str,
        summary: dict[str, Any] | BaseModel,
        experiment_id: str | None = None,
    ) -> dict[str, Any]:
        """Persist an evaluation or ablation experiment summary record."""
        if kind not in _VALID_EXPERIMENT_KINDS:
            valid = ", ".join(sorted(_VALID_EXPERIMENT_KINDS))
            msg = f"Invalid experiment kind '{kind}'. Must be one of: {valid}"
            raise ValueError(msg)

        exp_id = experiment_id or uuid.uuid4().hex[:12]
        created_at = datetime.now(UTC).isoformat()
        if isinstance(summary, BaseModel):
            summary_json = summary.model_dump_json()
        else:
            summary_json = json.dumps(summary)
        parsed_summary = json.loads(summary_json)

        with self._session() as conn:
            conn.execute(
                """
                INSERT INTO experiment_runs (
                    experiment_id, kind, target_directory,
                    summary_json, created_at
                ) VALUES (?, ?, ?, ?, ?)
                """,
                (exp_id, kind, target_directory, summary_json, created_at),
            )
        return {
            "experiment_id": exp_id,
            "kind": kind,
            "target_directory": target_directory,
            "summary": parsed_summary,
            "created_at": created_at,
        }

    def list_experiments(
        self, kind: str | None = None, limit: int = 20
    ) -> list[dict[str, Any]]:
        """List recent evaluation or ablation experiments, newest first."""
        if kind is not None and kind not in _VALID_EXPERIMENT_KINDS:
            valid = ", ".join(sorted(_VALID_EXPERIMENT_KINDS))
            msg = f"Invalid experiment kind '{kind}'. Must be one of: {valid}"
            raise ValueError(msg)

        safe_limit = max(1, int(limit))
        with self._session() as conn:
            if kind is not None:
                rows = conn.execute(
                    """
                    SELECT * FROM experiment_runs
                    WHERE kind = ?
                    ORDER BY created_at DESC
                    LIMIT ?
                    """,
                    (kind, safe_limit),
                ).fetchall()
            else:
                rows = conn.execute(
                    """
                    SELECT * FROM experiment_runs
                    ORDER BY created_at DESC
                    LIMIT ?
                    """,
                    (safe_limit,),
                ).fetchall()

        return [
            {
                "experiment_id": row["experiment_id"],
                "kind": row["kind"],
                "target_directory": row["target_directory"],
                "summary": _safe_json_loads(row["summary_json"]),
                "created_at": row["created_at"],
            }
            for row in rows
        ]

    @staticmethod
    def _row_to_run(row: sqlite3.Row) -> WorkflowRunRecord:
        """Convert a SQLite row into a WorkflowRunRecord."""
        parent_run_id = (
            row["parent_run_id"] if "parent_run_id" in row.keys() else None
        )
        return WorkflowRunRecord(
            run_id=row["run_id"],
            goal=row["goal"],
            target_directory=row["target_directory"],
            topology=row["topology"],
            seed=row["seed"],
            status=StepStatus(row["status"]),
            cohens_kappa=row["cohens_kappa"],
            delta_polarization=row["delta_polarization"],
            parent_run_id=parent_run_id,
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )
