"""Draw a "VLM grounding" animation of a GitHub contribution calendar.

A classifier scan bar sweeps across the year. Empty days flicker as red
"hallucinated" tokens and are suppressed; active days light up as grounded
tokens. A prompt and typed answer show real stats at the end.

Usage:  GITHUB_TOKEN=... python generate_vlm_grid.py <username> <out_dir>
"""
import json, os, sys, urllib.request
from datetime import date

USER = sys.argv[1] if len(sys.argv) > 1 else "fahimaislam2022"
OUT = sys.argv[2] if len(sys.argv) > 2 else "dist"

QUERY = """query($login:String!){user(login:$login){name createdAt repositories(privacy:PUBLIC,ownerAffiliations:OWNER){totalCount} contributionsCollection{
contributionCalendar{totalContributions weeks{contributionDays{date contributionCount}}}}}}"""


def fetch(user):
    if os.environ.get("DEMO"):
        import random
        random.seed(1)
        weeks = [[{"date": "2026-01-01", "contributionCount": random.choice([0, 0, 0, 1, 3, 6, 12])}
                  for _ in range(7)] for _ in range(53)]
        return sum(d["contributionCount"] for w in weeks for d in w), weeks, {"name": "Fahima Islam", "createdAt": "2023-06-01T00:00:00Z", "repos": 33}
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": QUERY, "variables": {"login": user}}).encode(),
        headers={"Authorization": f"bearer {os.environ['GITHUB_TOKEN']}", "Content-Type": "application/json"})
    u = json.load(urllib.request.urlopen(req))["data"]["user"]
    cal = u["contributionsCollection"]["contributionCalendar"]
    meta = {"name": (u["name"].title() if u["name"] and u["name"].isupper() else u["name"]) or user, "createdAt": u["createdAt"], "repos": u["repositories"]["totalCount"]}
    return cal["totalContributions"], [w["contributionDays"] for w in cal["weeks"]], meta


def stats(weeks):
    days = [d for w in weeks for d in w]
    active = sum(1 for d in days if d["contributionCount"] > 0)
    best = max(days, key=lambda d: d["contributionCount"])
    streak = cur = 0
    for d in days:
        cur = cur + 1 if d["contributionCount"] > 0 else 0
        streak = max(streak, cur)
    return active, len(days) - active, best, streak


def level(n, mx):
    if n == 0:
        return 0
    q = n / mx
    return 1 if q <= .25 else 2 if q <= .5 else 3 if q <= .75 else 4


