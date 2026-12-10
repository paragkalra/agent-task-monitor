---
name: github-issue-workflow
description: 'Standard workflow for taking a GitHub issue (or a raw feature/bug request) in any repo through to a merged, deployed PR: create the issue if missing, branch from fresh main, implement, open a PR, get Codex to review, address feedback in a loop, merge, then deploy and verify live. Claude codes, Codex reviews. Use whenever asked to work a GitHub issue, implement a feature/fix, or open/land a PR, in any repo.'
---

# GitHub issue → merged PR workflow

This is the standing workflow for any repo, originally established for vibistic-hq (vibistic-website, subject-guide, and future repos) and now the default for any GitHub-issue-driven task regardless of org. Follow it end to end unless the user says otherwise for a specific task.

## 1. Get or create the issue

- If the user points to a GitHub issue, read it with `gh issue view <number> --repo <owner>/<repo> --json title,body,comments`.
- If instead the user just describes a feature or bug directly (no issue link), **create the issue first**: `gh issue create --repo <owner>/<repo> --title "..." --body "..."`. Keep the body focused: capture the important context (what, why, any constraints) without padding it out. This is the record of intent the PR will reference.

## 2. If this went through Plan Mode, get the plan itself Codex-reviewed before implementing

For any non-trivial task that went through `EnterPlanMode`/`ExitPlanMode` (architectural decisions, multi-file changes, new infrastructure; not a one-line fix), get a Codex review of the **approved plan itself** once the user approves it, before writing any code. This is a separate pass from the PR-diff review in step 6 below; it exists to catch a wrong approach or a missed edge case in the *design* before time is spent implementing it, not just to catch bugs in the resulting diff.

Point Codex at the plan file's actual content and reasoning (not a diff: there isn't one yet), with the same brutal/adversarial/security-conscious framing as step 6's invocation, adapted to ask about the plan's architecture, stated assumptions, sequencing, and any unaddressed legal/security/scope risk. Read the specific existing files the plan builds on/around into the prompt (or tell Codex to read them) so it can check the plan's claims against real code, not just internal consistency.

If Codex finds real issues with the plan, address them (update the plan file, or explain why a finding doesn't hold) before moving to step 3: same iterate-until-clean discipline as the PR loop, just one step earlier. Skip this step only for plans trivial enough that entering Plan Mode was arguably unnecessary in the first place.

## 3. Branch from fresh main

The commands below say `main`; use the repo's real default branch (`gh repo view --json defaultBranchRef --jq .defaultBranchRef.name`), which may be `master`.

```bash
git fetch origin
git checkout main
git pull --ff-only origin main   # or rebase if local main has diverged
git checkout -b <short-descriptive-branch-name>
```

Never build on a stale or dirty main.

## 4. Implement

Make the change on the branch. Keep commits scoped to the issue, with no unrelated cleanup riding along.

**vibistic-hq apps: SEO cards in the same PR.** If the change adds, removes or changes a user-visible feature, or makes an existing claim false, run the `vibistic-seo-cards-sync` skill and update the app's SEO feature cards, Q&A and llms.txt in this same PR (with their claim tests); otherwise say in one line that the cards needed no change.

**Every change needs either test coverage or an explicit, honest justification for skipping it.** Add unit tests covering the new/changed behavior by default. Skipping tests (or leaving coverage partial) is fine, but only with a real reason, e.g. genuinely difficult to test in isolation, no test framework/tooling set up in this repo yet, or the change is too trivial to warrant one (pure copy edit, comment, a config value with no branching logic). Write the reasoning down, even one line; don't skip silently and don't rely on "it's obviously fine." Codex checks this in review and will push back on weak or missing justifications.

## 5. Open the PR

- Push the branch: `git push -u origin <branch>`.
- Create the PR **as a draft**: `gh pr create --draft --title "..." --body "..."`. In vibistic-hq repos (since 2026-11-11, to save GitHub Actions minutes) CI skips draft PRs, so the Codex fix rounds below cost no minutes.
- **The issue number must appear in both the PR title and the PR body** (e.g. title suffix `(#12)`, body line `Closes #12`).
- Keep the PR description tight: what changed and why, plus a short test plan: either point to the tests added, or state the justification for why none were added / coverage is partial (see step 4). Don't over-explain.

## 6. Get Codex review

Claude codes, Codex reviews. Codex sees only the prompt and the files it reads, so the review depth is spelled out in the prompt every time, rather than left to whatever skills or settings Codex happens to have.

Always run `codex review` with an explicit prompt requiring:
1. A **thorough** review: not just a surface pass; actually reason about correctness, edge cases, and interaction with the rest of the codebase.
2. A **dedicated security review** as part of every review, every time, not just "if it looks security-relevant." Look for things like: injection (command/SQL/XSS), secrets/credentials committed or logged, auth/authorization gaps, unsafe deserialization, SSRF, path traversal, and unvalidated external input, even on changes that look purely cosmetic, confirm there's nothing security-relevant hiding in them.
3. A **brutal** review: adversarial by default, not diplomatic. Assume the change is guilty until proven correct rather than giving it the benefit of the doubt. Surface every issue found, including minor/nitpick-level ones; don't soften findings or omit small stuff to be polite. If something could plausibly be wrong, say so, even without full certainty.
4. **Verification of test coverage and its justification.** Check whether the diff includes unit tests for the new/changed behavior. If tests are missing or coverage is partial, find Claude's stated justification (it should be in the PR description's test plan) and actually evaluate it rather than accepting it at face value:
   - "Too trivial to test" is only valid for changes with genuinely no logic: pure copy/config/comment edits, not anything with a conditional, a calculation, or an interaction with other code.
   - "Difficult to test" needs to actually be difficult (e.g. requires infra/mocking not present in the repo), not just inconvenient.
   - "No test framework" needs to be actually true for this repo at this point in time; check for one before accepting the claim.
   - If the justification is missing, weak, or doesn't hold up against the actual diff, flag it as a review finding like any other issue; don't let it pass silently just because a justification was present.

