"""Draw the profile dashboard from live GitHub data.

Writes the images in assets/ and the commit links in README.md. Only
public repositories are named. If GitHub cannot be read, the script
exits with an error and changes nothing.
"""
import datetime as dt
import html
import json
import os
import re
import sys
import textwrap
import urllib.request

LIGHT = dict(card="#f5f5f7", ink="#1d1d1f", soft="#6e6e73", line="#dcdce1", bar="#0071e3", mute="#a9cdf3")
DARK = dict(card="#1c1c1e", ink="#f5f5f7", soft="#a1a1a6", line="#38383b", bar="#2997ff", mute="#24507c")
BLACK = dict(card="#000000", ink="#f5f5f7", soft="#a1a1a6", line="#2c2c2e", bar="#2997ff", mute="#24507c")
THEMES = {"light": LIGHT, "dark": DARK}
FONT = "-apple-system,BlinkMacSystemFont,'SF Pro Display','Segoe UI',Roboto,Helvetica,Arial,sans-serif"
WIDE, PHONE, TILE = 960, 480, 480
START, END = "<!-- commits:start -->", "<!-- commits:end -->"
ZONE = dt.timezone(dt.timedelta(hours=2))
SHOWN = 5

GALLERY, GALLERY_END = "<!-- projects:start -->", "<!-- projects:end -->"

# repository: name, what it is, icon, two cover colors. A new public
# repository appears by itself with its GitHub description.
PROJECTS = {
    "dentalsystem": ("Dental system", "Runs a dental clinic: patients, scheduling, treatment plans and billing", "tooth", "#0a5fc4", "#062f6b"),
    "dentialsystemapplication": ("Dental mobile app", "Patient app for Android and iOS with an interactive tooth guide", "phone", "#0b7285", "#063b49"),
    "lms": ("LMS", "Online courses with video lessons, quizzes and an AI tutor", "cap", "#6d3bd1", "#371a78"),
    "Property-listing": ("Property listing", "Home search for buyers, with listings and leads for agents", "house", "#b4460f", "#5e2106"),
    "Copmany-Nas-server": ("Private company cloud", "Self-hosted file sharing and office editing for companies", "server", "#2b6e3f", "#11371e"),
    "Learnixy": ("Learnixy", "Professional network with an AI career agent", "network", "#a92a63", "#561030"),
}
ICONS = {
    "tooth": '<path d="M50 24C40 14 18 14 18 38C18 54 26 58 29 74C31 88 40 90 42 76C44 64 56 64 58 76C60 90 69 88 71 74C74 58 82 54 82 38C82 14 60 14 50 24Z"/>',
    "phone": '<rect x="26" y="8" width="48" height="84" rx="11"/><path d="M50 32V56M38 44H62M44 78H56"/>',
    "cap": '<path d="M50 20L94 41L50 62L6 41ZM24 50V70C34 82 66 82 76 70V50M94 41V66"/>',
    "house": '<path d="M10 48L50 14L90 48M21 40V86H79V40M41 86V60H59V86"/>',
    "server": '<rect x="12" y="14" width="76" height="31" rx="8"/><rect x="12" y="55" width="76" height="31" rx="8"/><path d="M28 29.500H29M28 70.500H29M48 29.500H72M48 70.500H72"/>',
    "network": '<circle cx="50" cy="22" r="12"/><circle cx="20" cy="76" r="12"/><circle cx="80" cy="76" r="12"/><path d="M44 33L26 65M56 33L74 65M32 76H68"/>',
    "code": '<path d="M32 28L10 50L32 72M68 28L90 50L68 72M57 18L43 82"/>',
}


# ---------- GitHub ----------

def query(text_, token):
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": text_}).encode(),
        headers={"Authorization": "bearer " + token, "User-Agent": "profile-live-stats"},
    )
    with urllib.request.urlopen(req, timeout=30) as res:
        body = json.load(res)
    if body.get("errors") or not body.get("data"):
        raise RuntimeError("GitHub returned no data: %s" % body.get("errors"))
    return body["data"]


