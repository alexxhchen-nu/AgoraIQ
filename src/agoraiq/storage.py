"""SQLite provenance ledger for AgoraIQ workflow runs and artifacts."""

from __future__ import annotations

import sqlite3
import uuid
from datetime import UTC, datetime
from pathlib import Path

from agoraiq.models import (
    ActionType,
    IRRReport,
    RiskLevel,
    SimulationComparisonResult,
    StepExecutionRecord,
    StepStatus,
    WorkflowRunRecord,
)


def _default_db_path() -> Path:
    """Return the default SQLite provenance database path."""
    return Path.home() / ".agoraiq" / "provenance.db"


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

    def _init_schema(self) -> None:
        """Create provenance tables and indices if absent."""
        with self._connect() as conn:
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
                """
            )

    def create_run(
        self,
        goal: str,
        target_directory: str,
        topology: str = "echo_chamber",
        seed: int = 42,
    ) -> WorkflowRunRecord:
        """Insert and return a new RUNNING workflow provenance record."""
        now = datetime.now(UTC).isoformat()
        record = WorkflowRunRecord(
            run_id=uuid.uuid4().hex[:12],
            goal=goal,
            target_directory=target_directory,
            topology=topology,
            seed=seed,
            status=StepStatus.RUNNING,
            created_at=now,
            updated_at=now,
        )
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO workflow_runs (
                    run_id, goal, target_directory, topology, seed,
                    status, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    record.run_id,
                    record.goal,
                    record.target_directory,
                    record.topology,
                    record.seed,
                    record.status.value,
                    record.created_at,
                    record.updated_at,
                ),
            )
        return record

    def update_run_status(self, run_id: str, status: StepStatus) -> None:
        """Update the lifecycle status and timestamp of a workflow run."""
        now = datetime.now(UTC).isoformat()
        with self._connect() as conn:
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
        with self._connect() as conn:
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
        with self._connect() as conn:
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
        with self._connect() as conn:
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
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM workflow_runs WHERE run_id = ?",
                (run_id,),
            ).fetchone()
        if row is None:
            return None
        return self._row_to_run(row)

    def list_runs(self, limit: int = 20) -> list[WorkflowRunRecord]:
        """List recent workflow runs ordered newest first."""
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT * FROM workflow_runs
                ORDER BY created_at DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
        return [self._row_to_run(row) for row in rows]

    def get_steps_for_run(self, run_id: str) -> list[StepExecutionRecord]:
        """Return ordered step execution records for a run."""
        with self._connect() as conn:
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

    @staticmethod
    def _row_to_run(row: sqlite3.Row) -> WorkflowRunRecord:
        """Convert a SQLite row into a WorkflowRunRecord."""
        return WorkflowRunRecord(
            run_id=row["run_id"],
            goal=row["goal"],
            target_directory=row["target_directory"],
            topology=row["topology"],
            seed=row["seed"],
            status=StepStatus(row["status"]),
            cohens_kappa=row["cohens_kappa"],
            delta_polarization=row["delta_polarization"],
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )
