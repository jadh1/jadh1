"""Redraw the profile from live GitHub data.

Writes the images in assets/ and the recent commit list in README.md.
Only commits from public repositories are listed. If GitHub cannot be
read, the script exits with an error and changes nothing.
"""
import datetime as dt
import html
import json
import os
import re
import sys
import textwrap
import urllib.request

THEMES = {
    "light": dict(card="#f5f5f7", ink="#1d1d1f", soft="#6e6e73", line="#dcdce1", bar="#0071e3"),
    "dark": dict(card="#1c1c1e", ink="#f5f5f7", soft="#a1a1a6", line="#38383b", bar="#2997ff"),
}
FONT = "-apple-system,BlinkMacSystemFont,'SF Pro Display','Segoe UI',Roboto,Helvetica,Arial,sans-serif"
WIDE, NARROW = 960, 480
START, END = "<!-- commits:start -->", "<!-- commits:end -->"
SHOWN, PER_REPO = 6, 4


def query(text, token):
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": text}).encode(),
        headers={"Authorization": "bearer " + token, "User-Agent": "profile-live-stats"},
    )
    with urllib.request.urlopen(req, timeout=30) as res:
        body = json.load(res)
    if body.get("errors") or not (body.get("data") or {}).get("user"):
        raise RuntimeError("GitHub returned no data: %s" % body.get("errors"))
    return body["data"]["user"]


def fetch(login, token, today):
    who = json.dumps(login)
    me = query("{user(login:%s){id createdAt}}" % who, token)
    first, start = int(me["createdAt"][:4]), today - dt.timedelta(days=29)
    cal = "contributionCalendar{weeks{contributionDays{date contributionCount}}}"
    parts = ['recent:contributionsCollection(from:"%sT00:00:00Z",to:"%sT23:59:59Z"){%s}' % (start, today, cal)]
    for y in range(first, today.year + 1):
        parts.append('y%d:contributionsCollection(from:"%d-01-01T00:00:00Z",to:"%d-12-31T23:59:59Z")'
                     "{contributionCalendar{totalContributions}}" % (y, y, y))
    parts.append("repositories(first:20,ownerAffiliations:OWNER,privacy:PUBLIC,isFork:false,"
                 "orderBy:{field:PUSHED_AT,direction:DESC}){nodes{name url isPrivate defaultBranchRef{target{"
                 "... on Commit{history(first:%d,author:{id:%s}){nodes{message authoredDate url}}}}}}}"
                 % (PER_REPO, json.dumps(me["id"])))
    user = query("{user(login:%s){%s}}" % (who, " ".join(parts)), token)
    counts = {d["date"]: d["contributionCount"]
              for w in user["recent"]["contributionCalendar"]["weeks"] for d in w["contributionDays"]}
    daily = [(d, counts.get(d.isoformat(), 0)) for d in (start + dt.timedelta(days=i) for i in range(30))]
    years = [(y, user["y%d" % y]["contributionCalendar"]["totalContributions"])
             for y in range(first, today.year + 1)]
    commits = []
    for repo in user["repositories"]["nodes"]:
        if repo["isPrivate"] or repo["name"].lower() == login.lower() or not repo["defaultBranchRef"]:
            continue
        for c in repo["defaultBranchRef"]["target"]["history"]["nodes"]:
            commits.append((c["authoredDate"], (c["message"].strip() or "No message").splitlines()[0], c["url"], repo["name"], repo["url"]))
    commits.sort(reverse=True)
    return daily, years, commits[:SHOWN]


def nice_max(value):
    if value <= 4:
        return 4
    step = 1
    while True:
        for m in (1, 2, 5):
            if step * m * 4 >= value:
                return step * m * 4
        step *= 10


def day(d):
    return "%s %d" % (d.strftime("%b"), d.day)


def n(count, word):
    return "%s %s%s" % (format(count, ","), word, "" if count == 1 else "s")


def text(x, y, s, size, fill, anchor="start", weight=400, track=0):
    return ('<text x="%g" y="%g" font-size="%g" fill="%s" text-anchor="%s" font-weight="%d" letter-spacing="%g">%s</text>'
            % (x, y, size, fill, anchor, weight, track, html.escape(s)))


def page(w, h, title, desc, body, card=None, style=""):
    back = '<rect width="%d" height="%d" rx="24" fill="%s"/>\n' % (w, h, card) if card else ""
    return ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 %d %d" width="%d" height="%d" role="img" '
            'aria-labelledby="t d" font-family="%s">\n<title id="t">%s</title>\n<desc id="d">%s</desc>\n%s%s%s\n</svg>\n'
            % (w, h, w, h, FONT, html.escape(title), html.escape(desc), style, back, "\n".join(body)))


def hero(t, w):
    lines = ["Software architect.", "Full-stack engineer.", "Cloud systems builder."]
    c = w / 2
    if w == NARROW:
        out = [text(c, 92, "Jad Haidar", 74, t["ink"], "middle", 700, -2.2)]
        out += [text(c, 150 + 36 * i, s, 27, t["soft"], "middle", 500, -0.3) for i, s in enumerate(lines)]
        return page(w, 250, "Jad Haidar", " ".join(lines), out)
    out = [text(c, 124, "Jad Haidar", 116, t["ink"], "middle", 700, -4),
           text(c, 184, " ".join(lines), 28, t["soft"], "middle", 500, -0.4)]
    return page(w, 216, "Jad Haidar", " ".join(lines), out)


