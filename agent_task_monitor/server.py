from __future__ import annotations

import argparse
import html
import json
import os
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from agent_task_monitor.notifications import send_notifications
from agent_task_monitor.storage import AgentTaskStore, TaskNotFoundError, ValidationError


DEFAULT_DB_PATH = (
    Path.home() / ".local" / "share" / "agent-task-monitor" / "dashboard.sqlite3"
)
MAX_REQUEST_BODY_BYTES = 1024 * 1024


class RequestTooLargeError(ValueError):
    """Raised when a request body exceeds the configured limit."""


def escape_text(value: Any) -> str:
    if value is None or value == "":
        return "-"
    return html.escape(str(value), quote=True)


def escape_joined(values: list[Any]) -> str:
    if not values:
        return "-"
    return ", ".join(escape_text(value) for value in values)


def json_response(handler: BaseHTTPRequestHandler, payload: Any, status: int = 200) -> None:
    body = json.dumps(payload, indent=2).encode("utf-8")
    handler.send_response(status)
    handler.send_header("Content-Type", "application/json")
    handler.send_header("Content-Length", str(len(body)))
    handler.end_headers()
    handler.wfile.write(body)


def html_response(handler: BaseHTTPRequestHandler, html: str) -> None:
    body = html.encode("utf-8")
    handler.send_response(200)
    handler.send_header("Content-Type", "text/html; charset=utf-8")
    handler.send_header("Content-Length", str(len(body)))
    handler.end_headers()
    handler.wfile.write(body)


