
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
    """Create database tables and recover interrupted executions.

    Returns:
        None
    """
    DATABASE_PATH.parent.mkdir(parents=True, exist_ok=True)

    with get_connection() as connection:
        connection.execute("""
            CREATE TABLE IF NOT EXISTS executions (
                execution_id TEXT PRIMARY KEY,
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
            CREATE TABLE IF NOT EXISTS execution_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                execution_id TEXT NOT NULL,
                timestamp TEXT NOT NULL,
                level TEXT NOT NULL,
                message TEXT NOT NULL,
                FOREIGN KEY (execution_id) REFERENCES executions(execution_id)
            )
        """)

        connection.execute("""
            UPDATE executions
            SET status = 'failed',
                error = 'Backend restarted during execution',
                completed_at = CURRENT_TIMESTAMP
            WHERE status IN ('pending', 'running')
        """)


def save_execution(task: Task) -> None:
    """Insert or update an execution record.

    Inputs:
        task: Execution record

    Returns:
        None
    """

    with get_connection() as connection:
        connection.execute("""
            INSERT INTO executions (
                execution_id, module, status, output, error,
                progress_current, progress_total,
                created_at, started_at, completed_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(execution_id) DO UPDATE SET
                status = excluded.status,
                output = excluded.output,
                error = excluded.error,
                progress_current = excluded.progress_current,
                progress_total = excluded.progress_total,
                started_at = excluded.started_at,
                completed_at = excluded.completed_at
        """, (
            task.execution_id,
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


def get_execution(execution_id: str) -> Task | None:
    """Retrieve an execution record.

    Inputs:
        execution_id: Execution identifier

    Returns:
        Task | None: Execution record, or None if not found
    """
    with get_connection() as connection:
        row = connection.execute(
            "SELECT * FROM executions WHERE execution_id = ?",
            (execution_id,)
        ).fetchone()

    if row is None:
        return None

    return Task(
        execution_id=row["execution_id"],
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


def save_log(execution_id: str, message: str, level: str = "INFO") -> None:
    """Save an execution log entry.

    Inputs:
        execution_id: Execution identifier
        message: Log message
        level: Log severity

    Returns:
        None
    """
    with get_connection() as connection:
        connection.execute(
            """
            INSERT INTO execution_logs (execution_id, timestamp, level, message)
            VALUES (?, ?, ?, ?)
            """,
            (execution_id, datetime.now(timezone.utc).isoformat(), level, message)
        )

def get_logs(execution_id: str) -> list[dict]:
    """Retrieve logs for an execution.

    Inputs:
        execution_id: Execution identifier

    Returns:
        list[dict]: Execution log entries
    """
    with get_connection() as connection:
        rows = connection.execute(
            """
            SELECT id, timestamp, level, message
            FROM execution_logs
            WHERE execution_id = ?
            ORDER BY id
            """,
            (execution_id,)
        ).fetchall()

    return [dict(row) for row in rows]