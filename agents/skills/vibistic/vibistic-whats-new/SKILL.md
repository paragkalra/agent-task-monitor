---
name: vibistic-whats-new
description: 'Write the day''s release notes for vibistic.com/whats-new ("What''s New"), covering every Vibistic app in short, plain words like App Store or Google Play release notes. Run at the end of every day (optionally with a date, YYYY-MM-DD, default today in Pacific time), or with a range to backfill older days. Gathers what merged and went live across the vibistic-hq repos, writes one JSON file per day, then ships it through the usual PR, Codex review, merge and deploy.'
---

# Vibistic What's New

`vibistic.com/whats-new` (vibistic-website issue #189) shows what shipped each day across every Vibistic app. This skill adds the missing days. The format and rules live in the website repo: `docs/WHATS-NEW.md`, `src/lib/whats-new.ts` (`validateDay`, `WHATS_NEW_APPS`, `JARGON`), one file per day in `src/content/whats-new/YYYY-MM-DD.json`.

## Arguments

- none: today (Pacific time, the owner's day).
- `YYYY-MM-DD`: that day.
- `YYYY-MM-DD YYYY-MM-DD`: a range (backfill). Keep one PR to about two weeks, so the review stays readable.

Check which days already have a file (`ls src/content/whats-new/`) and skip them unless asked to redo one. Keep a note of how far the backfill has got ("covered through").

## 1. Gather

List, per Pacific-time day, every merged PR and every direct commit to the default branch in the app repos that reach visitors, for example:

```bash
gh pr list --repo vibistic-hq/<repo> --state merged --search "merged:<FIRST>..<LAST>" --json number,title,mergedAt
gh api "repos/vibistic-hq/<repo>/commits?since=<FIRST>T00:00:00Z&until=<LAST>T23:59:59Z" --jq '.[] | [.sha, .commit.message]'
# the API works in UTC: widen the window by a day, then sort each item into its Pacific-time day
```

Match direct commits to PRs by commit SHA (a PR's merge commit), not by title. Drop dependency updates (Dependabot PRs, lockfile-only changes), but not product changes whose title happens to start with "Bump". vibistic-shared and vibistic-iex-data are context only, for PRs and direct commits alike: a shared change reaches visitors on the day an app bumps to it and deploys, so write the note for that app on that day.

For every candidate, read the PR (`gh pr view N --repo vibistic-hq/<repo> --json body`) and, when the title is unclear, the diff. Decide from what a visitor sees, not from the title.

## 2. Pick what goes in

In: new features, new content people notice (a new country, subject, grade, language, topics in bulk), visible improvements, fixes a visitor could have hit, launches.

Out: tests, docs, CI, refactors, dependency updates, internal tools, reviews, anything behind a flag or not yet deployed, and changes undone the same day (list only the net result). Look for `Revert` commits and PRs in the step 1 list: a reverted change is not live (Codex caught a reverted Visa fix listed for 2026-07-31). A security fix is at most "Safer ..." in one line; never describe the hole.

Only what was live that day. If a PR merged but deployed later, use the deploy day (check the PR comments and the deploy log). Real dates only: never move a change to fill a quiet day; quiet days are simply not listed.

## 3. Write

The person reading has never seen the code. Write like Apple's or Google's store notes:

- **Title** (at most 60 characters, no full stop): the benefit, in a few words. "Print your plan", "Australia, Japan and New Zealand".
- **Text** (at most 170 characters, one or two short sentences, full stop at the end): what you can now do. Say "you". Name the condition if there is one ("with your own free key", "on wider screens").
- **kind**: `new` (something you could not do before), `better` (something you could do, now easier or nicer), `fixed` (something that was wrong).
- **app**: the app whose visitors notice it (`vibistic` for vibistic.com itself). One change that reached several apps at once (the same feature in Learn and Classroom, the visitor counter on every site) is ONE note with a list: `"app": ["learn", "classroom"]`, never a copy per app.
- At most 6 notes a day: merge similar ones ("Canada for 7 more passports: ..."). Order: the biggest news first, then new, better, fixed. Every card looks the same (no highlight, owner 2026-12-02), and only New and Fixed show a tag. A change in a shared part (the top bar, the footer) lists every app whose visitors see it, so filtering to one app still shows it.
- No technical words (the `JARGON` list is a floor, not the whole list: also avoid words like "endpoint", "dataset", "scenario", "component", "toggle state"), no em or en dashes, no exclamation-mark hype, no numbers that change by themselves unless true on that day.
- Never overclaim (the `vibistic-seo-cards-sync` lessons apply): Visa and Passport are "from official sources", never "official"; never promise what an AI will answer; Stocks never uses buy or sell advice wording.

## 4. Check and ship

In the vibistic-website repo, following `github-issue-workflow` (one issue per run, a branch from fresh main, a draft PR):

1. Write the day files.
2. Gate: `npx tsc --noEmit`, `npm test`, `npm run build` (the build refuses any bad file).
3. Look at the page: `npx astro preview stop; npx astro preview --port 4329` (the preview is a background daemon, so stop the old one first or it serves the previous build), then open `/whats-new` at desktop and phone width, light and dark.
4. Codex review (sequential, `codex exec -c model=gpt-6.1-sol --sandbox read-only`): give it the step 1 list and ask it to check every note against its PR for accuracy, overclaims, missed visitor-facing changes and plain language. Post its findings as a PR comment, fix, repeat until clean.
5. Merge (`gh pr ready`, then `gh pr merge --squash`), deploy (`npm run build && npx wrangler deploy`), and check the live page shows the new days (`curl -s https://vibistic.com/whats-new | grep <a new title>`).
6. Update the progress note ("covered through YYYY-MM-DD").

A day with nothing visitor-facing gets no file; say so in the report. Report the days added, the notes count and the PR link.
