"""Rewrite the marker blocks in README.md from public GitHub data. Stdlib only.

Run: GITHUB_REPOSITORY_OWNER=<handle> python3 scripts/update_readme.py
Check: python3 scripts/update_readme.py --check
"""

import datetime as dt
import json
import os
import re
import sys
import urllib.request

MAX_REPOS = 5
MAX_AGE_DAYS = 365


def replace_chunk(content, marker, chunk, inline=False):
    pattern = re.compile(
        rf"<!-- {marker} starts -->.*<!-- {marker} ends -->", re.DOTALL
    )
    if not pattern.search(content):
        raise SystemExit(f"marker '{marker}' not found in README")
    if not inline:
        chunk = f"\n{chunk}\n"
    return pattern.sub(
        lambda _: f"<!-- {marker} starts -->{chunk}<!-- {marker} ends -->", content
    )


def public_repos(owner):
    # /users/{owner}/repos returns public repositories only, with or without a token,
    # so private client and organisation work can never appear here.
    request = urllib.request.Request(
        f"https://api.github.com/users/{owner}/repos?type=owner&sort=pushed&per_page=100",
        headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": "profile-readme",
        },
    )
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        request.add_header("Authorization", f"Bearer {token}")
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.load(response)


def recent_table(repos, owner, today):
    rows = []
    for repo in repos:
        pushed = dt.date.fromisoformat(repo["pushed_at"][:10])
        if (
            repo["fork"]
            or repo["archived"]
            or repo["name"] == owner
            or not repo[
                "description"
            ]  # no description, no listing: add one to show a repo
            or (today - pushed).days > MAX_AGE_DAYS
        ):
            continue
        description = repo["description"].replace("|", "\\|")
        rows.append(
            f"| [{repo['name']}]({repo['html_url']}) | {description} | {repo['language'] or ''} | {pushed} |"
        )
    if not rows:
        return "Nothing public in the last year. The private work keeps me busy."
    return "\n".join(
        [
            "| Project | What it is | Built with | Last push |",
            "| --- | --- | --- | --- |",
        ]
        + rows[:MAX_REPOS]
    )


def check():
    text = "a <!-- x starts -->old<!-- x ends --> b"
    assert (
        replace_chunk(text, "x", "new", inline=True)
        == "a <!-- x starts -->new<!-- x ends --> b"
    )
    assert (
        replace_chunk(text, "x", r"\1 back\slash", inline=True).count(r"\1 back\slash")
        == 1
    )
    today = dt.date(2026, 1, 10)
    base = {
        "fork": False,
        "archived": False,
        "language": "PHP",
        "html_url": "u",
        "pushed_at": "2026-01-01T00:00:00Z",
    }
    repos = [
        {**base, "name": "keep", "description": "a | b"},
        {**base, "name": "fork", "description": "d", "fork": True},
        {**base, "name": "blank", "description": None},
        {
            **base,
            "name": "old",
            "description": "d",
            "pushed_at": "2020-01-01T00:00:00Z",
        },
        {**base, "name": "me", "description": "d"},
    ]
    table = recent_table(repos, "me", today)
    assert "[keep](u) | a \\| b | PHP | 2026-01-01" in table
    assert not any(name in table for name in ("[fork]", "[blank]", "[old]", "[me]"))
    assert "Nothing public" in recent_table([], "me", today)
    print("ok")


if __name__ == "__main__":
    if "--check" in sys.argv:
        check()
        sys.exit()
    owner = os.environ["GITHUB_REPOSITORY_OWNER"]
    today = dt.datetime.now(dt.timezone.utc).date()
    with open("README.md", encoding="utf-8") as handle:
        readme = handle.read()
    readme = replace_chunk(
        readme, "recent", recent_table(public_repos(owner), owner, today)
    )
    readme = replace_chunk(readme, "updated", f"Last run {today}.", inline=True)
    with open("README.md", "w", encoding="utf-8") as handle:
        handle.write(readme)
