
import json
import sqlite3
from pathlib import Path
from datetime import datetime, timezone

from contextlib import contextmanager
from collections.abc import Generator

from app.models.task import Task
from app.models.event import Event
from app.models.workflow import Workflow
from app.models.resource import WorkflowResource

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
                workflow_id TEXT,
                module TEXT NOT NULL,
                subscriptions TEXT NOT NULL DEFAULT '[]',
                status TEXT NOT NULL,
                config TEXT NOT NULL DEFAULT '{}',
                inputs TEXT NOT NULL DEFAULT '{}',
                output TEXT,
                error TEXT,
                event_depth INTEGER NOT NULL DEFAULT 0,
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
                error = 'Backend restarted while job was running',
                completed_at = ?
            WHERE status = 'running'
        """, (
            datetime.now(timezone.utc).isoformat(),
        ))

        connection.execute("""
            CREATE TABLE IF NOT EXISTS events (
                event_id TEXT PRIMARY KEY,
                workflow_id TEXT,
                job_id TEXT NOT NULL,
                source_module TEXT NOT NULL,
                event_type TEXT NOT NULL,
                event_depth INTEGER NOT NULL DEFAULT 0,
                payload TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
        """)

        connection.execute("""
            CREATE TABLE IF NOT EXISTS event_dispatches (
                event_id TEXT NOT NULL,
                module_identifier TEXT NOT NULL,
                job_id TEXT,
                status TEXT NOT NULL DEFAULT 'pending',
                error TEXT,
                created_at TEXT NOT NULL,
                completed_at TEXT,
                PRIMARY KEY (event_id, module_identifier)
            )
        """)

        connection.execute("""
            CREATE TABLE IF NOT EXISTS workflows (
                workflow_id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                description TEXT NOT NULL,
                status TEXT NOT NULL,
                modules TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                max_jobs INTEGER NOT NULL DEFAULT 500,
                max_concurrent_jobs INTEGER NOT NULL DEFAULT 2,
                max_event_depth INTEGER NOT NULL DEFAULT 10
            )
        """)

        connection.execute("""
            CREATE TABLE IF NOT EXISTS workflow_resources (
                workflow_id TEXT NOT NULL,
                module_identifier TEXT NOT NULL,
                resource_key TEXT NOT NULL,
                first_seen_at TEXT NOT NULL,
                PRIMARY KEY (workflow_id, module_identifier, resource_key)
            )
        """)


def save_job(task: Task) -> None:
    """Insert or update a job record.

    Inputs:
        task: Job record
    """
    with get_connection() as connection:
        connection.execute("""
            INSERT INTO jobs (
                job_id, module, workflow_id, status, config, inputs, subscriptions,
                output, error, event_depth, progress_current, progress_total,
                created_at, started_at, completed_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(job_id) DO UPDATE SET
                workflow_id = excluded.workflow_id,
                status = excluded.status,
                config = excluded.config,
                inputs = excluded.inputs,
                subscriptions = excluded.subscriptions,
                output = excluded.output,
                error = excluded.error,
                event_depth = excluded.event_depth,
                progress_current = excluded.progress_current,
                progress_total = excluded.progress_total,
                started_at = excluded.started_at,
                completed_at = excluded.completed_at
        """, (
            task.job_id,
            task.module,
            task.workflow_id,
            task.status,
            json.dumps(task.config),
            json.dumps(task.inputs),
            json.dumps(task.subscriptions),
            json.dumps(task.output) if task.output is not None else None,
            task.error,
            task.event_depth,
            task.progress_current,
            task.progress_total,
            task.created_at.isoformat(),
            task.started_at.isoformat() if task.started_at else None,
            task.completed_at.isoformat() if task.completed_at else None
        ))


def row_to_job(row: sqlite3.Row) -> Task:
    """Convert a database row into a Task.

    Inputs:
        row: SQLite job row

    Returns:
        Task: Deserialized job
    """
    data = dict(row)
    data["output"] = json.loads(data["output"]) if data["output"] else None
    data["config"] = json.loads(data["config"])
    data["inputs"] = json.loads(data["inputs"])
    data["subscriptions"] = json.loads(data["subscriptions"])
    return Task.model_validate(data)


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

    return row_to_job(row) if row else None


def list_jobs(module: str | None = None, status: str | None = None, workflow_id: str | None = None, limit: int = 100, offset: int = 0) -> list[Task]:
    """List jobs, optionally filtered by module, status, and workflow.

    Inputs:
        module: Optional module name filter
        status: Optional job status filter
        workflow_id: Optional workflow ID filter
        limit: Maximum number of jobs; -1 returns all jobs
        offset: Number of jobs to skip

    Returns:
        list[Task]: Matching jobs
    """
    query = "SELECT * FROM jobs"
    conditions = []
    params = []

    if module:
        conditions.append("module = ?")
        params.append(module)

    if status:
        conditions.append("status = ?")
        params.append(status)

    if workflow_id:
        conditions.append("workflow_id = ?")
        params.append(workflow_id)

    if conditions:
        query += " WHERE " + " AND ".join(conditions)

    query += " ORDER BY created_at DESC"

    if limit != -1:
        query += " LIMIT ? OFFSET ?"
        params.extend([limit, offset])

    with get_connection() as connection:
        rows = connection.execute(query, params).fetchall()

    return [row_to_job(row) for row in rows]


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


def save_event(event: Event) -> None:
    """Save an event.

    Inputs:
        event: Event to persist

    Returns:
        None
    """
    with get_connection() as connection:
        connection.execute(
            """
            INSERT INTO events (
                event_id, workflow_id, job_id, source_module,
                event_type, event_depth, payload, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                event.event_id,
                event.workflow_id,
                event.job_id,
                event.source_module,
                event.event_type,
                event.event_depth,
                json.dumps(event.payload),
                event.created_at.isoformat()
            )
        )


def get_event(event_id: str) -> Event | None:
    """Retrieve an event.

    Inputs:
        event_id: Event identifier

    Returns:
        Event | None: Retrieved event or None
    """
    with get_connection() as connection:
        row = connection.execute(
            "SELECT * FROM events WHERE event_id = ?",
            (event_id,)
        ).fetchone()

    if row is None:
        return None

    data = dict(row)
    data["payload"] = json.loads(data["payload"])
    return Event.model_validate(data)


def list_events(workflow_id: str | None = None, job_id: str | None = None, event_type: str | None = None, limit: int = 100, offset: int = 0) -> list[Event]:
    """List persisted events.

    Inputs:
        workflow_id: Optional workflow identifier
        job_id: Optional job identifier
        event_type: Optional event type
        limit: Maximum number of events
        offset: Number of events to skip

    Returns:
        list[Event]: Matching events
    """
    query = "SELECT * FROM events WHERE 1 = 1"
    params = []

    if workflow_id is not None:
        query += " AND workflow_id = ?"
        params.append(workflow_id)

    if job_id is not None:
        query += " AND job_id = ?"
        params.append(job_id)

    if event_type is not None:
        query += " AND event_type = ?"
        params.append(event_type)

    query += " ORDER BY created_at DESC, event_id DESC LIMIT ? OFFSET ?"
    params.extend([limit, offset])

    with get_connection() as connection:
        rows = connection.execute(query, params).fetchall()

    events = []

    for row in rows:
        data = dict(row)
        data["payload"] = json.loads(data["payload"])
        events.append(Event.model_validate(data))

    return events


def save_workflow(workflow: Workflow) -> None:
    """Insert or update a workflow.

    Inputs:
        workflow: Workflow to persist
    """
    with get_connection() as connection:
        connection.execute(
            """
            INSERT INTO workflows (
                workflow_id, name, description, status,
                modules, created_at, updated_at,
                max_jobs, max_concurrent_jobs, max_event_depth
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(workflow_id) DO UPDATE SET
                name = excluded.name,
                description = excluded.description,
                status = excluded.status,
                modules = excluded.modules,
                updated_at = excluded.updated_at,
                max_jobs = excluded.max_jobs,
                max_concurrent_jobs = excluded.max_concurrent_jobs,
                max_event_depth = excluded.max_event_depth
            """,
            (
                workflow.workflow_id,
                workflow.name,
                workflow.description,
                workflow.status,
                json.dumps([module.model_dump() for module in workflow.modules]),
                workflow.created_at.isoformat(),
                workflow.updated_at.isoformat(),
                workflow.max_jobs,
                workflow.max_concurrent_jobs,
                workflow.max_event_depth
            )
        )


def get_workflow(workflow_id: str) -> Workflow | None:
    """Retrieve a workflow by ID.

    Inputs:
        workflow_id: Workflow identifier

    Returns:
        Workflow | None: Retrieved workflow, if found
    """
    with get_connection() as connection:
        row = connection.execute(
            "SELECT * FROM workflows WHERE workflow_id = ?",
            (workflow_id,)
        ).fetchone()

    if row is None:
        return None

    data = dict(row)
    data["modules"] = json.loads(data["modules"])
    return Workflow.model_validate(data)


def list_workflows() -> list[Workflow]:
    """List persisted workflows.

    Returns:
        list[Workflow]: Workflows ordered by creation date
    """
    with get_connection() as connection:
        rows = connection.execute(
            "SELECT * FROM workflows ORDER BY created_at DESC"
        ).fetchall()

    workflows = []

    for row in rows:
        data = dict(row)
        data["modules"] = json.loads(data["modules"])
        workflows.append(Workflow.model_validate(data))

    return workflows


def claim_resource(resource: WorkflowResource) -> bool:
    """Register a resource if it has not been processed by this module.

    Inputs:
        resource: Workflow resource to register.

    Outputs:
        True if newly registered, otherwise False.
    """
    with get_connection() as conn:
        cursor = conn.execute(
            """
            INSERT OR IGNORE INTO workflow_resources (
                workflow_id, module_identifier, resource_key, first_seen_at
            ) VALUES (?, ?, ?, ?)
            """,
            (
                resource.workflow_id,
                resource.module_identifier,
                resource.resource_key,
                resource.first_seen_at.isoformat()
            )
        )

        return cursor.rowcount == 1


def count_jobs(workflow_id: str) -> int:
    """Count all jobs associated with a workflow.

    Inputs:
        workflow_id: Workflow ID.

    Outputs:
        Number of persisted jobs.
    """
    with get_connection() as connection:
        row = connection.execute(
            "SELECT COUNT(*) FROM jobs WHERE workflow_id = ?",
            (workflow_id,)
        ).fetchone()

        return row[0]


def create_event_dispatch(event_id: str, module_identifier: str) -> bool:
    """Create a pending event delivery record.

    Inputs:
        event_id: Event identifier
        module_identifier: Subscriber module identifier

    Returns:
        bool: True if created, False if already exists
    """
    with get_connection() as connection:
        cursor = connection.execute("""
            INSERT OR IGNORE INTO event_dispatches (
                event_id, module_identifier, status, created_at
            )
            VALUES (?, ?, 'pending', ?)
        """, (event_id, module_identifier, datetime.now(timezone.utc).isoformat()))

    return cursor.rowcount > 0


def update_event_dispatch(event_id: str, module_identifier: str, status: str, job_id: str | None = None, error: str | None = None) -> None:
    """Update an event delivery record.

    Inputs:
        event_id: Event identifier
        module_identifier: Subscriber module identifier
        status: New delivery status
        job_id: Associated subscriber job ID
        error: Optional delivery error

    Returns:
        None
    """
    completed_at = datetime.now(timezone.utc).isoformat() if status in ("completed", "failed") else None

    with get_connection() as connection:
        connection.execute("""
            UPDATE event_dispatches
            SET status = ?,
                job_id = COALESCE(?, job_id),
                error = ?,
                completed_at = ?
            WHERE event_id = ? AND module_identifier = ?
        """, (status, job_id, error, completed_at, event_id, module_identifier))


def list_pending_event_dispatches() -> list[dict]:
    """List event deliveries awaiting dispatch.

    Inputs:
        None

    Returns:
        list[dict]: Pending delivery records
    """
    with get_connection() as connection:
        rows = connection.execute("""
            SELECT *
            FROM event_dispatches
            WHERE status = 'pending'
            ORDER BY created_at
        """).fetchall()

    return [dict(row) for row in rows]


def get_event_dispatch(event_id: str, module_identifier: str) -> dict | None:
    """Retrieve an event delivery record.

    Inputs:
        event_id: Event identifier
        module_identifier: Subscriber module identifier

    Returns:
        dict | None: Delivery record, or None if not found
    """
    with get_connection() as connection:
        row = connection.execute("""
            SELECT *
            FROM event_dispatches
            WHERE event_id = ? AND module_identifier = ?
        """, (event_id, module_identifier)).fetchone()

    return dict(row) if row else None


def save_event_job(task: Task, event_id: str, module_identifier: str, resource_type: str | None = None, resource_key: str | None = None) -> bool:
    """Atomically save an event-triggered job and its delivery record.

    Inputs:
        task: Subscriber job
        event_id: Source event identifier
        module_identifier: Subscriber module identifier
        resource_type: Optional resource type
        resource_key: Optional normalized resource key

    Returns:
        bool: True if created, False if already delivered or deduplicated
    """
    with get_connection() as connection:
        connection.execute("""
            INSERT OR IGNORE INTO event_dispatches (
                event_id, module_identifier, status, created_at
            )
            VALUES (?, ?, 'pending', ?)
        """, (event_id, module_identifier, datetime.now(timezone.utc).isoformat()))

        dispatch = connection.execute("""
            SELECT status FROM event_dispatches
            WHERE event_id = ? AND module_identifier = ?
        """, (event_id, module_identifier)).fetchone()

        if dispatch["status"] != "pending":
            return False

        if task.workflow_id and resource_type and resource_key:
            cursor = connection.execute("""
                INSERT OR IGNORE INTO workflow_resources (
                    workflow_id, module_identifier, resource_key, first_seen_at
                )
                VALUES (?, ?, ?, ?)
            """, (
                task.workflow_id,
                module_identifier,
                f"{resource_type}:{resource_key}",
                datetime.now(timezone.utc).isoformat()
            ))

            if cursor.rowcount == 0:
                connection.execute("""
                    UPDATE event_dispatches
                    SET status = 'completed',
                        error = 'Resource already claimed',
                        completed_at = ?
                    WHERE event_id = ? AND module_identifier = ?
                """, (
                    datetime.now(timezone.utc).isoformat(),
                    event_id,
                    module_identifier
                ))
                return False

        connection.execute("""
            INSERT INTO jobs (
                job_id, module, workflow_id, status, config, inputs, subscriptions,
                output, error, event_depth, progress_current, progress_total,
                created_at, started_at, completed_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            task.job_id,
            task.module,
            task.workflow_id,
            task.status,
            json.dumps(task.config),
            json.dumps(task.inputs),
            json.dumps(task.subscriptions),
            json.dumps(task.output) if task.output is not None else None,
            task.error,
            task.event_depth,
            task.progress_current,
            task.progress_total,
            task.created_at.isoformat(),
            task.started_at.isoformat() if task.started_at else None,
            task.completed_at.isoformat() if task.completed_at else None
        ))

        connection.execute("""
            UPDATE event_dispatches
            SET status = 'queued', job_id = ?
            WHERE event_id = ? AND module_identifier = ?
        """, (task.job_id, event_id, module_identifier))

    return True