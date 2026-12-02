
import json
import sqlite3
from pathlib import Path
from datetime import datetime, timezone

from app.models.task import Task

from contextlib import contextmanager
from collections.abc import Generator

DATABASE_PATH = Path(__file__).resolve().parents[2] / "data" / "ezctf.db"

@contextmanager
def get_connection() -> Generator[sqlite3.Connection, None, None]:
    """Open and close a database connection.

    Yields:
        sqlite3.Connection: Database connection
    """
    connection = sqlite3.connect(DATABASE_PATH)
    connection.row_factory = sqlite3.Row

    try:
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def initialize_database() -> None:
    """Create database tables and recover interrupted jobs.

    Returns:
        None
    """
    DATABASE_PATH.parent.mkdir(parents=True, exist_ok=True)

    with get_connection() as connection:
        connection.execute("""
            CREATE TABLE IF NOT EXISTS jobs (
                job_id TEXT PRIMARY KEY,
                module TEXT NOT NULL,
                status TEXT NOT NULL,
                output TEXT,
                error TEXT,
                progress_current INTEGER NOT NULL DEFAULT 0,
                progress_total INTEGER,
                created_at TEXT NOT NULL,
                started_at TEXT,
                completed_at TEXT
            )
        """)

        connection.execute("""
            CREATE TABLE IF NOT EXISTS job_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                job_id TEXT NOT NULL,
                timestamp TEXT NOT NULL,
                level TEXT NOT NULL,
                message TEXT NOT NULL,
                FOREIGN KEY (job_id) REFERENCES jobs(job_id)
            )
        """)

        connection.execute("""
            UPDATE jobs
            SET status = 'failed',
                error = 'Backend restarted before job completed',
                completed_at = ?
            WHERE status IN ('pending', 'queued', 'running')
        """, (
            datetime.now(timezone.utc),
        ))


def save_job(task: Task) -> None:
    """Insert or update an job record.

    Inputs:
        task: Job record

    Returns:
        None
    """

    with get_connection() as connection:
        connection.execute("""
            INSERT INTO jobs (
                job_id, module, status, output, error,
                progress_current, progress_total,
                created_at, started_at, completed_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(job_id) DO UPDATE SET
                status = excluded.status,
                output = excluded.output,
                error = excluded.error,
                progress_current = excluded.progress_current,
                progress_total = excluded.progress_total,
                started_at = excluded.started_at,
                completed_at = excluded.completed_at
        """, (
            task.job_id,
            task.module,
            task.status,
            json.dumps(task.output) if task.output is not None else None,
            task.error,
            task.progress_current,
            task.progress_total,
            task.created_at.isoformat(),
            task.started_at.isoformat() if task.started_at else None,
            task.completed_at.isoformat() if task.completed_at else None
        ))


def get_job(job_id: str) -> Task | None:
    """Retrieve an job record.

    Inputs:
        job_id: Job identifier

    Returns:
        Task | None: Job record, or None if not found
    """
    with get_connection() as connection:
        row = connection.execute(
            "SELECT * FROM jobs WHERE job_id = ?",
            (job_id,)
        ).fetchone()

    if row is None:
        return None

    return Task(
        job_id=row["job_id"],
        module=row["module"],
        status=row["status"],
        output=json.loads(row["output"]) if row["output"] else None,
        error=row["error"],
        progress_current=row["progress_current"],
        progress_total=row["progress_total"],
        created_at=row["created_at"],
        started_at=row["started_at"],
        completed_at=row["completed_at"]
    )


def list_jobs(status: str | None = None) -> list[Task]:
    """List persisted jobs, optionally filtered by status.

    Inputs:
        status: Optional job status filter

    Returns:
        list[Task]: Matching jobs, newest first
    """
    with get_connection() as connection:
        if status:
            rows = connection.execute(
                "SELECT * FROM jobs WHERE status = ? ORDER BY created_at DESC",
                (status,)
            ).fetchall()
        else:
            rows = connection.execute(
                "SELECT * FROM jobs ORDER BY created_at DESC"
            ).fetchall()

    return [Task.model_validate(dict(row)) for row in rows]


def save_log(job_id: str, message: str, level: str = "INFO") -> None:
    """Save an job log entry.

    Inputs:
        job_id: Job identifier
        message: Log message
        level: Log severity

    Returns:
        None
    """
    with get_connection() as connection:
        connection.execute(
            """
            INSERT INTO job_logs (job_id, timestamp, level, message)
            VALUES (?, ?, ?, ?)
            """,
            (job_id, datetime.now(timezone.utc), level, message)
        )

def get_logs(job_id: str) -> list[dict]:
    """Retrieve logs for an job.

    Inputs:
        job_id: Job identifier

    Returns:
        list[dict]: Job log entries
    """
    with get_connection() as connection:
        rows = connection.execute(
            """
            SELECT id, timestamp, level, message
            FROM job_logs
            WHERE job_id = ?
            ORDER BY id
            """,
            (job_id,)
        ).fetchall()

    return [dict(row) for row in rows]