def build(total, weeks, dark=True):
    C = dict(bg="#0d1117", fg="#e6edf3", dim="#7d8590", empty="#161b22", hall="#ff4d4d",
             bar="#58a6ff", lv=["#161b22", "#5c1f3d", "#9b2c66", "#d63d8f", "#ff69b4"]) if dark else \
        dict(bg="#ffffff", fg="#1f2328", dim="#59636e", empty="#ebedf0", hall="#e5534b",
             bar="#0969da", lv=["#ebedf0", "#ffc1dd", "#ff8cc1", "#f0529c", "#c2185b"])
    active, empty, best, streak = stats(weeks)
    mx = max((d["contributionCount"] for w in weeks for d in w), default=1) or 1
    cell, gap, x0, y0 = 11, 3, 20, 62
    W = x0 * 2 + len(weeks) * (cell + gap)
    H = 230
    sweep, hold = 7.0, 5.0
    T = sweep + hold
    css = [f"""
text{{font-family:'Fira Code',ui-monospace,Consolas,monospace;fill:{C['fg']}}}
.dim{{fill:{C['dim']}}}
.bar{{animation:sweep {T}s linear infinite}}
@keyframes sweep{{0%{{transform:translateX(0);opacity:1}}{sweep/T*100:.1f}%{{transform:translateX({W-2*x0}px);opacity:1}}{sweep/T*100+.1:.1f}%,100%{{opacity:0}}}}
.ans{{animation:type {T}s steps(60) infinite}}
@keyframes type{{0%,{sweep/T*100:.1f}%{{width:0}}{(sweep+2.2)/T*100:.1f}%,100%{{width:{W}px}}}}
.cnt{{animation:fadein {T}s infinite}}
@keyframes fadein{{0%,{sweep/T*100:.1f}%{{opacity:0}}{(sweep+.6)/T*100:.1f}%,100%{{opacity:1}}}}
"""]
    cells = []
    seen = set()
    for i, w in enumerate(weeks):
        p = i / len(weeks) * sweep / T * 100
        for jj, d in enumerate(w):
            j = jj if os.environ.get("DEMO") else (date.fromisoformat(d["date"]).weekday() + 1) % 7  # rows start Sunday
            x, y = x0 + i * (cell + gap), y0 + j * (cell + gap)
            n = d["contributionCount"]
            lv = level(n, mx)
            if lv == 0:
                k = f"h{i}"
                if k not in seen:
                    seen.add(k)
                    css.append(f"@keyframes {k}{{0%{{fill:{C['hall']};opacity:.15}}"
                               f"{max(p-1.5,0):.2f}%{{fill:{C['hall']};opacity:.55}}"
                               f"{p+.6:.2f}%,100%{{fill:{C['empty']};opacity:1}}}}"
                               f".{k}{{animation:{k} {T}s infinite}}")
                cells.append(f'<rect class="{k}" x="{x}" y="{y}" width="{cell}" height="{cell}" rx="2"><title>{d["date"]}: no tokens</title></rect>')
            else:
                k = f"g{i}_{lv}"
                if k not in seen:
                    seen.add(k)
                    css.append(f"@keyframes {k}{{0%,{p:.2f}%{{fill:{C['empty']};stroke-opacity:0}}"
                               f"{p+.5:.2f}%{{fill:#fff;stroke-opacity:1}}"
                               f"{p+1.5:.2f}%,100%{{fill:{C['lv'][lv]};stroke-opacity:0}}}}"
                               f".{k}{{stroke:{C['bar']};animation:{k} {T}s infinite}}")
                cells.append(f'<rect class="{k}" x="{x}" y="{y}" width="{cell}" height="{cell}" rx="2"><title>{d["date"]}: {n} tokens</title></rect>')
    gh = y0 + 7 * (cell + gap)
    ans = (f"{total} tokens grounded · {active} active days · longest streak {streak}d · "
           f"{empty} hallucinations suppressed ✓")
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">
<style>{''.join(css)}</style>
<rect width="100%" height="100%" rx="10" fill="{C['bg']}"/>
<text x="{x0}" y="26" font-size="14" font-weight="600">🩺 CGR-VLM · grounding {USER}'s year</text>
<text x="{x0}" y="46" font-size="11" class="dim">classifier sweep: red = hallucinated token, pink = grounded contribution</text>
{''.join(cells)}
<g class="bar"><rect x="{x0-3}" y="{y0-6}" width="3" height="{gh-y0+9}" fill="{C['bar']}" rx="1.5"/>
<rect x="{x0-12}" y="{y0-6}" width="12" height="{gh-y0+9}" fill="{C['bar']}" opacity=".15"/></g>
<text x="{x0}" y="{gh+30}" font-size="12" class="dim">&gt; prompt: Describe Fahima's contributions. Do not hallucinate.</text>
<clipPath id="c"><rect class="ans" x="0" y="{gh+38}" width="0" height="24"/></clipPath>
<text x="{x0}" y="{gh+56}" font-size="12" clip-path="url(#c)">&lt;answer&gt; {ans}</text>
<text x="{W-x0}" y="26" font-size="11" text-anchor="end" class="cnt" fill="{C['bar']}">confidence ≥ τ ✓</text>
</svg>"""


def activity(weeks, dark=True, total=0, meta=None):
    """Weekly contributions drawn as a 'tokens per week' area chart."""
    fg, dim, bg, line = ("#e6edf3", "#7d8590", "#0d1117", "#ff69b4") if dark else ("#1f2328", "#59636e", "#ffffff", "#c2185b")
    vals = [sum(d["contributionCount"] for d in w) for w in weeks]
    W, H, l, r, t, b = 840, 240, 330, 20, 50, 34
    mx = max(vals) or 1
    xs = [l + i * (W - l - r) / max(len(vals) - 1, 1) for i in range(len(vals))]
    ys = [H - b - v / mx * (H - t - b) for v in vals]
    pts = " ".join(f"{x:.1f},{y:.1f}" for x, y in zip(xs, ys))
    area = f"{l},{H-b} {pts} {xs[-1]:.1f},{H-b}"
    grid = "".join(f'<line x1="{l}" x2="{W-r}" y1="{H-b-k*(H-t-b)/4:.1f}" y2="{H-b-k*(H-t-b)/4:.1f}" stroke="{dim}" stroke-opacity=".25"/>'
                   f'<text x="{l-8}" y="{H-b-k*(H-t-b)/4+4:.1f}" font-size="10" text-anchor="end" class="dim">{round(mx*k/4)}</text>' for k in range(5))
    months, last = [], None
    for i, w in enumerate(weeks):
        m = w[0]["date"][:7]
        if m != last and not os.environ.get("DEMO"):
            months.append(f'<text x="{xs[i]:.1f}" y="{H-b+18}" font-size="10" class="dim">{date.fromisoformat(w[0]["date"]).strftime("%b")}</text>')
        last = m
    peak = max(range(len(vals)), key=vals.__getitem__)
    L = 3000
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">
<style>text{{font-family:'Fira Code',ui-monospace,Consolas,monospace;fill:{fg}}}.dim{{fill:{dim}}}
.ln{{stroke-dasharray:{L};stroke-dashoffset:{L};animation:draw 3s ease-out forwards}}
.ar{{opacity:0;animation:fade 1s 2.2s forwards}}
@keyframes draw{{to{{stroke-dashoffset:0}}}}@keyframes fade{{to{{opacity:.25}}}}</style>
<rect width="100%" height="100%" rx="10" fill="{bg}"/>
<text x="24" y="40" font-size="20" font-weight="700" fill="{line}" style="fill:{line}">{meta["name"]}</text>
<text x="24" y="62" font-size="11" class="dim">@{USER}</text>
<text x="24" y="104" font-size="13">🔢 {total} contributions this year</text>
<text x="24" y="132" font-size="13">📦 {meta["repos"]} public repos</text>
<text x="24" y="160" font-size="13">🗓️ on GitHub since {meta["createdAt"][:4]}</text>
<text x="24" y="188" font-size="13">🎓 AIUB, Bangladesh</text>
<line x1="300" x2="300" y1="24" y2="{H-24}" stroke="{dim}" stroke-opacity=".3"/>
<text x="{l}" y="30" font-size="13" font-weight="600">📈 Tokens generated per week</text>
<text x="{W-r}" y="30" font-size="11" text-anchor="end" class="dim">peak: {vals[peak]}/week</text>
{grid}{''.join(months)}
<polygon class="ar" points="{area}" fill="{line}"/>
<polyline class="ln" points="{pts}" fill="none" stroke="{line}" stroke-width="2.2" stroke-linejoin="round"/>
<circle cx="{xs[peak]:.1f}" cy="{ys[peak]:.1f}" r="4" fill="#f8d847" class="ar" style="animation-name:pk"/>
<style>@keyframes pk{{to{{opacity:1}}}}</style>
</svg>"""


if __name__ == "__main__":
    total, weeks, meta = fetch(USER)
    os.makedirs(OUT, exist_ok=True)
    for dark, name in [(True, "vlm-grid-dark.svg"), (False, "vlm-grid.svg")]:
        with open(os.path.join(OUT, name), "w", encoding="utf-8") as f:
            f.write(build(total, weeks, dark))
    for dark, name in [(True, "vlm-activity-dark.svg"), (False, "vlm-activity.svg")]:
        with open(os.path.join(OUT, name), "w", encoding="utf-8") as f:
            f.write(activity(weeks, dark, total, meta))
    print("wrote", OUT)
