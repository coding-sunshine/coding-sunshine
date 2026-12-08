#!/usr/bin/env python3
"""Draw assets/activity.svg from the account's contribution calendar.

Reads the last year of daily contribution counts through the GitHub GraphQL
API and writes one SVG card in the same style as the header. If the API call
fails, the existing file is left alone.
"""
import utils.session
import datetime
import json
import os
import pathlib
import sys
import urllib.request

OUT = pathlib.Path(__file__).resolve().parent.parent / "assets" / "activity.svg"
QUERY = """query($login: String!) { user(login: $login) { contributionsCollection {
  contributionCalendar { totalContributions weeks { contributionDays { date contributionCount } } } } } }"""
DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]

STYLE = """
    :root { --bg: #fbf7ef; --ink: #1c1917; --soft: #57534e; --line: #e2d9c8; --sun: #f5a524; --label: #a8500a; }
    @media (prefers-color-scheme: dark) {
      :root { --bg: #14110f; --ink: #f5f0e6; --soft: #b5ada0; --line: #2e2823; --sun: #f5a524; --label: #fbbf24; }
    }
    .sans { font-family: ui-sans-serif, -apple-system, "Segoe UI", Helvetica, Arial, sans-serif; }
    .serif { font-family: ui-serif, "New York", "Iowan Old Style", "Palatino Linotype", Georgia, serif; }
    .card { fill: var(--bg); stroke: var(--line); }
    .label { fill: var(--label); font-size: 15px; font-weight: 600; letter-spacing: 2.6px; }
    .big { fill: var(--ink); font-size: 62px; font-weight: 600; letter-spacing: -1px; }
    .unit { fill: var(--ink); font-size: 21px; font-weight: 500; }
    .facts { fill: var(--soft); font-size: 16px; }
    .note { fill: var(--soft); font-size: 13px; }
    .base { stroke: var(--line); stroke-width: 2; stroke-linecap: round; }
    .bar { fill: var(--ink); transform-box: fill-box; transform-origin: bottom; animation: wave 5s ease-in-out infinite; }
    .top { fill: var(--sun); }
    @keyframes wave { 0%, 100% { transform: scaleY(1); } 50% { transform: scaleY(0.82); } }
    @media (prefers-reduced-motion: reduce) { .bar { animation: none; } }
"""


def fetch(login, token):
    body = json.dumps({"query": QUERY, "variables": {"login": login}}).encode()
    request = urllib.request.Request(
        "https://api.github.com/graphql",
        data=body,
        headers={"Authorization": f"bearer {token}", "User-Agent": "profile-readme"},
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        data = json.load(response)
    return data["data"]["user"]["contributionsCollection"]["contributionCalendar"]


def facts(calendar):
    days = [d for w in calendar["weeks"] for d in w["contributionDays"]]
    weeks = [sum(d["contributionCount"] for d in w["contributionDays"]) for w in calendar["weeks"]]
    run = best = 0
    for day in days:
        run = run + 1 if day["contributionCount"] else 0
        best = max(best, run)
    by_weekday = [0] * 7
    for day in days:
        by_weekday[datetime.date.fromisoformat(day["date"]).weekday()] += day["contributionCount"]
    return {
        "total": calendar["totalContributions"],
        "weeks": weeks,
        "active": sum(1 for d in days if d["contributionCount"]),
        "streak": best,
        "weekday": DAYS[by_weekday.index(max(by_weekday))],
    }


def draw(f):
    weeks = f["weeks"][-53:]
    peak = max(weeks) or 1
    top = weeks.index(peak)
    left, base, tall, step, width = 596, 150, 104, 10.4, 6.6
    bars = []
    for i, value in enumerate(weeks):
        height = max(2.5, tall * value / peak)
        cls = "bar top" if i == top else "bar"
        bars.append(
            f'<rect class="{cls}" x="{left + i * step:.1f}" y="{base - height:.1f}" width="{width}" '
            f'height="{height:.1f}" rx="1.6" style="animation-delay:-{i * 0.09:.2f}s"/>'
        )
    end = left + len(weeks) * step
    desc = (
        f'{f["total"]:,} contributions in the last 12 months, on {f["active"]} days. '
        f'Longest run {f["streak"]} days in a row. Busiest day of the week: {f["weekday"]}. '
        f'A bar chart shows one bar for each week; the busiest week had {peak}.'
    )
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 200" role="img" aria-labelledby="t d">
  <title id="t">Contributions in the last 12 months</title>
  <desc id="d">{desc}</desc>
  <style>{STYLE}  </style>
  <rect class="card" x="1" y="1" width="1198" height="198" rx="18"/>
  <text class="sans label" x="64" y="52">THE LAST 12 MONTHS</text>
  <text class="serif big" x="61" y="116">{f["total"]:,}</text>
  <text class="sans unit" x="64" y="146">contributions, on {f["active"]} of 365 days</text>
  <text class="sans facts" x="64" y="172">Longest run: {f["streak"]} days in a row. Busiest on {f["weekday"]}s.</text>
  {"".join(bars)}
  <path class="base" d="M{left - 8} {base + 5}H{end + 2:.0f}"/>
  <text class="sans note" x="{left - 8}" y="{base + 27}">one bar for each week</text>
  <text class="sans note" x="{end + 2:.0f}" y="{base + 27}" text-anchor="end">busiest week: {peak:,}</text>
</svg>
"""


def main():
    login = os.environ.get("GH_USER", "coding-sunshine")
    token = os.environ.get("GITHUB_TOKEN")
    try:
        calendar = fetch(login, token)
    except Exception as error:  # keep the last good card
        print(f"activity card not updated: {error}", file=sys.stderr)
        return 0
    OUT.write_text(draw(facts(calendar)))
    print(f"wrote {OUT.name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
