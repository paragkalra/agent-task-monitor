from __future__ import annotations

import json
import sqlite3
import uuid
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Iterator


class ValidationError(ValueError):
    """Raised when a client payload is invalid."""


class TaskNotFoundError(KeyError):
    """Raised when a referenced task does not exist."""


def utc_now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def normalize_skill_name(name: str) -> str:
    return name.strip().lower()


@dataclass
class Evaluation:
    task_id: str
    expected_skills: list[str]
    observed_skills: list[str]
    missing_skills: list[str]
    notified: bool


class AgentTaskStore:
    def __init__(self, db_path: str | Path) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    @contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()

    def _init_db(self) -> None:
        with self.connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS tasks (
                    id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    repo TEXT,
                    ticket_ref TEXT,
                    branch TEXT,
                    status TEXT NOT NULL,
                    primary_agent TEXT,
                    review_agents_json TEXT NOT NULL,
                    expected_skills_json TEXT NOT NULL,
                    metadata_json TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS skill_runs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    task_id TEXT NOT NULL,
                    skill_name TEXT NOT NULL,
                    normalized_skill_name TEXT NOT NULL,
                    agent_name TEXT NOT NULL,
                    phase TEXT,
                    status TEXT NOT NULL,
                    metadata_json TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY(task_id) REFERENCES tasks(id)
                );

                CREATE TABLE IF NOT EXISTS pull_requests (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    task_id TEXT NOT NULL,
                    number INTEGER,
                    url TEXT,
                    title TEXT,
                    status TEXT NOT NULL,
                    metadata_json TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY(task_id) REFERENCES tasks(id)
                );

                CREATE TABLE IF NOT EXISTS review_rounds (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    task_id TEXT NOT NULL,
                    round_number INTEGER NOT NULL,
                    reviewer_agent TEXT NOT NULL,
                    findings_count INTEGER NOT NULL,
                    status TEXT NOT NULL,
                    summary TEXT,
                    metadata_json TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY(task_id) REFERENCES tasks(id)
                );

                CREATE UNIQUE INDEX IF NOT EXISTS idx_review_rounds_task_round
                ON review_rounds(task_id, round_number);

                CREATE TABLE IF NOT EXISTS review_findings (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    review_round_id INTEGER NOT NULL,
                    severity TEXT,
                    title TEXT NOT NULL,
                    file_path TEXT,
                    line_number INTEGER,
                    status TEXT NOT NULL,
                    summary TEXT,
                    metadata_json TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY(review_round_id) REFERENCES review_rounds(id)
                );

                CREATE TABLE IF NOT EXISTS notifications (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    task_id TEXT NOT NULL,
                    channel TEXT NOT NULL,
                    kind TEXT NOT NULL,
                    message TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY(task_id) REFERENCES tasks(id)
                );
                """
            )

    def start_task(self, payload: dict[str, Any]) -> dict[str, Any]:
        task_id = payload.get("task_id") or str(uuid.uuid4())
        now = utc_now()
        title = payload.get("title")
        if not title:
            raise ValidationError("missing required field: title")
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO tasks (
                    id, title, repo, ticket_ref, branch, status, primary_agent,
                    review_agents_json, expected_skills_json, metadata_json,
                    created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    title=excluded.title,
                    repo=excluded.repo,
                    ticket_ref=excluded.ticket_ref,
                    branch=excluded.branch,
                    status=excluded.status,
                    primary_agent=excluded.primary_agent,
                    review_agents_json=excluded.review_agents_json,
                    expected_skills_json=excluded.expected_skills_json,
                    metadata_json=excluded.metadata_json,
                    updated_at=excluded.updated_at
                """,
                (
                    task_id,
                    title,
                    payload.get("repo"),
                    payload.get("ticket_ref"),
                    payload.get("branch"),
                    payload.get("status", "in_progress"),
                    payload.get("primary_agent"),
                    json.dumps(payload.get("review_agents") or []),
                    json.dumps(payload.get("expected_skills") or []),
                    json.dumps(payload.get("metadata") or {}),
                    now,
                    now,
                ),
            )
        return self.get_task(task_id)

    def record_skill_run(self, task_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        now = utc_now()
        if not payload.get("skill_name"):
            raise ValidationError("missing required field: skill_name")
        if not payload.get("agent_name"):
            raise ValidationError("missing required field: agent_name")
        with self.connect() as conn:
            self._ensure_task_exists(conn, task_id)
            conn.execute(
                """
                INSERT INTO skill_runs (
                    task_id, skill_name, normalized_skill_name, agent_name,
                    phase, status, metadata_json, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    task_id,
                    payload["skill_name"],
                    normalize_skill_name(payload["skill_name"]),
                    payload["agent_name"],
                    payload.get("phase"),
                    payload.get("status", "completed"),
                    json.dumps(payload.get("metadata") or {}),
                    now,
                ),
            )
            conn.execute("UPDATE tasks SET updated_at=? WHERE id=?", (now, task_id))
        return self.get_task(task_id)

    def record_pr(self, task_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        now = utc_now()
        with self.connect() as conn:
            self._ensure_task_exists(conn, task_id)
            conn.execute(
                """
                INSERT INTO pull_requests (
                    task_id, number, url, title, status, metadata_json, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    task_id,
                    payload.get("number"),
                    payload.get("url"),
                    payload.get("title"),
                    payload.get("status", "open"),
                    json.dumps(payload.get("metadata") or {}),
                    now,
                ),
            )
            conn.execute("UPDATE tasks SET updated_at=? WHERE id=?", (now, task_id))
        return self.get_task(task_id)

    def record_review_round(self, task_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        now = utc_now()
        reviewer_agent = payload.get("reviewer_agent")
        if not reviewer_agent:
            raise ValidationError("missing required field: reviewer_agent")
        findings = self._normalize_findings(payload.get("findings") or [])
        findings_count = len(findings) if findings else int(payload.get("findings_count", 0))
        explicit_round_number = payload.get("round_number")
        with self.connect() as conn:
            self._ensure_task_exists(conn, task_id)
            conn.execute("BEGIN IMMEDIATE")
            attempts = 0
            while True:
                attempts += 1
                round_number = explicit_round_number
                if round_number is None:
                    row = conn.execute(
                        "SELECT COALESCE(MAX(round_number), 0) + 1 AS next_round FROM review_rounds WHERE task_id=?",
                        (task_id,),
                    ).fetchone()
                    round_number = int(row["next_round"])
                try:
                    cursor = conn.execute(
                        """
                        INSERT INTO review_rounds (
                            task_id, round_number, reviewer_agent, findings_count,
                            status, summary, metadata_json, created_at
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            task_id,
                            round_number,
                            reviewer_agent,
                            findings_count,
                            payload.get("status", "completed"),
                            payload.get("summary"),
                            json.dumps(payload.get("metadata") or {}),
                            now,
                        ),
                    )
                    break
                except sqlite3.IntegrityError as exc:
                    if explicit_round_number is not None:
                        raise ValidationError(
                            f"review round {explicit_round_number} already exists for task {task_id}"
                        ) from exc
                    if attempts >= 5:
                        raise ValidationError(
                            f"could not allocate review round for task {task_id}"
                        ) from exc
            review_round_id = int(cursor.lastrowid)
            for finding in findings:
                conn.execute(
                    """
                    INSERT INTO review_findings (
                        review_round_id, severity, title, file_path, line_number,
                        status, summary, metadata_json, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        review_round_id,
                        finding.get("severity"),
                        finding["title"],
                        finding.get("file"),
                        finding.get("line"),
                        finding.get("status", "open"),
                        finding.get("summary"),
                        json.dumps(finding.get("metadata") or {}),
                        now,
                    ),
                )
            conn.execute("UPDATE tasks SET updated_at=? WHERE id=?", (now, task_id))
        return self.get_task(task_id)

    def finish_task(self, task_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        now = utc_now()
        with self.connect() as conn:
            self._ensure_task_exists(conn, task_id)
            if "metadata" in payload:
                conn.execute(
                    "UPDATE tasks SET status=?, metadata_json=?, updated_at=? WHERE id=?",
                    (payload.get("status", "completed"), json.dumps(payload["metadata"]), now, task_id),
                )
            else:
                conn.execute(
                    "UPDATE tasks SET status=?, updated_at=? WHERE id=?",
                    (payload.get("status", "completed"), now, task_id),
                )
        return self.get_task(task_id)

    def list_tasks(self) -> list[dict[str, Any]]:
        with self.connect() as conn:
            rows = conn.execute(
                "SELECT * FROM tasks ORDER BY updated_at DESC, created_at DESC"
            ).fetchall()
            tasks = [self._hydrate_task(row) for row in rows]
            for task in tasks:
                task["review_rounds"] = [
                    self._hydrate_review_round(conn, review_row)
                    for review_row in conn.execute(
                        """
                        SELECT * FROM review_rounds
                        WHERE task_id=?
                        ORDER BY round_number ASC, created_at ASC
                        """,
                        (task["id"],),
                    ).fetchall()
                ]
        for task in tasks:
            task["evaluation"] = self.evaluate_task(task["id"], notify=False).__dict__
            task["review_summary"] = self._review_summary(task)
        return tasks

    def get_task(self, task_id: str) -> dict[str, Any]:
        with self.connect() as conn:
            row = conn.execute("SELECT * FROM tasks WHERE id=?", (task_id,)).fetchone()
            if row is None:
                raise TaskNotFoundError(task_id)
            task = self._hydrate_task(row)
            task["skill_runs"] = [
                dict(skill_row)
                for skill_row in conn.execute(
                    "SELECT * FROM skill_runs WHERE task_id=? ORDER BY created_at ASC",
                    (task_id,),
                ).fetchall()
            ]
            task["pull_requests"] = [
                dict(pr_row)
                for pr_row in conn.execute(
                    "SELECT * FROM pull_requests WHERE task_id=? ORDER BY created_at ASC",
                    (task_id,),
                ).fetchall()
            ]
            task["review_rounds"] = [
                self._hydrate_review_round(conn, review_row)
                for review_row in conn.execute(
                    """
                    SELECT * FROM review_rounds
                    WHERE task_id=?
                    ORDER BY round_number ASC, created_at ASC
                    """,
                    (task_id,),
                ).fetchall()
            ]
            task["notifications"] = [
                dict(note_row)
                for note_row in conn.execute(
                    "SELECT * FROM notifications WHERE task_id=? ORDER BY created_at ASC",
                    (task_id,),
                ).fetchall()
            ]
        task["evaluation"] = self.evaluate_task(task_id, notify=False).__dict__
        task["review_summary"] = self._review_summary(task)
        return task

    def evaluate_task(self, task_id: str, notify: bool) -> Evaluation:
        with self.connect() as conn:
            task = conn.execute("SELECT * FROM tasks WHERE id=?", (task_id,)).fetchone()
            if task is None:
                raise TaskNotFoundError(task_id)
            expected = [
                normalize_skill_name(name)
                for name in json.loads(task["expected_skills_json"])
            ]
            observed = [
                row["normalized_skill_name"]
                for row in conn.execute(
                    """
                    SELECT DISTINCT normalized_skill_name
                    FROM skill_runs
                    WHERE task_id=? AND status != 'skipped'
                    """,
                    (task_id,),
                ).fetchall()
            ]
        missing = [name for name in expected if name not in observed]
        notified = False
        if notify and missing:
            self.record_notification(
                task_id=task_id,
                channel="system",
                kind="missing_skills",
                message=f"Task {task_id} is missing expected skills: {', '.join(missing)}",
            )
            notified = True
        return Evaluation(
            task_id=task_id,
            expected_skills=expected,
            observed_skills=observed,
            missing_skills=missing,
            notified=notified,
        )

    def record_notification(self, task_id: str, channel: str, kind: str, message: str) -> None:
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO notifications (task_id, channel, kind, message, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (task_id, channel, kind, message, utc_now()),
            )

    def _hydrate_task(self, row: sqlite3.Row) -> dict[str, Any]:
        return {
            "id": row["id"],
            "title": row["title"],
            "repo": row["repo"],
            "ticket_ref": row["ticket_ref"],
            "branch": row["branch"],
            "status": row["status"],
            "primary_agent": row["primary_agent"],
            "review_agents": json.loads(row["review_agents_json"]),
            "expected_skills": json.loads(row["expected_skills_json"]),
            "metadata": json.loads(row["metadata_json"]),
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
        }

    def _ensure_task_exists(self, conn: sqlite3.Connection, task_id: str) -> None:
        row = conn.execute("SELECT 1 FROM tasks WHERE id=?", (task_id,)).fetchone()
        if row is None:
            raise TaskNotFoundError(task_id)

    def _hydrate_review_round(
        self, conn: sqlite3.Connection, row: sqlite3.Row
    ) -> dict[str, Any]:
        review_round = dict(row)
        review_round["findings"] = [
            {
                "id": finding_row["id"],
                "severity": finding_row["severity"],
                "title": finding_row["title"],
                "file": finding_row["file_path"],
                "line": finding_row["line_number"],
                "status": finding_row["status"],
                "summary": finding_row["summary"],
                "metadata": json.loads(finding_row["metadata_json"]),
                "created_at": finding_row["created_at"],
            }
            for finding_row in conn.execute(
                """
                SELECT * FROM review_findings
                WHERE review_round_id=?
                ORDER BY id ASC
                """,
                (row["id"],),
            ).fetchall()
        ]
        review_round["metadata"] = json.loads(review_round.pop("metadata_json"))
        return review_round

    def _normalize_findings(self, findings: list[dict[str, Any]]) -> list[dict[str, Any]]:
        normalized: list[dict[str, Any]] = []
        for finding in findings:
            if "title" not in finding or not str(finding["title"]).strip():
                raise ValidationError("each finding must include a non-empty 'title'")
            line = finding.get("line")
            if line is not None:
                line = int(line)
            normalized.append(
                {
                    "severity": finding.get("severity"),
                    "title": str(finding["title"]).strip(),
                    "file": finding.get("file"),
                    "line": line,
                    "status": finding.get("status", "open"),
                    "summary": finding.get("summary"),
                    "metadata": finding.get("metadata") or {},
                }
            )
        return normalized

    def _review_summary(self, task: dict[str, Any]) -> dict[str, Any]:
        declared_review_agents = task["review_agents"]
        actual_review_agents = []
        findings_by_round = []
        total_findings = 0
        severity_counts: dict[str, int] = {}

        for review_round in task.get("review_rounds", []):
            reviewer = review_round["reviewer_agent"]
            if reviewer not in actual_review_agents:
                actual_review_agents.append(reviewer)
            total_findings += int(review_round["findings_count"])
            for finding in review_round.get("findings", []):
                severity = finding.get("severity")
                if severity:
                    severity_counts[severity] = severity_counts.get(severity, 0) + 1
            findings_by_round.append(
                {
                    "round_number": review_round["round_number"],
                    "reviewer_agent": reviewer,
                    "findings_count": int(review_round["findings_count"]),
                }
            )

        reviewers = declared_review_agents[:]
        for reviewer in actual_review_agents:
            if reviewer not in reviewers:
                reviewers.append(reviewer)

        findings_display = ", ".join(
            f"R{entry['round_number']}:{entry['findings_count']}"
            for entry in findings_by_round
        )

        return {
            "declared_review_agents": declared_review_agents,
            "actual_review_agents": actual_review_agents,
            "reviewers": reviewers,
            "round_count": len(task.get("review_rounds", [])),
            "total_findings": total_findings,
            "findings_by_round": findings_by_round,
            "findings_display": findings_display,
            "severity_counts": severity_counts,
        }
