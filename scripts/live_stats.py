"""Draw the profile charts from GitHub's own contribution counts.

Writes activity_chart.svg (last 30 days) and trophies.svg (totals by year).
If GitHub cannot be read, it exits with an error and keeps the old images.
"""
import datetime as dt
import json
import os
import sys
import urllib.request

BG, INK, MUTED, GRID, BAR = "#0f172a", "#f1f5f9", "#a3b1c6", "#26344d", "#338ced"
FONT = "-apple-system,BlinkMacSystemFont,'Segoe UI',Ubuntu,Helvetica,sans-serif"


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
    first = int(query("{user(login:%s){createdAt}}" % who, token)["createdAt"][:4])
    start = today - dt.timedelta(days=29)
    cal = "contributionCalendar{totalContributions weeks{contributionDays{date contributionCount}}}"
    parts = ['recent:contributionsCollection(from:"%sT00:00:00Z",to:"%sT23:59:59Z"){%s}' % (start, today, cal)]
    for y in range(first, today.year + 1):
        parts.append('y%d:contributionsCollection(from:"%d-01-01T00:00:00Z",to:"%d-12-31T23:59:59Z")'
                     "{contributionCalendar{totalContributions}}" % (y, y, y))
    user = query("{user(login:%s){%s}}" % (who, " ".join(parts)), token)
    counts = {d["date"]: d["contributionCount"]
              for w in user["recent"]["contributionCalendar"]["weeks"] for d in w["contributionDays"]}
    days = [(start + dt.timedelta(days=i)) for i in range(30)]
    daily = [(d, counts.get(d.isoformat(), 0)) for d in days]
    years = [(y, user["y%d" % y]["contributionCalendar"]["totalContributions"])
             for y in range(first, today.year + 1)]
    return daily, years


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


def text(x, y, s, size=14, fill=MUTED, anchor="start", weight=400):
    return ('<text x="%g" y="%g" font-size="%d" fill="%s" text-anchor="%s" font-weight="%d">%s</text>'
            % (x, y, size, fill, anchor, weight, s))


def page(w, h, title, desc, body):
    return ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 %d %d" width="%d" height="%d" role="img" '
            'aria-labelledby="t d" font-family="%s">\n<title id="t">%s</title>\n<desc id="d">%s</desc>\n'
            '<rect width="%d" height="%d" rx="12" fill="%s"/>\n%s\n</svg>\n'
            % (w, h, w, h, FONT, title, desc, w, h, BG, "\n".join(body)))


def daily_chart(daily, years, today):
    total, active = sum(c for _, c in daily), sum(1 for _, c in daily if c)
    left, right, top, base = 72, 920, 118, 300
    peak = nice_max(max(c for _, c in daily))
    title = "%s in the last 30 days" % n(total, "contribution")
    sub = "Active on %s. %s so far in %d." % (n(active, "day"), format(years[-1][1], ","), today.year)
    out = [text(32, 46, title, 24, INK, weight=600), text(32, 74, sub, 16)]
    for i in range(5):
        y = base - (base - top) * i / 4
        out.append('<line x1="%d" y1="%g" x2="%d" y2="%g" stroke="%s"/>' % (left, y, right, y, GRID))
        out.append(text(left - 12, y + 5, format(peak * i // 4, ","), anchor="end"))
    slot, bar = (right - left) / 30, 18
    best = max(range(30), key=lambda i: (daily[i][1], i))
    for i, (d, c) in enumerate(daily):
        x = left + slot * i + (slot - bar) / 2
        if c:
            h = max(3, (base - top) * c / peak)
            r = min(4, h)
            out.append('<path d="M%.1f %d v%.1f q0 -%.1f %.1f -%.1f h%.1f q%.1f 0 %.1f %.1f v%.1f z" fill="%s">'
                       "<title>%s: %s</title></path>"
                       % (x, base, -(h - r), r, r, r, bar - 2 * r, r, r, r, h - r, BAR, day(d), n(c, "contribution")))
            if i == best:
                out.append(text(x + bar / 2, base - h - 8, format(c, ","), 15, INK, "middle", 600))
        if (29 - i) % 7 == 0:
            out.append(text(x + bar / 2, base + 24, day(d), anchor="middle"))
    out.append(text(32, 356, "Counted by GitHub, private work included. Updated %s, %d (UTC)." % (day(today), today.year)))
    desc = "; ".join("%s: %d" % (day(d), c) for d, c in daily)
    return page(950, 380, title, desc, out)


def yearly_chart(years, today):
    title = "%s since %d" % (n(sum(c for _, c in years), "contribution"), years[0][0])
    out = [text(32, 46, title, 24, INK, weight=600)]
    peak, y = max(1, max(c for _, c in years)), 74
    for year, c in years:
        w = 700 * c / peak
        out.append(text(32, y + 16, str(year), 15))
        if c:
            w = max(w, 5)
            out.append('<path d="M88 %d h%.1f q4 0 4 4 v12 q0 4 -4 4 h-%.1f z" fill="%s"/>' % (y, w - 4, w - 4, BAR))
        label = format(c, ",") + (" so far" if year == today.year else "")
        out.append(text(88 + w + 10, y + 16, label, 15, INK, weight=600))
        y += 32
    return page(950, y + 20, title, "; ".join("%d: %d" % p for p in years), out)


def main():
    token = os.environ.get("GITHUB_TOKEN")
    login = os.environ.get("PROFILE_LOGIN")
    if not token or not login:
        sys.exit("Set GITHUB_TOKEN and PROFILE_LOGIN.")
    today = dt.datetime.now(dt.timezone.utc).date()
    daily, years = fetch(login, token, today)
    images = {"activity_chart.svg": daily_chart(daily, years, today), "trophies.svg": yearly_chart(years, today)}
    for name, svg in images.items():
        with open(name, "w", encoding="utf-8", newline="\n") as f:
            f.write(svg)
    print("30 days: %d, %d: %d" % (sum(c for _, c in daily), today.year, years[-1][1]))


if __name__ == "__main__":
    main()
