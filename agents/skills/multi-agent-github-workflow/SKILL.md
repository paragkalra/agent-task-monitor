---
name: multi-agent-github-workflow
description: Standard workflow for taking a GitHub issue or raw feature request through implementation, review, merge, and deploy using any coding agent plus one or more review agents. Use when the task should leave an issue, branch, PR, review trail, and deployment trail.
metadata:
  short-description: Generic coding plus review workflow
---

# Multi-agent GitHub workflow

Use this skill when work should move from a GitHub issue or direct request to a reviewed, merged, and deployed PR. This version is intentionally agent-neutral: one agent may implement, several may review, and the same workflow should still hold.

## Outcome

Leave behind:

- a GitHub issue or equivalent ticket reference
- a fresh branch from current `main`
- a PR tied back to the issue
- at least one explicit review pass from a different agent or reviewer role
- a record of which skills were expected and which were actually run
- merge and deployment verification when the repo supports deployment

## 1. Get or create the issue

- If the user gives an issue, read it directly.
- If the user gives only a bug or feature description, create an issue first so the PR has a durable source of intent.
- Keep the issue body tight: what changed, why it matters, constraints, and acceptance notes.

## 2. Review the plan before coding when the task is non-trivial

- If the task required an implementation plan, get that plan reviewed before code is written.
- The review should challenge assumptions, architecture, sequencing, security, and testing gaps.
- Fix plan issues before implementation instead of pushing avoidable mistakes into the diff.

## 3. Branch from fresh `main`

```bash
git fetch origin
git checkout main
git pull --ff-only origin main
git checkout -b <short-descriptive-branch-name>
```

Do not build on stale `main`.

## 4. Implement

- Keep the change scoped to the issue.
- Add tests for changed behavior by default.
- If tests are skipped or partial, write a concrete reason down in the PR test plan.

## 5. Open the PR

- Push the branch and create the PR.
- Put the issue number in the PR title and body when there is an issue.
- Keep the PR body short: change summary, why, and test plan.

## 6. Run one or more adversarial reviews

The implementing agent should not be the only reviewer. Use at least one separate review pass from another agent or reviewer role. Multiple review agents are encouraged for important changes.

Every review prompt should require:

1. thorough correctness review
2. dedicated security review
3. adversarial review posture rather than benefit-of-the-doubt approval
4. explicit test-coverage verification, including whether any skipped-test justification is actually credible

When possible, post review output back to the PR so the review trail is visible in GitHub, not only in a terminal session.

## 7. Resolve review findings in a loop

- Read every finding.
- Fix it or reply with a specific reason it does not apply.
- Re-run review until there are no unresolved findings that should block merge.

## 8. Record workflow execution

For every task or PR, capture:

- ticket or issue reference
- repo and branch
- implementing agent
- review agents
- expected skills
- actual skill runs
- PR number and URL
- final status

If a monitoring service exists, report these events as they happen instead of reconstructing them afterward.

## 9. Merge

- Merge only after review is satisfied and CI is green when CI exists.
- Prefer squash unless the repo clearly follows a different convention.

## 10. Deploy and verify

- If the repo has a real deploy path, deploy after merge.
- Verify the live artifact, endpoint, or site reflects the intended change.
- If the repo has no deploy mechanism, record that deployment was not applicable instead of pretending it happened.

## Review prompt shape

Use wording equivalent to:

```text
Review this change thoroughly and adversarially. Assume it is wrong until proven otherwise. Check correctness, edge cases, codebase interactions, and include a dedicated security review. Verify whether tests cover the changed behavior. If tests are missing or partial, evaluate whether the stated justification is actually valid and flag weak reasoning as a finding.
```

## Monitoring expectation

If the environment includes a workflow dashboard or monitor, report each task start, skill run, PR creation, review pass, and task completion to it. If the expected skills for a task were not run, the monitor should alert rather than silently passing the task.