def fetch(login, token, today):
    who = json.dumps(login)
    me = query("{user(login:%s){id createdAt}}" % who, token)["user"]
    first, since = int(me["createdAt"][:4]), today - dt.timedelta(days=29)
    cal = "{contributionCalendar{totalContributions weeks{contributionDays{date contributionCount}}}}"
    parts = ["y%d:contributionsCollection(from:\"%d-01-01T00:00:00Z\",to:\"%d-12-31T23:59:59Z\")%s" % (y, y, y, cal)
             for y in range(first, today.year + 1)]
    parts.append("repositories(first:30,ownerAffiliations:OWNER,privacy:PUBLIC,isFork:false,"
                 "orderBy:{field:PUSHED_AT,direction:DESC}){nodes{name url description isPrivate defaultBranchRef{name} "
                 "primaryLanguage{name} languages(first:20,orderBy:{field:SIZE,direction:DESC}){edges{size node{name}}}}}")
    user = query("{user(login:%s){%s}}" % (who, " ".join(parts)), token)["user"]
    years, days = [], {}
    for y in range(first, today.year + 1):
        c = user["y%d" % y]["contributionCalendar"]
        years.append((y, c["totalContributions"]))
        for w in c["weeks"]:
            for d in w["contributionDays"]:
                if d["date"][:4] == str(y):
                    days[dt.date.fromisoformat(d["date"])] = d["contributionCount"]
    public = [r for r in user["repositories"]["nodes"]
              if not r["isPrivate"] and r["name"].lower() != login.lower()]
    repos = [r for r in public if r["defaultBranchRef"]]
    start = (since - dt.timedelta(days=1)).isoformat() + "T00:00:00Z"
    commits = []
    for r in repos:
        cursor = None
        for _ in range(30):
            after = ",after:%s" % json.dumps(cursor) if cursor else ""
            page_ = query("{repository(owner:%s,name:%s){defaultBranchRef{target{... on Commit{history(first:100,"
                          "since:%s,author:{id:%s}%s){pageInfo{hasNextPage endCursor} nodes{message authoredDate url}}}}}}}"
                          % (who, json.dumps(r["name"]), json.dumps(start), json.dumps(me["id"]), after),
                          token)["repository"]["defaultBranchRef"]["target"]["history"]
            for c in page_["nodes"]:
                when = dt.datetime.fromisoformat(c["authoredDate"].replace("Z", "+00:00")).astimezone(ZONE)
                title = (c["message"].strip() or "No message").splitlines()[0]
                commits.append((when, title, c["url"], r["name"], r["url"]))
            if not page_["pageInfo"]["hasNextPage"]:
                break
            cursor = page_["pageInfo"]["endCursor"]
    commits.sort(key=lambda c: c[0], reverse=True)
    return years, days, public, commits


# ---------- Drawing ----------

def day(d):
    return "%s %d" % (d.strftime("%b"), d.day)


def num(v):
    return format(v, ",")


def nice_max(value):
    step = 1
    while True:
        for m in (4, 8, 10, 20):
            if step * m >= value:
                return step * m
        step *= 10


def text(x, y, s, size, fill, anchor="start", weight=400, track=0):
    return ('<text x="%g" y="%g" font-size="%g" fill="%s" text-anchor="%s" font-weight="%d" letter-spacing="%g">%s</text>'
            % (x, y, size, fill, anchor, weight, track, html.escape(s)))


def line(x1, y1, x2, y2, stroke):
    return '<line x1="%g" y1="%g" x2="%g" y2="%g" stroke="%s"/>' % (x1, y1, x2, y2, stroke)


def column(x, base, w, h, fill):
    r = min(5, w / 2, h)
    return ('<path d="M%.1f %g v%.1f q0 -%g %g -%g h%.1f q%g 0 %g %g v%.1f z" fill="%s"/>'
            % (x, base, -(h - r), r, r, r, w - 2 * r, r, r, r, h - r, fill))


def row_bar(x, y, w, h, fill):
    r = min(5, w)
    return ('<path d="M%g %g h%.1f q%g 0 %g %g v%g q0 %g -%g %g h-%.1f z" fill="%s"/>'
            % (x, y, w - r, r, r, r, h - 2 * r, r, r, r, w - r, fill))


