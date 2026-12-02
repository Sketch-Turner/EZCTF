
import json
import sqlite3
from pathlib import Path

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
                created_at TEXT NOT NULL,
                started_at TEXT,
                completed_at TEXT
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
                created_at, started_at, completed_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(execution_id) DO UPDATE SET
                status = excluded.status,
                output = excluded.output,
                error = excluded.error,
                started_at = excluded.started_at,
                completed_at = excluded.completed_at
        """, (
            task.execution_id,
            task.module,
            task.status,
            json.dumps(task.output) if task.output is not None else None,
            task.error,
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
        created_at=row["created_at"],
        started_at=row["started_at"],
        completed_at=row["completed_at"]
    )
