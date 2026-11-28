#!/usr/bin/env python3
"""Draws animated profile stats from the GitHub API. Standard library only."""
import datetime as dt, json, os, sys, urllib.request
from xml.sax.saxutils import escape

USER = os.environ.get("PROFILE_USER", "sujith-sakthivel04")
OUT = os.path.join(os.path.dirname(__file__), "..", "assets", "generated")
QUERY = """query($u:String!){user(login:$u){
 repositories(first:100,ownerAffiliations:OWNER,isFork:false,privacy:PUBLIC){totalCount nodes{stargazerCount
  languages(first:10,orderBy:{field:SIZE,direction:DESC}){edges{size node{name color}}}}}
 contributionsCollection{totalCommitContributions
  contributionCalendar{totalContributions weeks{contributionDays{date contributionCount}}}}}}"""
MONO = "ui-monospace,SFMono-Regular,Menlo,Consolas,monospace"


def fetch():
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        json.dumps({"query": QUERY, "variables": {"u": USER}}).encode(),
        {"Authorization": "bearer " + os.environ["GITHUB_TOKEN"]})
    with urllib.request.urlopen(req, timeout=30) as r:
        data = json.load(r)
    if data.get("errors"):
        sys.exit(f"GitHub API error: {data['errors']}")
    return data["data"]["user"]


def text(x, y, s, size=20, fill="#e6f1ff", anchor="start"):
    return (f'<text x="{x}" y="{y}" font-family="{MONO}" font-size="{size}" '
            f'fill="{fill}" text-anchor="{anchor}">{escape(str(s))}</text>')


def save(name, h, body, label):
    with open(os.path.join(OUT, name), "w", encoding="utf-8") as f:
        f.write(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 {h}" width="1200" height="{h}" '
                f'role="img" aria-label="{escape(label)}"><rect x="1" y="1" width="1198" height="{h-2}" rx="18" '
                f'fill="#05070f" stroke="#1e293b" stroke-width="2"/>{body}</svg>')


def streaks(counts):
    best = run = 0
    for c in counts:
        run = run + 1 if c else 0
        best = max(best, run)
    tail = counts[:-1] if counts and not counts[-1] else counts  # today may still be empty
    now = 0
    for c in reversed(tail):
        if not c:
            break
        now += 1
    return now, best


def draw(user):
    os.makedirs(OUT, exist_ok=True)
    repos = user["repositories"]
    coll = user["contributionsCollection"]
    weeks = coll["contributionCalendar"]["weeks"]
    days = [d for w in weeks for d in w["contributionDays"]]
    now, best = streaks([d["contributionCount"] for d in days])
    total = coll["contributionCalendar"]["totalContributions"]

    # stats + languages
    body = ""
    cells = [("CONTRIBUTIONS", total), ("COMMITS", coll["totalCommitContributions"]),
             ("CURRENT STREAK", f"{now}d"), ("LONGEST STREAK", f"{best}d"),
             ("PUBLIC REPOS", repos["totalCount"]),
             ("STARS", sum(r["stargazerCount"] for r in repos["nodes"]))]
    for i, (label, value) in enumerate(cells):
        x, y = 40 + (i % 3) * 215, 55 + (i // 3) * 125
        body += (f'<rect x="{x}" y="{y}" width="195" height="105" rx="12" fill="#0a0f1e" stroke="#22d3ee" stroke-opacity=".5"/>'
                 + text(x + 97, y + 55, value, 38, "#22d3ee", "middle")
                 + text(x + 97, y + 86, label, 15, "#8ea3c0", "middle"))
    body += text(40, 34, "ACTIVITY // last 12 months", 17, "#8ea3c0") + text(720, 34, "LANGUAGES // public repos, by bytes", 17, "#8ea3c0")
    sizes, colors = {}, {}
    for r in repos["nodes"]:
        for e in r["languages"]["edges"]:
            n = e["node"]["name"]
            sizes[n] = sizes.get(n, 0) + e["size"]
            colors[n] = e["node"]["color"] or "#8b5cf6"
    whole = sum(sizes.values()) or 1
    for i, (n, s) in enumerate(sorted(sizes.items(), key=lambda kv: -kv[1])[:6]):
        y, w = 70 + i * 40, max(4, 240 * s / whole)
        body += (text(720, y, n, 17) + f'<rect x="880" y="{y-13}" width="240" height="12" rx="6" fill="#111827"/>'
                 f'<rect x="880" y="{y-13}" width="{w:.1f}" height="12" rx="6" fill="{colors[n]}">'
                 f'<animate attributeName="width" values="0;{w:.1f}" dur="1.6s" fill="freeze"/></rect>'
                 + text(1180, y, f"{100*s/whole:.0f}%", 16, "#8ea3c0", "end"))
    save("stats.svg", 310, body, f"{total} contributions in the last 12 months")

    # isometric contribution skyline
    peak = max([d["contributionCount"] for d in days] + [1])
    body = text(40, 44, "CONTRIBUTION SKYLINE // each tower is one day", 18, "#8ea3c0")
    cols = ["#13203a", "#155e75", "#22d3ee", "#8b5cf6", "#f472b6"]
    cells3d = [(wi, di, day) for wi, week in enumerate(weeks) for di, day in enumerate(week["contributionDays"])]
    for wi, di, day in sorted(cells3d, key=lambda t: t[0] * 4.3 + t[1] * 11):  # back to front
            c = day["contributionCount"]
            level = 0 if not c else min(4, 1 + int(3.999 * c / peak))
            x, y = 150 + wi * 17 - di * 14, 150 + wi * 4.3 + di * 11
            h = 3 + (80 * (c / peak) ** .5 if c else 0)
            top = f"M{x} {y-h}l15 4l-12 10l-15 -4Z"
            left = f"M{x-12} {y+10-h}l15 4v{h}l-15 -4Z"
            right = f"M{x+3} {y+14-h}l12 -10v{h}l-12 10Z"
            col = cols[level]
            body += f'<path d="{left}" fill="{col}"/><path d="{left}" fill="#000" opacity=".35"/>'
            body += f'<path d="{right}" fill="{col}"/><path d="{right}" fill="#000" opacity=".55"/><path d="{top}" fill="{col}">'
            if c:
                body += f'<animate attributeName="fill" values="{col};#e6f1ff;{col};{col}" keyTimes="0;.08;.18;1" dur="5s" begin="{wi*.06:.2f}s" repeatCount="indefinite"/>'
            body += "</path>"
    save("skyline.svg", 520, body, "Isometric chart of daily contributions")


if __name__ == "__main__":
    draw(fetch())