def activity(t, w, daily, today):
    small = w == NARROW
    pad, big, body, tick = (30, 60, 22, 19) if small else (44, 76, 22, 16)
    total, active = sum(c for _, c in daily), sum(1 for _, c in daily if c)
    top, base = (218, 420) if small else (214, 410)
    left, right = pad, w - pad - (58 if small else 52)
    peak = nice_max(max(c for _, c in daily))
    out = [text(pad, 92 if small else 104, format(total, ","), big, t["ink"], weight=700, track=-2.4),
           text(pad, 130 if small else 144, "contributions in the last 30 days", body, t["ink"], weight=600, track=-0.2),
           text(pad, 162 if small else 174, "Active on %s." % n(active, "day"), body - 2, t["soft"])]
    for i in (0, 2, 4):
        y = base - (base - top) * i / 4
        out.append('<line x1="%g" y1="%g" x2="%g" y2="%g" stroke="%s"/>' % (left, y, right, y, t["line"]))
        out.append(text(w - pad, y + 6, format(peak * i // 4, ","), tick, t["soft"], "end"))
    slot = (right - left) / 30
    bar = min(18, slot - 3)
    for i, (d, c) in enumerate(daily):
        x = left + slot * i + (slot - bar) / 2
        if c:
            h = max(4, (base - top) * c / peak)
            r = min(4, bar / 2)
            out.append('<path class="b" style="animation-delay:%dms" d="M%.1f %g v%.1f q0 -%g %g -%g h%.1f q%g 0 %g %g v%.1f z" fill="%s"/>'
                       % (i * 12, x, base, -(h - r), r, r, r, bar - 2 * r, r, r, r, h - r, t["bar"]))
        if (29 - i) % (14 if small else 7) == 0:
            at, anchor = (x + bar, "end") if i == 29 else (left, "start") if i < 3 else (x + bar / 2, "middle")
            out.append(text(at, base + 32, day(d), tick, t["soft"], anchor))
    style = ("<style>@media (prefers-reduced-motion:no-preference){.b{transform-origin:0 %gpx;"
             "animation:rise .7s cubic-bezier(.16,1,.3,1) backwards}@keyframes rise{from{transform:scaleY(.6)}}}</style>\n" % base)
    desc = "Updated %s, %d. " % (day(today), today.year) + "; ".join("%s: %d" % (day(d), c) for d, c in daily)
    return page(w, base + 66, "%s in the last 30 days" % n(total, "contribution"), desc, out, t["card"], style)


def yearly(t, w, years, today):
    small = w == NARROW
    pad, big, size, row = (30, 60, 22, 44) if small else (44, 76, 20, 42)
    x0, room = pad + 72, w - 2 * pad - 72 - 90
    total, peak = sum(c for _, c in years), max(1, max(c for _, c in years))
    head = "contributions since %d" % years[0][0]
    out = [text(pad, 92 if small else 104, format(total, ","), big, t["ink"], weight=700, track=-2.4),
           text(pad, 130 if small else 144, head, 22, t["ink"], weight=600, track=-0.2)]
    y = 168 if small else 184
    for year, c in years:
        out.append(text(pad, y + 17, str(year), size, t["soft"]))
        bw = max(6, room * c / peak) if c else 0
        if c:
            out.append('<path d="M%g %g h%.1f q4 0 4 4 v12 q0 4 -4 4 h-%.1f z" fill="%s"/>' % (x0, y, bw - 4, bw - 4, t["bar"]))
        out.append(text(x0 + bw + 12, y + 17, format(c, ","), size, t["ink"], weight=600))
        y += row
    desc = "; ".join("%d: %d%s" % (a, b, " so far" if a == today.year else "") for a, b in years)
    return page(w, y + 14, "%s %s" % (format(total, ","), head), desc, out, t["card"])


def safe(s):
    """Show a commit message as plain text inside Markdown."""
    return re.sub(r"([\\`*_\[\]|~#@!$])", r"\\\1", html.escape(" ".join(s.split()), quote=False))


def commit_list(commits):
    if not commits:
        return "No public commits yet."
    rows = []
    for when, message, url, repo, repo_url in commits:
        title = textwrap.shorten(message, 84, placeholder="…")
        rows.append("**[%s](%s)**<br>[%s](%s), %s"
                    % (safe(title), url, safe(repo), repo_url, day(dt.date.fromisoformat(when[:10]))))
    return "\n\n".join(rows)


def main():
    token, login = os.environ.get("GITHUB_TOKEN"), os.environ.get("PROFILE_LOGIN")
    if not token or not login:
        sys.exit("Set GITHUB_TOKEN and PROFILE_LOGIN.")
    today = dt.datetime.now(dt.timezone.utc).date()
    daily, years, commits = fetch(login, token, today)
    with open("README.md", encoding="utf-8") as f:
        readme = f.read()
    if readme.count(START) != 1 or readme.count(END) != 1:
        sys.exit("README.md needs one %s and one %s." % (START, END))
    before, after = readme.split(START)[0], readme.split(END)[1]
    files = {"README.md": before + START + "\n\n" + commit_list(commits) + "\n\n" + END + after}
    for theme, t in THEMES.items():
        for size, w in (("", WIDE), ("-phone", NARROW)):
            files["assets/hero-%s%s.svg" % (theme, size)] = hero(t, w)
            files["assets/activity-%s%s.svg" % (theme, size)] = activity(t, w, daily, today)
            files["assets/years-%s%s.svg" % (theme, size)] = yearly(t, w, years, today)
    os.makedirs("assets", exist_ok=True)
    for name, content in files.items():
        with open(name, "w", encoding="utf-8", newline="\n") as f:
            f.write(content)
    print("30 days: %d, %d: %d, commits listed: %d"
          % (sum(c for _, c in daily), today.year, years[-1][1], len(commits)))


if __name__ == "__main__":
    main()