def svg(w, h, title, desc, body, t, extra=""):
    return ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 %d %d" width="%d" height="%d" role="img" '
            'aria-labelledby="t d" font-family="%s">\n<title id="t">%s</title>\n<desc id="d">%s</desc>\n%s'
            '<rect width="%d" height="%d" rx="28" fill="%s"/>\n%s\n</svg>\n'
            % (w, h, w, h, FONT, html.escape(title), html.escape(desc), extra, w, h, t["card"], "\n".join(body)))


def headline(t, x, y, value, label, note=None, size=64):
    out = [text(x, y, value, size, t["ink"], weight=700, track=-size * 0.03),
           text(x, y + 34, label, 21, t["ink"], weight=600, track=-0.2)]
    if note:
        out.append(text(x, y + 62, note, 18, t["soft"]))
    return out


def hero(w, days, today):
    t, small = BLACK, w == PHONE
    begin = today - dt.timedelta(days=363)
    weeks = [sum(days.get(begin + dt.timedelta(days=7 * i + j), 0) for j in range(7)) for i in range(52)]
    total = sum(weeks)
    h, top, base = (560, 330, 500) if small else (520, 270, 460)
    peak = max(1, max(weeks))
    pts = [(w * i / 51, base - (base - top) * v / peak) for i, v in enumerate(weeks)]
    curve = "M%.1f %.1f" % pts[0]
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        m = (x0 + x1) / 2
        curve += " C%.1f %.1f %.1f %.1f %.1f %.1f" % (m, y0, m, y1, x1, y1)
    extra = ('<defs><linearGradient id="g" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="%s" stop-opacity=".5"/>'
             '<stop offset="1" stop-color="%s" stop-opacity="0"/></linearGradient>'
             '<clipPath id="c"><rect width="%d" height="%d" rx="28"/></clipPath></defs>\n'
             "<style>@media (prefers-reduced-motion:no-preference){.l{stroke-dasharray:1;"
             "animation:draw 1.6s cubic-bezier(.16,1,.3,1) backwards}@keyframes draw{from{stroke-dashoffset:1}}}</style>\n"
             % (t["bar"], t["bar"], w, h))
    lines = ["Software architect.", "Full-stack engineer.", "Cloud systems builder."]
    if small:
        out = [text(32, 104, "Jad Haidar", 74, t["ink"], weight=700, track=-2.4)]
        out += [text(34, 152 + 32 * i, s, 25, t["soft"], weight=500, track=-0.2) for i, s in enumerate(lines)]
        out.append(text(34, 280, "%s contributions in 12 months" % num(total), 22, t["ink"], weight=600))
    else:
        out = [text(48, 134, "Jad Haidar", 104, t["ink"], weight=700, track=-3.6),
               text(52, 184, " ".join(lines), 26, t["soft"], weight=500, track=-0.3),
               text(52, 236, "%s contributions in the last 12 months" % num(total), 21, t["ink"], weight=600)]
    out.append('<g clip-path="url(#c)"><path d="%s L%d %d L0 %d Z" fill="url(#g)"/>'
               '<path class="l" pathLength="1" d="%s" fill="none" stroke="%s" stroke-width="3" stroke-linejoin="round"/></g>'
               % (curve, w, h, h, curve, t["bar"]))
    seen = None
    for i in range(52):
        d = begin + dt.timedelta(days=7 * i)
        step = 3 if small else 1
        if d.month != seen and 2 <= i <= 49:
            if (d.month - 1) % step == 0:
                out.append(text(w * i / 51, h - 20, d.strftime("%b"), 18 if small else 16, t["soft"], "middle"))
            seen = d.month
    return svg(w, h, "Jad Haidar", " ".join(lines) + " %s contributions in the last 12 months." % num(total), out, t, extra)


