"""Draws assets/year.svg from the GitHub contribution calendar.
Standard library only. Run by .github/workflows/year.yml once a day."""
import datetime as dt, json, os, pathlib, sys, urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
GLYPHS = json.loads((ROOT / "scripts/glyphs.json").read_text())  # {font: {char: [advance, outline]}}, 1000 units per em
NAVY, BLUE, CRIM, CREAM, PALE = "#16224A", "#3C57A3", "#E23350", "#EFE4D0", "#B4C1E4"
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


def draw(days):
    """The year as one skyline, a step per week. The best week is red and carries its number."""
    days = [(dt.date.fromisoformat(d), n) for d, n in days]
    start = days[0][0] - dt.timedelta(days=(days[0][0].weekday() + 1) % 7)
    weeks = [0] * ((days[-1][0] - start).days // 7 + 1)
    for d, n in days:
        weeks[(d - start).days // 7] += n
    total, peak = sum(weeks), max(weeks)
    best = weeks.index(peak)
    w, h, pad, base, tall = 600, 510, 32, 446, 250
    step = (w - 2 * pad) / len(weeks)
    heights = [max(3, tall * n / max(peak, 1)) for n in weeks]
    d = f"M{pad} {base}" + "".join(f"V{base - s:.1f}H{pad + (i + 1) * step:.1f}" for i, s in enumerate(heights)) + f"V{base}Z"
    body = (f'<g class="up"><path d="{d}" fill="{BLUE}"/><rect class="best" x="{pad + best * step:.1f}" y="{base - heights[best]:.1f}" '
            f'width="{step:.1f}" height="{heights[best]:.1f}" fill="{CRIM}"/></g>')
    labels = ""
    for i in range(len(weeks)):
        d = start + dt.timedelta(days=7 * i + 6)
        if d.day <= 7 and d.month in (1, 4, 7, 10):
            labels += text(pad + i * step, base + 34, f"{d:%B}", "b", 22, PALE)
    tag = text(min(pad + best * step - 4, w - pad - 60), base - heights[best] - 14, str(peak), "t", 38, CREAM)
    head, sub = f"{total:,} contributions", f"in the last year. {peak} of them in my best week."
    title = text(pad - 1, 76, head, "t", 60, CREAM) + text(pad, 114, sub, "b", 22.5, PALE)
    css = ("@keyframes up{from{transform:scaleY(.35)}}@keyframes glow{50%{opacity:.55}}"
           ".up{transform-box:fill-box;transform-origin:bottom;animation:up 1.6s cubic-bezier(.2,.8,.2,1)}"
           ".best{animation:glow 3.2s ease-in-out infinite}"
           "@media (prefers-reduced-motion:reduce){.up,.best{animation:none}}")
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-label="{head} {sub}">'
            f"<title>{head} {sub}</title><style>{css}</style><rect width=\"{w}\" height=\"{h}\" fill=\"{NAVY}\"/>{title}{body}{tag}{labels}</svg>")


if __name__ == "__main__":
    if len(sys.argv) > 1:  # local preview from a saved list of [date, count]
        data = json.loads(pathlib.Path(sys.argv[1]).read_text())
    else:
        data = fetch(os.environ["GH_USER"], os.environ["GH_TOKEN"])
    (ROOT / "assets/year.svg").write_text(draw(data))