Example invocation:

```bash
codex review "Thoroughly and adversarially review the diff between main and <branch> for PR #<n> in <owner>/<repo>. Assume the change is guilty until proven correct: surface every issue you find, including minor ones, and do not soften findings to be polite. Cover correctness, edge cases, and interactions with the rest of the codebase. Always include a dedicated security review as part of this: check for injection risks, exposed secrets/credentials, auth/authorization gaps, unsafe input handling, and any other security-relevant issue, even if the change looks cosmetic. Also verify test coverage: check whether the diff includes unit tests for the new/changed behavior, and if not, find and critically evaluate the justification in the PR description; don't accept a weak or missing justification at face value; flag it as a finding if it doesn't hold up. Keep the write-up concise but do not skip the security pass or the test-coverage check."
```

Then post its findings as a PR comment via `gh pr comment <number> --body "..."`. Don't just return the output silently: it needs to land as a PR comment.

## 7. Monitor until the review lands

Poll the PR for new comments (`gh pr view <number> --comments` or `gh api repos/<owner>/<repo>/issues/<number>/comments`). Use `ScheduleWakeup` / background polling rather than tight busy-loops; reviews can take a few minutes.

## 8. Address feedback, then repeat

- Once Codex has commented, read every comment and address it (code change, or a reply explaining why not, if a comment is wrong).
- Push the fixes, then repeat steps 6 to 8 (re-review, then address) until there are no unresolved comments.

## 9. Merge

Once the review is satisfied, mark the PR ready (`gh pr ready <number>`): that starts the one CI run (vibistic-hq CI runs on pull requests only, never on push to main, and skips Markdown/docs-only changes). Once CI (if any) is green, merge the PR: `gh pr merge <number> --squash` (default to squash unless the repo's existing history shows a different convention; check `git log --merges` on main first). This step is pre-authorized by this workflow; no need to ask before merging, but do confirm all review threads are actually resolved first.

## 10. Deploy

After merging, always deploy the change if the repo has a deploy mechanism; don't stop at "merged." Sync the local default branch to the merged commit, build, and deploy using whatever mechanism the repo actually uses (check for a deploy script, CI/CD pipeline, or existing deploy history before assuming). For a Cloudflare Pages project this looks like:

```bash
git checkout main
git pull --ff-only origin main
npm run build
npx wrangler pages deploy dist --project-name <project-name> --branch main
```

Then verify the live site actually reflects the change (e.g. `curl` the deployed URL and check for the expected content) before considering the task done. This step is also pre-authorized: no need to ask before deploying, same as merging. If the repo has no build/deploy setup yet (e.g. it's still planning-docs-only, like subject-guide as of 2026-07-06), there's nothing to deploy, so skip this step rather than force it.

## 11. Update the How It Works docs (vibistic-hq)

For a vibistic-hq repo, once the change is live, run the `vibistic-docs-sync` skill: if the change is significant (a user-visible feature, a limit, provider, data source, security or architecture change, a rename), update the matching "Vibistic <Name>: How It Works" Claude Doc(s) the same day and report the link; if it is not, say so in one line. Do not report the work as done before this check.
