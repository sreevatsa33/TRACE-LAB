import json
import sqlite3
from pathlib import Path

DATABASE_PATH = Path(__file__).resolve().parent.parent / "trace_lab.db"

STATUS_SEVERITY = {
    "failed": "critical",
    "completed_with_fallback": "medium",
    "completed": "low",
    "unknown": "unknown"
}


def connect():
    connection = sqlite3.connect(DATABASE_PATH)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def initialize_database():
    with connect() as connection:
        connection.execute("""
            CREATE TABLE IF NOT EXISTS investigations (
                investigation_id TEXT PRIMARY KEY,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                repository TEXT NOT NULL,
                issue TEXT NOT NULL,
                result_json TEXT NOT NULL
            )
        """)

        connection.execute("""
            CREATE TABLE IF NOT EXISTS traces (
                trace_id TEXT PRIMARY KEY,
                investigation_id TEXT NOT NULL UNIQUE,
                root_event_id TEXT NOT NULL,
                started_at TEXT NOT NULL,
                ended_at TEXT NOT NULL,
                status TEXT NOT NULL,
                FOREIGN KEY (investigation_id)
                    REFERENCES investigations(investigation_id)
            )
        """)

        connection.execute("""
            CREATE TABLE IF NOT EXISTS trace_events (
                event_id TEXT PRIMARY KEY,
                trace_id TEXT NOT NULL,
                parent_event_id TEXT,
                event_type TEXT NOT NULL,
                name TEXT NOT NULL,
                status TEXT NOT NULL,
                started_at TEXT NOT NULL,
                ended_at TEXT,
                duration_ms REAL,
                attributes_json TEXT NOT NULL,
                FOREIGN KEY (trace_id)
                    REFERENCES traces(trace_id) ON DELETE CASCADE,
                FOREIGN KEY (parent_event_id)
                    REFERENCES trace_events(event_id)
            )
        """)

        connection.execute("""
            CREATE INDEX IF NOT EXISTS idx_trace_events_trace_id
            ON trace_events(trace_id)
        """)

        connection.execute("""
            CREATE INDEX IF NOT EXISTS idx_trace_events_parent_id
            ON trace_events(parent_event_id)
        """)

        connection.execute("""
            CREATE INDEX IF NOT EXISTS idx_investigations_created_at
            ON investigations(created_at)
        """)


def save_investigation(repository: str, issue: str, result: dict):
    investigation_id = result["investigation_id"]
    trace_id = result.get("trace_id", investigation_id)
    events = result.get("trace_events", [])

    root_event = next(
        (event for event in events if event["event_type"] == "trace"),
        None
    )

    if root_event is None:
        raise ValueError("Investigation result is missing its root trace event")

    with connect() as connection:
        connection.execute(
            """
            INSERT INTO investigations
            (investigation_id, repository, issue, result_json)
            VALUES (?, ?, ?, ?)
            """,
            (
                investigation_id,
                repository,
                issue,
                json.dumps(result)
            )
        )

        connection.execute(
            """
            INSERT INTO traces
            (trace_id, investigation_id, root_event_id, started_at, ended_at, status)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                trace_id,
                investigation_id,
                root_event["event_id"],
                root_event["started_at"],
                root_event["ended_at"],
                root_event["status"]
            )
        )

        for event in events:
            connection.execute(
                """
                INSERT INTO trace_events
                (
                    event_id,
                    trace_id,
                    parent_event_id,
                    event_type,
                    name,
                    status,
                    started_at,
                    ended_at,
                    duration_ms,
                    attributes_json
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    event["event_id"],
                    trace_id,
                    event.get("parent_event_id"),
                    event["event_type"],
                    event["name"],
                    event["status"],
                    event["started_at"],
                    event.get("ended_at"),
                    event.get("duration_ms"),
                    json.dumps(event.get("attributes", {}), ensure_ascii=False)
                )
            )


def _get_status(result: dict, trace_status: str | None) -> str:
    if trace_status:
        return trace_status

    events = result.get("trace_events", [])
    root_event = next(
        (event for event in events if event.get("event_type") == "trace"),
        None
    )

    if root_event:
        return root_event.get("status", "unknown")

    return "unknown"


