#!/usr/bin/env python3
"""List what merged in vibistic-hq on each Pacific-time day in a range.

Usage: python3 gather.py FIRST_DAY [LAST_DAY]   (YYYY-MM-DD, inclusive)

Prints, per day, every merged pull request (repo#number, title) and every
commit pushed straight to a default branch with no pull request, from the
repos that ship to visitors. Needs `gh` signed in. Read-only.
"""
import datetime
import json
import subprocess
import sys
import zoneinfo

ORG = "vibistic-hq"
PT = zoneinfo.ZoneInfo("America/Los_Angeles")
# Repos whose changes never reach a visitor on their own. vibistic-shared and
# vibistic-iex-data reach visitors only through an app's bump or deploy, so
# they are listed separately as context, not as notes.
SKIP = {"product-research", "climate-action", "property-tax-appeals", "misc-scripts-and-tools", "cerebras-hackathon-kit"}
CONTEXT_ONLY = {"vibistic-shared", "vibistic-iex-data"}
NOISE = ("Bump ", "bump ", "build(deps", "chore(deps")


def gh(*args: str) -> str:
    return subprocess.run(["gh", *args], check=True, capture_output=True, text=True).stdout


def pt_day(iso: str) -> datetime.date:
    return datetime.datetime.fromisoformat(iso.replace("Z", "+00:00")).astimezone(PT).date()


def main() -> None:
    first = datetime.date.fromisoformat(sys.argv[1])
    last = datetime.date.fromisoformat(sys.argv[2]) if len(sys.argv) > 2 else first
    # UTC window wide enough to hold every Pacific-time day in the range.
    lo, hi = first - datetime.timedelta(days=1), last + datetime.timedelta(days=1)
    days: dict[datetime.date, list[str]] = {}

    prs = json.loads(gh("search", "prs", "--owner", ORG, "--merged", "--merged-at", f"{lo}..{hi}", "--limit", "1000",
                        "--json", "repository,number,title,closedAt"))
    pr_titles: dict[str, set[str]] = {}
    for pr in prs:
        repo = pr["repository"]["name"]
        pr_titles.setdefault(repo, set()).add(pr["title"].strip())
        day = pt_day(pr["closedAt"])
        if repo in SKIP or not first <= day <= last or pr["title"].startswith(NOISE):
            continue
        tag = " (context only: reaches visitors through an app bump)" if repo in CONTEXT_ONLY else ""
        days.setdefault(day, []).append(f"PR {repo}#{pr['number']} {pr['title']}{tag}")

    repos = json.loads(gh("repo", "list", ORG, "--limit", "100", "--json", "name,defaultBranchRef,isArchived"))
    for repo in repos:
        name = repo["name"]
        if name in SKIP or repo["isArchived"] or not repo.get("defaultBranchRef"):
            continue
        branch = repo["defaultBranchRef"]["name"]
        out = gh("api", "--paginate", f"repos/{ORG}/{name}/commits?sha={branch}&since={lo}T00:00:00Z&until={hi}T23:59:59Z&per_page=100",
                 "--jq", '.[] | [.sha, .commit.committer.date, (.commit.message | split("\n")[0])] | @tsv')
        for line in out.splitlines():
            sha, date, msg = line.split("\t", 2)
            day = pt_day(date)
            # A squash merge repeats its PR's title (often plus " (#123)"): already listed.
            squash = any(msg.startswith(t) or t.startswith(msg.split(" (#")[0]) for t in pr_titles.get(name, ()))
            if not first <= day <= last or squash or msg.startswith(NOISE) or msg.startswith("Merge "):
                continue
            days.setdefault(day, []).append(f"COMMIT {name} {sha[:7]} {msg}")

    for day in sorted(days):
        print(f"== {day} {day.strftime('%A')}")
        for line in sorted(days[day]):
            print(f"  {line}")
    quiet = [str(first + datetime.timedelta(days=i)) for i in range((last - first).days + 1) if first + datetime.timedelta(days=i) not in days]
    if quiet:
        print(f"== nothing merged on: {', '.join(quiet)}")


if __name__ == "__main__":
    main()
