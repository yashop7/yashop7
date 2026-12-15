"""Draws assets/year.svg and assets/year-m.svg from the GitHub contribution calendar.
Standard library only. Run by .github/workflows/year.yml once a day."""
import datetime as dt, json, os, pathlib, sys, urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
GLYPHS = json.loads((ROOT / "scripts/glyphs.json").read_text())  # {font: {char: [advance, outline]}}, 1000 units per em
NAVY, CRIM, CREAM, PALE, DIM = "#16224A", "#E23350", "#EFE4D0", "#B4C1E4", "#2C3B70"
QUERY = """query($u:String!){user(login:$u){contributionsCollection{contributionCalendar{
totalContributions weeks{contributionDays{date contributionCount}}}}}}"""


def text(x, y, s, font, size, fill):
    """Type is drawn as outlines so it never waits on a font."""
    out, cx = "", 0
    for ch in s:
        adv, d = GLYPHS[font][ch]
        if d:
            out += f'<path transform="translate({cx} 0)" d="{d}"/>'
        cx += adv
    k = size / 1000
    return f'<g fill="{fill}" transform="translate({x:.1f} {y:.1f}) scale({k:.4f} {-k:.4f})">{out}</g>'


def fetch(user, token):
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": QUERY, "variables": {"u": user}}).encode(),
        headers={"Authorization": f"Bearer {token}", "User-Agent": user})
    with urllib.request.urlopen(req, timeout=30) as r:
        cal = json.load(r)["data"]["user"]["contributionsCollection"]["contributionCalendar"]
    return [(d["date"], d["contributionCount"]) for w in cal["weeks"] for d in w["contributionDays"]]


def draw(days, mobile):
    days = [(dt.date.fromisoformat(d), n) for d, n in days]
    if mobile:
        days = days[-7 * 26:]
    start = days[0][0] - dt.timedelta(days=(days[0][0].weekday() + 1) % 7)
    weeks = (days[-1][0] - start).days // 7 + 1
    total, (peak_day, peak) = sum(n for _, n in days), max(days, key=lambda d: (d[1], d[0]))
    w, pad, top = (600, 32, 190) if mobile else (1200, 46, 168)
    step = (w - 2 * pad) / weeks
    h = round(top + 7 * step + (72 if mobile else 78))
    cols = [[] for _ in range(weeks)]
    for d, n in days:
        c, r = divmod((d - start).days, 7)
        x, y = pad + (c + .5) * step, top + (r + .5) * step
        # dot area grows with the day's count, like ink in a halftone print
        rad = step * (.12 if n == 0 else .2 + .3 * min(1, n / max(peak * .45, 1)) ** .5)
        fill = DIM if n == 0 else CRIM if d == peak_day else CREAM
        cols[c].append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{rad:.1f}" fill="{fill}"/>')
    body = "".join(f'<g class="c" style="animation-delay:{c * .07 - 9:.2f}s">{"".join(v)}</g>' for c, v in enumerate(cols))
    fs, months, last = (22 if mobile else 22), "", -9
    for c in range(weeks):
        d = start + dt.timedelta(days=7 * c)
        if d.day <= 7 and c - last > 2 and c < weeks - 1:
            months += text(pad + c * step + 2, h - 34, f"{d:%b}", "b", fs, PALE)
            last = c
    span = "six months" if mobile else "the last year"
    head = f"{total:,} contributions"
    sub = f"in {span}. Biggest day: {peak}, on {peak_day.day} {peak_day:%B}."
    title = text(pad - 1, 88, head, "t", 60 if mobile else 64, CREAM) + text(pad, 128, sub, "b", 23 if mobile else 24, PALE)
    css = (f"@keyframes wave{{0%,30%,100%{{transform:translateY(0)}}10%{{transform:translateY(-{step * .5:.1f}px)}}20%{{transform:translateY({step * .28:.1f}px)}}}}"
           ".c{animation:wave 9s ease-in-out infinite}@media (prefers-reduced-motion:reduce){.c{animation:none}}")
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-label="{head} {sub}">'
            f"<title>{head} {sub}</title><style>{css}</style><rect width=\"{w}\" height=\"{h}\" fill=\"{NAVY}\"/>{title}{body}{months}</svg>")


if __name__ == "__main__":
    if len(sys.argv) > 1:  # local preview from a saved list of [date, count]
        data = json.loads(pathlib.Path(sys.argv[1]).read_text())
    else:
        data = fetch(os.environ["GH_USER"], os.environ["GH_TOKEN"])
    for name, mobile in (("year.svg", False), ("year-m.svg", True)):
        (ROOT / "assets" / name).write_text(draw(data, mobile))
