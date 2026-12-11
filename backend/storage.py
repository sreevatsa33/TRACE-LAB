import json
import sqlite3
from pathlib import Path

DATABASE_PATH = Path(__file__).resolve().parent.parent / "trace_lab.db"


def initialize_database():
    with sqlite3.connect(DATABASE_PATH) as connection:
        connection.execute("""
            CREATE TABLE IF NOT EXISTS investigations (
                investigation_id TEXT PRIMARY KEY,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                repository TEXT NOT NULL,
                issue TEXT NOT NULL,
                result_json TEXT NOT NULL
            )
        """)


def save_investigation(repository: str, issue: str, result: dict):
    with sqlite3.connect(DATABASE_PATH) as connection:
        connection.execute(
            """
            INSERT INTO investigations
            (investigation_id, repository, issue, result_json)
            VALUES (?, ?, ?, ?)
            """,
            (
                result["investigation_id"],
                repository,
                issue,
                json.dumps(result)
            )
        )


def get_investigation(investigation_id: str):
    with sqlite3.connect(DATABASE_PATH) as connection:
        connection.row_factory = sqlite3.Row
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
