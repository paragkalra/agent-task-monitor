# HTTP API Examples

This file shows copy-paste examples for every local API route.

Base URL:

```text
http://127.0.0.1:8765
```

## Start a task

```bash
curl -X POST http://127.0.0.1:8765/api/tasks/start \
  -H 'Content-Type: application/json' \
  -d '{
    "task_id": "issue-123",
    "title": "Implement issue #123",
    "repo": "owner/repo",
    "ticket_ref": "#123",
    "branch": "feat/issue-123",
    "primary_agent": "claude",
    "review_agents": ["codex", "gemini"],
    "expected_skills": [
      "multi-agent-github-workflow",
      "security-review"
    ]
  }'
```

## Record a skill run

```bash
curl -X POST http://127.0.0.1:8765/api/tasks/issue-123/skills \
  -H 'Content-Type: application/json' \
  -d '{
    "skill_name": "multi-agent-github-workflow",
    "agent_name": "claude",
    "phase": "implementation",
    "status": "completed"
  }'
```

## Record a PR

```bash
curl -X POST http://127.0.0.1:8765/api/tasks/issue-123/prs \
  -H 'Content-Type: application/json' \
  -d '{
    "number": 42,
    "url": "https://github.com/owner/repo/pull/42",
    "title": "Implement issue #123 (#42)",
    "status": "open"
  }'
```

## Finish a task

```bash
curl -X POST http://127.0.0.1:8765/api/tasks/issue-123/finish \
  -H 'Content-Type: application/json' \
  -d '{
    "status": "completed"
  }'
```

## Record a structured review round

```bash
curl -X POST http://127.0.0.1:8765/api/tasks/issue-123/reviews \
  -H 'Content-Type: application/json' \
  -d '{
    "reviewer_agent": "codex",
    "round_number": 1,
    "status": "completed",
    "summary": "Initial adversarial review",
    "findings": [
      {
        "severity": "high",
        "title": "Authorization bypass in task update endpoint",
        "file": "api/tasks.py",
        "line": 84,
        "status": "open",
        "summary": "Missing ownership check before update."
      },
      {
        "severity": "medium",
        "title": "Missing regression test for invalid input",
        "file": "tests/test_tasks.py",
        "line": 12,
        "status": "open"
      }
    ]
  }'
```

## Evaluate without finishing

```bash
curl -X POST http://127.0.0.1:8765/api/tasks/issue-123/evaluate \
  -H 'Content-Type: application/json' \
  -d '{
    "notify": true
  }'
```

## List tasks

```bash
curl http://127.0.0.1:8765/api/tasks
```

## Get one task

```bash
curl http://127.0.0.1:8765/api/tasks/issue-123
```

## Expected response shape

Task objects include:

- `id`
- `title`
- `repo`
- `ticket_ref`
- `branch`
- `status`
- `primary_agent`
- `review_agents`
- `expected_skills`
- `skill_runs`
- `pull_requests`
- `review_rounds`
- `notifications`
- `evaluation`

The `evaluation` section shows:

- `expected_skills`
- `observed_skills`
- `missing_skills`
- `notified`

Each `review_rounds` item includes:

- `round_number`
- `reviewer_agent`
- `findings_count`
- `summary`
- `findings`

Each finding can include:

- `severity`
- `title`
- `file`
- `line`
- `status`
- `summary`
