import json
import sqlite3
from pathlib import Path

DATABASE_PATH = Path(__file__).resolve().parent.parent / "trace_lab.db"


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
