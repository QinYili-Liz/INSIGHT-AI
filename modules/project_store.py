import sqlite3
import json
import uuid
from pathlib import Path
from datetime import datetime, timezone

DB = (
    Path(__file__).resolve().parents[1]
    / "data" / "research_projects.db"
)

def now():
    return datetime.now(timezone.utc).isoformat()

def connect():
    DB.parent.mkdir(exist_ok=True)
    conn = sqlite3.connect(DB, timeout=30)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn

def init_db():
    with connect() as conn:
        conn.executescript("""
        CREATE TABLE IF NOT EXISTS research_projects (
            project_id TEXT PRIMARY KEY,
            project_name TEXT NOT NULL,
            brand TEXT,
            market TEXT,
            created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS research_runs (
            run_id TEXT PRIMARY KEY,
            project_id TEXT NOT NULL,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            status TEXT NOT NULL,
            remote_run_id TEXT,
            inputs_json TEXT NOT NULL,
            result_json TEXT,
            validation_json TEXT,
            error_message TEXT,
            FOREIGN KEY(project_id)
                REFERENCES research_projects(project_id)
        );
        """)
    conn.close()

def create_project(inputs):
    project_id = uuid.uuid4().hex
    with connect() as conn:
        conn.execute(
            """INSERT INTO research_projects
            VALUES (?, ?, ?, ?, ?)""",
            (
                project_id,
                inputs.get("research_topic") or "Untitled",
                inputs.get("brand_name", ""),
                inputs.get("market_scope", ""),
                now()
            )
        )
    conn.close()
    return project_id

def start_run(project_id, inputs):
    run_id = uuid.uuid4().hex
    with connect() as conn:
        conn.execute(
            """INSERT INTO research_runs
            (run_id, project_id, created_at, updated_at,
             status, inputs_json)
            VALUES (?, ?, ?, ?, ?, ?)""",
            (
                run_id, project_id, now(), now(),
                "running",
                json.dumps(inputs, ensure_ascii=False)
            )
        )
    conn.close()
    return run_id

def update_remote_id(run_id, remote_id):
    if not remote_id:
        return
    with connect() as conn:
        conn.execute(
            """UPDATE research_runs
            SET remote_run_id=?, updated_at=?
            WHERE run_id=?""",
            (remote_id, now(), run_id)
        )
    conn.close()

def finish_run(run_id, result, validation):
    with connect() as conn:
        conn.execute(
            """UPDATE research_runs
            SET status=?, updated_at=?,
                remote_run_id=?, result_json=?,
                validation_json=?
            WHERE run_id=?""",
            (
                validation["status"],
                now(),
                result.get("workflow_run_id"),
                json.dumps(result, ensure_ascii=False),
                json.dumps(validation, ensure_ascii=False),
                run_id
            )
        )
    conn.close()

def fail_run(run_id, message):
    with connect() as conn:
        conn.execute(
            """UPDATE research_runs
            SET status=?, updated_at=?, error_message=?
            WHERE run_id=?""",
            ("execution_uncertain", now(), message, run_id)
        )
    conn.close()

def list_projects():
    with connect() as conn:
        result = [
            dict(row) for row in conn.execute(
                """SELECT * FROM research_projects
                ORDER BY created_at DESC"""
            )
        ]
    conn.close()
    return result

def list_runs():
    with connect() as conn:
        result = [
            dict(row) for row in conn.execute(
                """SELECT r.*, p.project_name, p.brand
                FROM research_runs r
                JOIN research_projects p
                ON r.project_id=p.project_id
                ORDER BY r.created_at DESC"""
            )
        ]
    conn.close()
    return result