def render_dashboard(tasks: list[dict[str, Any]]) -> str:
    rows: list[str] = []
    for task in tasks:
        evaluation = task["evaluation"]
        review_summary = task["review_summary"]
        task_id = escape_text(task["id"])
        rows.append(
            "<tr>"
            f"<td><a href='/api/tasks/{task_id}'>{escape_text(task['title'])}</a></td>"
            f"<td>{escape_text(task['repo'])}</td>"
            f"<td>{escape_text(task['ticket_ref'])}</td>"
            f"<td>{escape_text(task['status'])}</td>"
            f"<td>{escape_text(task['primary_agent'])}</td>"
            f"<td>{escape_joined(review_summary['reviewers'])}</td>"
            f"<td>{review_summary['round_count']}</td>"
            f"<td>{escape_text(review_summary['findings_display'])}</td>"
            f"<td>{review_summary['total_findings']}</td>"
            f"<td>{escape_joined(task['expected_skills'])}</td>"
            f"<td>{escape_joined(evaluation['observed_skills'])}</td>"
            f"<td>{escape_joined(evaluation['missing_skills'])}</td>"
            f"<td>{escape_text(task['updated_at'])}</td>"
            "</tr>"
        )
    table_rows = "\n".join(rows) or "<tr><td colspan='13'>No tasks yet.</td></tr>"
    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>Agent Task Monitor</title>
  <style>
    :root {{
      --bg: #f6f0e7;
      --fg: #1e1d1a;
      --muted: #625d56;
      --card: #fffdf9;
      --accent: #b84d27;
      --grid: #d8cab6;
    }}
    body {{
      margin: 0;
      font-family: "Iowan Old Style", "Palatino Linotype", serif;
      background:
        radial-gradient(circle at top left, rgba(184,77,39,0.12), transparent 30%),
        linear-gradient(180deg, #fbf6ef 0%, var(--bg) 100%);
      color: var(--fg);
    }}
    main {{
      padding: 32px;
    }}
    h1 {{
      margin: 0 0 12px;
      font-size: 2.2rem;
      letter-spacing: 0.02em;
    }}
    p {{
      color: var(--muted);
      max-width: 72ch;
    }}
    .card {{
      background: var(--card);
      border: 1px solid var(--grid);
      border-radius: 18px;
      padding: 20px;
      box-shadow: 0 14px 40px rgba(30, 29, 26, 0.08);
      overflow-x: auto;
    }}
    table {{
      width: 100%;
      border-collapse: collapse;
      font-size: 0.95rem;
    }}
    th, td {{
      text-align: left;
      padding: 12px 10px;
      border-bottom: 1px solid var(--grid);
      vertical-align: top;
    }}
    th {{
      color: var(--muted);
      font-weight: 600;
    }}
    a {{
      color: var(--accent);
      text-decoration: none;
    }}
    @media (max-width: 800px) {{
      main {{ padding: 18px; }}
      h1 {{ font-size: 1.7rem; }}
    }}
  </style>
</head>
<body>
  <main>
    <h1>Agent Task Monitor</h1>
    <p>Track tasks, tickets, PRs, agents, expected skills, observed skill runs, and missing-skill alerts across multiple coding and review agents.</p>
    <div class="card">
      <table>
        <thead>
          <tr>
            <th>Task</th>
            <th>Repo</th>
            <th>Ticket</th>
            <th>Status</th>
            <th>Primary Agent</th>
            <th>Review Agents</th>
            <th>Review Rounds</th>
            <th>Findings By Round</th>
            <th>Total Findings</th>
            <th>Expected Skills</th>
            <th>Observed Skills</th>
            <th>Missing Skills</th>
            <th>Updated</th>
          </tr>
        </thead>
        <tbody>
          {table_rows}
        </tbody>
      </table>
    </div>
  </main>
</body>
</html>"""


class MonitorHandler(BaseHTTPRequestHandler):
    store: AgentTaskStore

    def _read_json(self) -> dict[str, Any]:
        length = int(self.headers.get("Content-Length", "0"))
        if length > MAX_REQUEST_BODY_BYTES:
            raise RequestTooLargeError(
                f"request body too large: {length} bytes exceeds {MAX_REQUEST_BODY_BYTES}"
            )
        raw = self.rfile.read(length) if length else b"{}"
        return json.loads(raw or b"{}")

    def _send_not_found(self) -> None:
        json_response(self, {"error": "not found"}, status=404)

    def do_GET(self) -> None:  # noqa: N802
        path = urlparse(self.path).path
        if path == "/":
            html_response(self, render_dashboard(self.store.list_tasks()))
            return
        if path == "/api/tasks":
            json_response(self, self.store.list_tasks())
            return
        if path.startswith("/api/tasks/"):
            task_id = path.removeprefix("/api/tasks/")
            try:
                json_response(self, self.store.get_task(task_id))
            except KeyError:
                self._send_not_found()
            return
        self._send_not_found()

    def do_POST(self) -> None:  # noqa: N802
        path = urlparse(self.path).path
        try:
            payload = self._read_json()
            if path == "/api/tasks/start":
                json_response(self, self.store.start_task(payload), status=HTTPStatus.CREATED)
                return
            if path.startswith("/api/tasks/") and path.endswith("/skills"):
                task_id = path.split("/")[3]
                json_response(
                    self,
                    self.store.record_skill_run(task_id, payload),
                    status=HTTPStatus.CREATED,
                )
                return
            if path.startswith("/api/tasks/") and path.endswith("/prs"):
                task_id = path.split("/")[3]
                json_response(
                    self,
                    self.store.record_pr(task_id, payload),
                    status=HTTPStatus.CREATED,
                )
                return
            if path.startswith("/api/tasks/") and path.endswith("/reviews"):
                task_id = path.split("/")[3]
                json_response(
                    self,
                    self.store.record_review_round(task_id, payload),
                    status=HTTPStatus.CREATED,
                )
                return
            if path.startswith("/api/tasks/") and path.endswith("/finish"):
                task_id = path.split("/")[3]
                self.store.finish_task(task_id, payload)
                evaluation = self.store.evaluate_task(task_id, notify=True)
                warnings: list[str] = []
                if evaluation.missing_skills:
                    subject = f"Missing skills for task {task_id}"
                    task = self.store.get_task(task_id)
                    body = (
                        f"Task: {task['title']}\n"
                        f"Repo: {task.get('repo') or '-'}\n"
                        f"Ticket: {task.get('ticket_ref') or '-'}\n"
                        f"Missing skills: {', '.join(evaluation.missing_skills)}\n"
                    )
                    try:
                        for channel in send_notifications(subject, body):
                            self.store.record_notification(
                                task_id=task_id,
                                channel=channel,
                                kind="missing_skills",
                                message=body,
                            )
                    except Exception as exc:  # noqa: BLE001
                        warning = f"notification delivery failed: {exc}"
                        warnings.append(warning)
                        self.store.record_notification(
                            task_id=task_id,
                            channel="system",
                            kind="notification_failure",
                            message=warning,
                        )
                json_response(
                    self,
                    {
                        "task": self.store.get_task(task_id),
                        "evaluation": evaluation.__dict__,
                        "warnings": warnings,
                    },
                )
                return
            if path.startswith("/api/tasks/") and path.endswith("/evaluate"):
                task_id = path.split("/")[3]
                evaluation = self.store.evaluate_task(task_id, notify=bool(payload.get("notify")))
                json_response(self, evaluation.__dict__)
                return
        except TaskNotFoundError:
            self._send_not_found()
            return
        except RequestTooLargeError as exc:
            json_response(self, {"error": str(exc)}, status=HTTPStatus.REQUEST_ENTITY_TOO_LARGE)
            return
        except ValidationError as exc:
            json_response(self, {"error": str(exc)}, status=HTTPStatus.BAD_REQUEST)
            return
        except json.JSONDecodeError as exc:
            json_response(self, {"error": f"invalid JSON: {exc.msg}"}, status=HTTPStatus.BAD_REQUEST)
            return
        except Exception as exc:  # noqa: BLE001
            json_response(self, {"error": str(exc)}, status=400)
            return
        self._send_not_found()

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A003
        if os.getenv("AGENT_TASK_MONITOR_QUIET", "false").lower() == "true":
            return
        super().log_message(format, *args)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Run the Agent Task Monitor local server.")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--db", default=str(DEFAULT_DB_PATH))
    return parser


def main() -> None:
    args = build_parser().parse_args()
    MonitorHandler.store = AgentTaskStore(args.db)
    server = ThreadingHTTPServer((args.host, args.port), MonitorHandler)
    print(f"agent-task-monitor listening on http://{args.host}:{args.port}")
    server.serve_forever()


if __name__ == "__main__":
    main()
