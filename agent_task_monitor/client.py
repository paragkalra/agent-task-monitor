from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
import urllib.error
import urllib.request
from typing import Any


def post_json(url: str, payload: dict[str, Any]) -> dict[str, Any]:
    request = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        try:
            payload = json.loads(body)
            message = payload.get("error") or body
        except json.JSONDecodeError:
            message = body or exc.reason
        raise SystemExit(f"agent-task-monitor request failed ({exc.code}): {message}") from None


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Report workflow events to Agent Task Monitor.")
    parser.add_argument("--base-url", default="http://127.0.0.1:8765")
    subparsers = parser.add_subparsers(dest="command", required=True)

    start = subparsers.add_parser("start")
    start.add_argument("--task-id")
    start.add_argument("--title", required=True)
    start.add_argument("--repo")
    start.add_argument("--ticket-ref")
    start.add_argument("--branch")
    start.add_argument("--primary-agent")
    start.add_argument("--review-agent", action="append", dest="review_agents", default=[])
    start.add_argument("--expected-skill", action="append", dest="expected_skills", default=[])

    skill = subparsers.add_parser("skill")
    skill.add_argument("--task-id", required=True)
    skill.add_argument("--skill-name", required=True)
    skill.add_argument("--agent-name", required=True)
    skill.add_argument("--phase")
    skill.add_argument("--status", default="completed")

    pr = subparsers.add_parser("pr")
    pr.add_argument("--task-id", required=True)
    pr.add_argument("--number", type=int)
    pr.add_argument("--url")
    pr.add_argument("--title")
    pr.add_argument("--status", default="open")

    review = subparsers.add_parser("review")
    review.add_argument("--task-id", required=True)
    review.add_argument("--reviewer-agent", required=True)
    review.add_argument("--findings-count", type=int, default=0)
    review.add_argument("--round-number", type=int)
    review.add_argument("--status", default="completed")
    review.add_argument("--summary")
    review.add_argument("--findings-file")

    finish = subparsers.add_parser("finish")
    finish.add_argument("--task-id", required=True)
    finish.add_argument("--status", default="completed")

    evaluate = subparsers.add_parser("evaluate")
    evaluate.add_argument("--task-id", required=True)
    evaluate.add_argument("--notify", action="store_true")

    return parser


def main() -> None:
    args = build_parser().parse_args()
    base_url = args.base_url.rstrip("/")

    if args.command == "start":
        payload = {
            "task_id": args.task_id,
            "title": args.title,
            "repo": args.repo,
            "ticket_ref": args.ticket_ref,
            "branch": args.branch,
            "primary_agent": args.primary_agent,
            "review_agents": args.review_agents,
            "expected_skills": args.expected_skills,
        }
        print(json.dumps(post_json(f"{base_url}/api/tasks/start", payload), indent=2))
        return

    if args.command == "skill":
        payload = {
            "skill_name": args.skill_name,
            "agent_name": args.agent_name,
            "phase": args.phase,
            "status": args.status,
        }
        print(json.dumps(post_json(f"{base_url}/api/tasks/{args.task_id}/skills", payload), indent=2))
        return

    if args.command == "pr":
        payload = {
            "number": args.number,
            "url": args.url,
            "title": args.title,
            "status": args.status,
        }
        print(json.dumps(post_json(f"{base_url}/api/tasks/{args.task_id}/prs", payload), indent=2))
        return

    if args.command == "review":
        findings = []
        if args.findings_file:
            try:
                findings = json.loads(Path(args.findings_file).read_text())
            except FileNotFoundError:
                raise SystemExit(f"--findings-file not found: {args.findings_file}") from None
            except json.JSONDecodeError as exc:
                raise SystemExit(
                    f"--findings-file is not valid JSON: {args.findings_file}: {exc.msg}"
                ) from None
            if not isinstance(findings, list):
                raise SystemExit("--findings-file must contain a JSON array") from None
        payload = {
            "reviewer_agent": args.reviewer_agent,
            "findings_count": args.findings_count,
            "round_number": args.round_number,
            "status": args.status,
            "summary": args.summary,
            "findings": findings,
        }
        print(json.dumps(post_json(f"{base_url}/api/tasks/{args.task_id}/reviews", payload), indent=2))
        return

    if args.command == "finish":
        payload = {"status": args.status}
        print(json.dumps(post_json(f"{base_url}/api/tasks/{args.task_id}/finish", payload), indent=2))
        return

    if args.command == "evaluate":
        payload = {"notify": args.notify}
        print(json.dumps(post_json(f"{base_url}/api/tasks/{args.task_id}/evaluate", payload), indent=2))
        return

    raise SystemExit(f"unknown command: {args.command}")


if __name__ == "__main__":
    try:
        main()
    except BrokenPipeError:
        sys.exit(1)
