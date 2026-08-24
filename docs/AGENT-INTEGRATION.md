# Agent Integration Guide

This guide explains how coding agents, review agents, and wrapper
scripts should use `agent-task-monitor`.

## Core idea

The dashboard server is a local event sink.

Agents do not need to understand the dashboard UI. They only need to
report workflow events at the right moments.

There are two ways to report events:

- call the CLI module: `python3 -m agent_task_monitor.client ...`
- call the local HTTP API on `http://127.0.0.1:8765`

## Minimum integration contract

An agent integration is useful if it does these four things:

1. creates the task with `start`
2. reports every skill it actually runs with `skill`
3. records the PR with `pr` when one exists
4. closes the task with `finish`

## Who should call what

Coding agent wrapper:

- call `start`
- call `skill` for implementation-related skills
- optionally call `pr` when the PR opens

Review agent wrapper:

- call `skill` for review-related skills

Orchestrator or parent workflow:

- call `finish`

## Recommended task ID strategy

Use a stable task ID per workflow run. Good examples:

- `repo-123`
- `issue-123`
- `pr-42`
- `20260823-owner-repo-123`

Do not mint a new task ID for each event. Every event for the same
workflow should point at the same `task_id`.

## Expected skills vs observed skills

`expected_skills` are declared at task start.

`skill` events are the observed skill runs.

At evaluation or finish time, the server compares the two lists.

Example:

- expected: `multi-agent-github-workflow`, `security-review`
- observed: `multi-agent-github-workflow`
- result: missing `security-review`

## CLI integration examples

### Coding agent start

```bash
python3 -m agent_task_monitor.client start \
  --task-id issue-123 \
  --title "Implement issue #123" \
  --repo "owner/repo" \
  --ticket-ref "#123" \
  --branch "feat/issue-123" \
  --primary-agent claude \
  --review-agent codex \
  --expected-skill multi-agent-github-workflow \
  --expected-skill security-review
```

### Coding skill

```bash
python3 -m agent_task_monitor.client skill \
  --task-id issue-123 \
  --skill-name multi-agent-github-workflow \
  --agent-name claude \
  --phase implementation
```

### Review skill

```bash
python3 -m agent_task_monitor.client skill \
  --task-id issue-123 \
  --skill-name security-review \
  --agent-name codex \
  --phase review
```

### Structured review round

Create a JSON array file:

```json
[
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
```

Then report the review round:

```bash
python3 -m agent_task_monitor.client review \
  --task-id issue-123 \
  --reviewer-agent codex \
  --round-number 1 \
  --summary "Initial review" \
  --findings-file findings-round-1.json
```

### PR creation

```bash
python3 -m agent_task_monitor.client pr \
  --task-id issue-123 \
  --number 42 \
  --url "https://github.com/owner/repo/pull/42" \
  --title "Implement issue #123 (#42)"
```

### Finish

```bash
python3 -m agent_task_monitor.client finish --task-id issue-123
```

## Wrapper script example

Example shell wrapper around a coding task:

```bash
#!/usr/bin/env bash
set -euo pipefail

TASK_ID="issue-123"

python3 -m agent_task_monitor.client start \
  --task-id "$TASK_ID" \
  --title "Implement issue #123" \
  --repo "owner/repo" \
  --ticket-ref "#123" \
  --primary-agent claude \
  --review-agent codex \
  --expected-skill multi-agent-github-workflow \
  --expected-skill security-review

python3 -m agent_task_monitor.client skill \
  --task-id "$TASK_ID" \
  --skill-name multi-agent-github-workflow \
  --agent-name claude \
  --phase implementation

claude "Implement issue #123 using the repo workflow."

python3 -m agent_task_monitor.client finish --task-id "$TASK_ID"
```

## Directing agents to the workflow skill

If an agent supports local skills, point it at:

- [../agents/skills/multi-agent-github-workflow/SKILL.md](../agents/skills/multi-agent-github-workflow/SKILL.md)

That skill explains the expected GitHub issue to PR workflow and the
expectation that workflow events should be reported to a monitor when
one exists.

## Failure modes to avoid

- reporting `finish` before review skills have been recorded
- reporting only a count when you actually have structured findings available
- creating a fresh `task_id` for every event
- declaring expected skills but never emitting `skill` events
- reporting only implementation and forgetting review-agent activity
- treating the dashboard as the source of truth for GitHub state instead
  of an audit trail of agent behavior

## When to use the CLI vs HTTP

Use the CLI when:

- your agent can shell out easily
- you want the simplest integration path

Use HTTP when:

- your orchestrator already speaks HTTP
- your agent runtime is not Python-oriented
- you want language-neutral integrations