def commit_days(t, w, commits, today):
    small = w == PHONE
    span = [today - dt.timedelta(days=29 - i) for i in range(30)]
    counts = {d: 0 for d in span}
    for c in commits:
        if c[0].date() in counts:
            counts[c[0].date()] += 1
    vals = [counts[d] for d in span]
    total, active = sum(vals), sum(1 for v in vals if v)
    pad = 32 if small else 48
    out = headline(t, pad, 98, num(total), "commits in the last 30 days",
                   "Public projects, active on %d days" % active, 68)
    top, base, right = 206, 420, w - pad - 52
    peak = nice_max(max(vals))
    for i in (0, 2, 4):
        y = base - (base - top) * i / 4
        out += [line(pad, y, right, y, t["line"]), text(w - pad, y + 6, num(peak * i // 4), 17, t["soft"], "end")]
    slot = (right - pad) / 30
    bw = min(18, slot - 3)
    for i, (d, v) in enumerate(zip(span, vals)):
        x = pad + slot * i + (slot - bw) / 2
        if v:
            out.append(column(x, base, bw, max(4, (base - top) * v / peak), t["bar"]))
        if (29 - i) % (14 if small else 7) == 0:
            at, anchor = (x + bw, "end") if i == 29 else (pad, "start") if i < 3 else (x + bw / 2, "middle")
            out.append(text(at, base + 32, day(d), 17, t["soft"], anchor))
    return svg(w, 480, "%s commits in the last 30 days" % num(total),
               "; ".join("%s: %d" % (day(d), v) for d, v in zip(span, vals)), out, t)


def months(t, days, today):
    vals = [sum(v for d, v in days.items() if d.year == today.year and d.month == m) for m in range(1, 13)]
    total, best = sum(vals), max(range(12), key=lambda i: vals[i])
    out = headline(t, 32, 88, num(total), "contributions in %d" % today.year)
    top, base, slot = 178, 336, 416 / 12
    peak = max(1, max(vals))
    out.append(line(32, base, 448, base, t["line"]))
    for i, v in enumerate(vals):
        x, h = 32 + slot * i + (slot - 22) / 2, max(4, (base - top) * v / peak) if v else 0
        if v:
            out.append(column(x, base, 22, h, t["bar"] if i == best else t["mute"]))
        if i == best and v:
            out.append(text(min(max(x + 11, 58), 422), base - h - 9, num(v), 18, t["ink"], "middle", 600))
        out.append(text(x + 11, base + 26, "JFMAMJJASOND"[i], 17, t["soft"], "middle"))
    names = [dt.date(2000, i + 1, 1).strftime("%B") for i in range(12)]
    return svg(TILE, 390, "%s contributions in %d" % (num(total), today.year),
               "; ".join("%s: %d" % p for p in zip(names, vals)), out, t)


def rows(t, value, label, items, title, x0):
    out = headline(t, 32, 88, value, label)
    peak, gap = max(1, max(v for _, v, _ in items)), 210 / len(items)
    for i, (name, v, shown) in enumerate(items):
        y = 154 + gap * i
        out.append(text(32, y + 16, name, 18, t["soft"]))
        w = max(5, (448 - x0 - 76) * v / peak) if v else 0
        if v:
            out.append(row_bar(x0, y, w, 20, t["bar"]))
        out.append(text(x0 + w + 10, y + 16, shown, 18, t["ink"], weight=600))
    return svg(TILE, 390, title, "; ".join("%s: %s" % (a, c) for a, _, c in items), out, t)


def yearly(t, years):
    total = num(sum(v for _, v in years))
    label = "contributions since %d" % years[0][0]
    return rows(t, total, label, [(str(y), v, num(v)) for y, v in years[-6:]], "%s %s" % (total, label), 92)


def weekdays(t, days, today):
    names = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
    vals = [0] * 7
    for d, v in days.items():
        if today - dt.timedelta(days=363) <= d <= today:
            vals[d.weekday()] += v
    best = names[max(range(7), key=lambda i: vals[i])]
    return rows(t, best, "busiest day in the last 12 months",
                [(n, v, num(v)) for n, v in zip(names, vals)], "%s is the busiest day" % best, 144)


def languages(t, repos):
    size = {}
    for r in repos:
        for e in r["languages"]["edges"]:
            size[e["node"]["name"]] = size.get(e["node"]["name"], 0) + e["size"]
    total = sum(size.values()) or 1
    ranked = sorted(size.items(), key=lambda p: -p[1])
    items = [(n, v / total) for n, v in ranked[:5]]
    if len(ranked) > 5:
        items.append(("Other", sum(v for _, v in ranked[5:]) / total))
    if not items:
        items = [("None yet", 0)]
    share = lambda v: "%d%%" % round(v * 100) if v >= .01 or not v else "<1%"
    return rows(t, items[0][0], "most used in public projects",
                [(n, v, share(v)) for n, v in items], "Languages in public projects", 144)


def timeline(t, w, commits):
    small = w == PHONE
    pad = 32 if small else 48
    out = [text(pad, 74, "Latest commits", 38, t["ink"], weight=700, track=-0.9)]
    y, dots, desc = 128, [], []
    for when, title, _, repo, _ in commits[:SHOWN]:
        parts = textwrap.wrap(title, 34 if small else 74) or [title]
        if len(parts) > 2 or (not small and len(parts) > 1):
            keep = 2 if small else 1
            parts = parts[:keep]
            parts[-1] = parts[-1].rstrip(" ,.:;(") + "…"
        dots.append(y - 7)
        for i, p in enumerate(parts):
            out.append(text(pad + 34, y + 27 * i, p, 21, t["ink"], weight=600, track=-0.1))
        y += 27 * len(parts) + 2
        out.append(text(pad + 34, y, "%s, %s" % (repo, day(when.date())), 18, t["soft"]))
        desc.append("%s (%s, %s)" % (title, repo, day(when.date())))
        y += 48
    if not dots:
        out.append(text(pad, y, "No public commits in the last 30 days.", 20, t["soft"]))
        y += 48
    else:
        out.insert(1, '<line x1="%g" y1="%g" x2="%g" y2="%g" stroke="%s" stroke-width="2"/>'
                   % (pad + 7, dots[0], pad + 7, dots[-1], t["line"]))
        out += ['<circle cx="%g" cy="%g" r="7" fill="%s" stroke="%s" stroke-width="3"/>' % (pad + 7, c, t["bar"], t["card"])
                for c in dots]
    return svg(w, y - 14, "Latest commits", "; ".join(desc), out, t)


def pair(w, left, right):
    """Put two tiles side by side, or one above the other on phones."""
    small, gap = w == PHONE, 18
    side = PHONE if small else (WIDE - gap) / 2
    tall = 390 * side / TILE
    spots = [(0, 0), (0, tall + gap)] if small else [(0, 0), (side + gap, 0)]
    titles, body = [], []
    for (x, y), tile in zip(spots, (left, right)):
        titles += re.findall(r"<(?:title|desc) id=.*?>(.*?)</(?:title|desc)>", tile)
        inner = re.sub(r"<title.*?</desc>\n", "", tile[tile.index("\n") + 1:tile.rindex("</svg>")], flags=re.S)
        body.append('<svg x="%g" y="%g" width="%g" height="%g" viewBox="0 0 %d 390">%s</svg>' % (x, y, side, tall, TILE, inner))
    h = tall * 2 + gap if small else tall
    return ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 %d %g" width="%d" height="%g" role="img" '
            'aria-labelledby="t" font-family="%s">\n<title id="t">%s</title>\n%s\n</svg>\n'
            % (w, h, w, h, FONT, ". ".join(titles), "\n".join(body)))


def shown(public):
    """Projects for the page, in PROJECTS order, then any new ones."""
    found, order = {r["name"]: r for r in public}, list(PROJECTS)
    out = [(found[n],) + PROJECTS[n] for n in order if n in found]
    for r in public:
        if r["name"] not in PROJECTS and r["defaultBranchRef"]:
            name = r["name"].replace("-", " ").replace("_", " ")
            out.append((r, name[:1].upper() + name[1:], r["description"] or "", "code", "#48484d", "#1d1d1f"))
    return out


def cover(repo, name, about, icon, c1, c2):
    note = (repo["primaryLanguage"] or {}).get("name", "") if repo["defaultBranchRef"] else "Coming soon"
    lines = textwrap.wrap(about, 35)
    if len(lines) > 3:
        lines = lines[:3]
        lines[-1] = lines[-1][:33].rstrip(" ,.") + "…"
    art = '<g fill="none" stroke="#fff" stroke-linecap="round" stroke-linejoin="round" %s>' + ICONS[icon] + "</g>"
    name = textwrap.shorten(name, 23, placeholder="…") if " " in name else name[:22]
    body = ['<g clip-path="url(#c)"><rect x="5" y="5" width="272" height="240" fill="url(#g)"/>',
            art % 'stroke-width="3.5" opacity=".14" transform="translate(142 -22) scale(1.7)"',
            art % 'stroke-width="6" transform="translate(25 27) scale(.56)"',
            text(25, 128, name, 21, "#ffffff", weight=700, track=-0.4)]
    body += [text(25, 153 + 19 * i, s, 14, "#ffffff") for i, s in enumerate(lines)]
    body += [text(25, 226, note, 13, "#ffffff", weight=600), "</g>"]
    return ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 282 250" width="282" height="250" role="img" '
            'aria-labelledby="t" font-family="%s">\n<title id="t">%s</title>\n<defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1">'
            '<stop offset="0" stop-color="%s"/><stop offset="1" stop-color="%s"/></linearGradient>'
            '<clipPath id="c"><rect x="5" y="5" width="272" height="240" rx="20"/></clipPath></defs>\n%s\n</svg>\n'
            % (FONT, html.escape(name), c1, c2, "\n".join(body)))


def gallery(public):
    cards = ['<a href="%s"><img src="./assets/cover-%s.svg" width="282" alt="%s"></a>'
             % (p[0]["url"], p[0]["name"].lower(), html.escape("%s. %s" % (p[1], p[2]))) for p in shown(public)]
    return '<p align="center">%s</p>' % "".join(cards)


def safe(s):
    """Show a commit message as plain text inside Markdown."""
    return re.sub(r"([\\`*_\[\]|~#@!$])", r"\\\1", html.escape(" ".join(s.split()), quote=False))


def links(commits):
    if not commits:
        return "No public commits in the last 30 days."
    return "\n".join("- [%s](%s) in [%s](%s)" % (safe(textwrap.shorten(m, 90, placeholder="…")), u, safe(r), ru)
                     for _, m, u, r, ru in commits[:SHOWN])


def draw(years, days, public, commits, today):
    files = {"assets/d-hero.svg": hero(WIDE, days, today), "assets/d-hero-phone.svg": hero(PHONE, days, today)}
    repos = [r for r in public if r["defaultBranchRef"]]
    for theme, t in THEMES.items():
        for size, w in (("", WIDE), ("-phone", PHONE)):
            files["assets/d-commits-%s%s.svg" % (theme, size)] = commit_days(t, w, commits, today)
            files["assets/d-latest-%s%s.svg" % (theme, size)] = timeline(t, w, commits)
            files["assets/d-totals-%s%s.svg" % (theme, size)] = pair(w, months(t, days, today), yearly(t, years))
            files["assets/d-habits-%s%s.svg" % (theme, size)] = pair(w, languages(t, repos), weekdays(t, days, today))
    for p in shown(public):
        files["assets/cover-%s.svg" % p[0]["name"].lower()] = cover(*p)
    return files


def main():
    token, login = os.environ.get("GITHUB_TOKEN"), os.environ.get("PROFILE_LOGIN")
    if not token or not login:
        sys.exit("Set GITHUB_TOKEN and PROFILE_LOGIN.")
    today = dt.datetime.now(ZONE).date()
    years, days, public, commits = fetch(login, token, today)
    with open("README.md", encoding="utf-8") as f:
        readme = f.read()
    for a, b, new in ((START, END, links(commits)), (GALLERY, GALLERY_END, gallery(public))):
        if readme.count(a) != 1 or readme.count(b) != 1:
            sys.exit("README.md needs one %s and one %s." % (a, b))
        readme = readme.split(a)[0] + a + "\n\n" + new + "\n\n" + b + readme.split(b)[1]
    files = draw(years, days, public, commits, today)
    files["README.md"] = readme
    os.makedirs("assets", exist_ok=True)
    for name, content in files.items():
        with open(name, "w", encoding="utf-8", newline="\n") as f:
            f.write(content)
    print("30 days: %d public commits, %d: %d contributions" % (len(commits), today.year, years[-1][1]))


if __name__ == "__main__":
    main()