def _investigation_summary(row) -> dict:
    result = json.loads(row["result_json"])
    status = _get_status(result, row["trace_status"])
    metrics = result.get("metrics") or {}
    report = result.get("report") or ""

    return {
        "investigation_id": row["investigation_id"],
        "created_at": row["created_at"],
        "repository": row["repository"],
        "issue": row["issue"],
        "status": status,
        "severity": STATUS_SEVERITY.get(status, "unknown"),
        "report_preview": report[:240],
        "metrics": {
            "duration_seconds": metrics.get("duration_seconds"),
            "model_calls": metrics.get("model_calls"),
            "tool_calls": metrics.get("tool_calls"),
            "total_tokens": metrics.get("total_tokens")
        }
    }


def list_investigations(
    limit: int = 20,
    offset: int = 0,
    search: str | None = None,
    status: str | None = None
) -> dict:
    query = """
        SELECT
            i.investigation_id,
            i.created_at,
            i.repository,
            i.issue,
            i.result_json,
            t.status AS trace_status
        FROM investigations i
        LEFT JOIN traces t
            ON t.investigation_id = i.investigation_id
    """
    parameters = []

    if search:
        query += """
            WHERE (
                i.repository LIKE ?
                OR i.issue LIKE ?
                OR i.investigation_id LIKE ?
            )
        """
        term = f"%{search}%"
        parameters.extend([term, term, term])

    query += " ORDER BY i.created_at DESC, i.rowid DESC"

    with connect() as connection:
        rows = connection.execute(query, parameters).fetchall()

    investigations = [_investigation_summary(row) for row in rows]

    if status:
        investigations = [
            item for item in investigations
            if item["status"] == status
        ]

    total = len(investigations)
    items = investigations[offset:offset + limit]

    return {
        "items": items,
        "total": total,
        "limit": limit,
        "offset": offset
    }


def get_dashboard_summary() -> dict:
    with connect() as connection:
        rows = connection.execute("""
            SELECT i.result_json, t.status AS trace_status
            FROM investigations i
            LEFT JOIN traces t
                ON t.investigation_id = i.investigation_id
        """).fetchall()

    counts = {
        "completed": 0,
        "completed_with_fallback": 0,
        "failed": 0,
        "unknown": 0
    }

    for row in rows:
        result = json.loads(row["result_json"])
        status = _get_status(result, row["trace_status"])

        if status not in counts:
            counts[status] = 0

        counts[status] += 1

    total = len(rows)
    completed = counts["completed"]

    return {
        "total": total,
        "completed": completed,
        "completed_with_fallback": counts["completed_with_fallback"],
        "failed": counts["failed"],
        "unknown": counts["unknown"],
        "success_rate": round(completed / total * 100, 1) if total else 0.0,
        "severity_counts": {
            "critical": counts["failed"],
            "medium": counts["completed_with_fallback"],
            "low": completed,
            "unknown": counts["unknown"]
        }
    }


def get_trace(investigation_id: str):
    with connect() as connection:
        trace = connection.execute(
            """
            SELECT trace_id, investigation_id, root_event_id,
                   started_at, ended_at, status
            FROM traces
            WHERE investigation_id = ?
            """,
            (investigation_id,)
        ).fetchone()

        if trace is None:
            return None

        rows = connection.execute(
            """
            SELECT event_id, trace_id, parent_event_id, event_type,
                   name, status, started_at, ended_at, duration_ms,
                   attributes_json
            FROM trace_events
            WHERE trace_id = ?
            ORDER BY rowid
            """,
            (trace["trace_id"],)
        ).fetchall()

    return {
        "trace_id": trace["trace_id"],
        "investigation_id": trace["investigation_id"],
        "root_event_id": trace["root_event_id"],
        "started_at": trace["started_at"],
        "ended_at": trace["ended_at"],
        "status": trace["status"],
        "events": [
            {
                "event_id": row["event_id"],
                "trace_id": row["trace_id"],
                "parent_event_id": row["parent_event_id"],
                "event_type": row["event_type"],
                "name": row["name"],
                "status": row["status"],
                "started_at": row["started_at"],
                "ended_at": row["ended_at"],
                "duration_ms": row["duration_ms"],
                "attributes": json.loads(row["attributes_json"])
            }
            for row in rows
        ]
    }


def get_investigation(investigation_id: str):
    with connect() as connection:
        row = connection.execute(
            """
            SELECT investigation_id, created_at, repository, issue, result_json
            FROM investigations
            WHERE investigation_id = ?
            """,
            (investigation_id,)
        ).fetchone()

    if row is None:
        return None

    return {
        "investigation_id": row["investigation_id"],
        "created_at": row["created_at"],
        "repository": row["repository"],
        "issue": row["issue"],
        "result": json.loads(row["result_json"])
    }