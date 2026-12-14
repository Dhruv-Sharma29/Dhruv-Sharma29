#!/usr/bin/env python3
"""Draw the contribution calendar as a night graveyard with a reaper walking it.

Every day with contributions is a grave, coloured by GitHub's contribution level.
The reaper visits the graves week by week; as it passes, a soul rises and the grave
goes to ash, then rises again before the reaper comes back on the next loop.
Pure CSS animation, so it plays inside a README <img>.

    GITHUB_TOKEN=... python3 scripts/graveyard.py --user NAME -o dist/graveyard.svg
    python3 scripts/graveyard.py --data cal.json -o out.svg   # offline, from a saved query
    python3 scripts/graveyard.py --check                      # self-test
"""
import argparse, json, math, os, sys, urllib.request
import xml.etree.ElementTree as ET

QUERY = """query($u:String!){user(login:$u){contributionsCollection{contributionCalendar{
totalContributions weeks{contributionDays{date weekday contributionCount contributionLevel}}}}}}"""

LEVELS = {"FIRST_QUARTILE": 1, "SECOND_QUARTILE": 2, "THIRD_QUARTILE": 3, "FOURTH_QUARTILE": 4}
GRAVE = ["", "#4a1019", "#7a1426", "#b3122e", "#e0334f"]  # by level
ASH, FLASH, SOIL = "#2b2427", "#ff8a9a", "#17131a"

CELL, GAP = 11, 4
STEP = CELL + GAP
LEFT, TOP = 22, 58          # grid origin inside the scene
SPEED = 80                   # px per second for the reaper


def fetch(user, token):
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": QUERY, "variables": {"u": user}}).encode(),
        headers={"Authorization": f"bearer {token}", "User-Agent": "graveyard-svg"},
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        body = json.load(r)
    if "errors" in body:
        sys.exit(f"GitHub API error: {body['errors']}")
    return body


def calendar(body):
    cal = body["data"]["user"]["contributionsCollection"]["contributionCalendar"]
    cells = []  # (week, weekday, level)
    for w, week in enumerate(cal["weeks"]):
        for d in week["contributionDays"]:
            cells.append((w, d["weekday"], LEVELS.get(d["contributionLevel"], 0)))
    return cal["totalContributions"], len(cal["weeks"]), cells


def centre(w, d):
    return LEFT + w * STEP + CELL / 2, TOP + d * STEP + CELL / 2


def route(cells):
    """Graves in visiting order: week by week, zig-zagging down then up the days."""
    graves = [c for c in cells if c[2]]
    return sorted(graves, key=lambda c: (c[0], c[1] if c[0] % 2 == 0 else -c[1]))


def timings(path):
    """Seconds at which the reaper reaches each grave, and the loop length."""
    t, out = 1.0, []           # 1 s walk-in from the left edge
    prev = (LEFT - 20, TOP + 3 * STEP + CELL / 2)
    for w, d, _ in path:
        x, y = centre(w, d)
        t += math.dist(prev, (x, y)) / SPEED
        out.append(t)
        prev = (x, y)
    return out, t + 2.5        # pause before the loop restarts


def build(total, weeks, cells):
    path = route(cells)
    times, loop = timings(path) if path else ([], 6.0)
    width = LEFT * 2 + weeks * STEP - GAP
    height = TOP + 7 * STEP + 34
    pct = lambda s: f"{100 * s / loop:.3f}%"

    css = [f"""
.g{{animation:reap {loop:.2f}s linear infinite}}
.soul{{opacity:0;animation:rise {loop:.2f}s linear infinite}}
.star{{animation:tw 3s ease-in-out infinite}}
.glow{{animation:fl 0.9s ease-in-out infinite alternate}}
.bat{{animation:fly 14s linear infinite}}
.wing{{transform-box:fill-box;transform-origin:center;animation:flap .35s ease-in-out infinite alternate}}
@keyframes tw{{0%,100%{{opacity:.25}}50%{{opacity:.9}}}}
@keyframes fl{{from{{opacity:.35}}to{{opacity:.6}}}}
@keyframes flap{{from{{transform:scaleY(1)}}to{{transform:scaleY(-.6)}}}}
@keyframes fly{{from{{transform:translate(-60px,0)}}to{{transform:translate({width + 60}px,-14px)}}}}
@keyframes rise{{0%{{opacity:.95;transform:translateY(0)}}{100 * 2.5 / loop:.2f}%{{opacity:0;transform:translateY(-30px)}}100%{{opacity:0}}}}
.fog{{animation:drift 38s ease-in-out infinite alternate}}
.flame{{transform-box:fill-box;transform-origin:50% 100%;animation:flick .6s ease-in-out infinite alternate}}
@keyframes drift{{from{{transform:translateX(-70px)}}to{{transform:translateX(70px)}}}}
@keyframes flick{{from{{transform:scale(1,1);opacity:.85}}to{{transform:scale(.8,1.25);opacity:1}}}}"""]
    # Graves share one keyframe per level: flash, ash, then rise again before the next pass.
    for lv in range(1, 5):
        css.append(f".l{lv}{{fill:{GRAVE[lv]};animation-name:reap{lv}}}"
                   f"@keyframes reap{lv}{{0%{{fill:{FLASH}}}1.5%,80%{{fill:{ASH}}}90%,100%{{fill:{GRAVE[lv]}}}}}")

    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}" '
           f'role="img" aria-label="Contribution graph as a graveyard: {total} contributions this year">',
           "<defs>",
           '<linearGradient id="sky" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#140a10"/>'
           '<stop offset="1" stop-color="#07060a"/></linearGradient>',
           '<radialGradient id="moon" cx=".4" cy=".4"><stop offset="0" stop-color="#f3e6d8"/>'
           '<stop offset="1" stop-color="#c9a99a"/></radialGradient>',
           '<radialGradient id="lamp"><stop offset="0" stop-color="#ff3b52" stop-opacity=".9"/>'
           '<stop offset="1" stop-color="#ff3b52" stop-opacity="0"/></radialGradient>',
           '<filter id="blur" x="-20%" y="-50%" width="140%" height="200%"><feGaussianBlur stdDeviation="6"/></filter>',
           "</defs>",
           f"<style>{''.join(css)}</style>",
           f'<rect width="{width}" height="{height}" rx="10" fill="url(#sky)"/>']

    # Sky: moon, stars, bats.
    out.append(f'<circle cx="{width - 52}" cy="28" r="16" fill="url(#moon)"/>'
               f'<circle cx="{width - 45}" cy="24" r="14" fill="#140a10" opacity=".55"/>')
    for i, (sx, sy) in enumerate([(60, 14), (140, 30), (230, 12), (330, 26), (420, 10), (510, 32),
                                  (600, 16), (690, 34), (760, 12)]):
        if sx < width - 80:
            out.append(f'<circle class="star" cx="{sx}" cy="{sy}" r="1" fill="#e8dcc4" '
                       f'style="animation-delay:{i * 0.37:.2f}s"/>')
    for i, (y, delay) in enumerate([(26, 0), (40, 6), (18, 10)]):
        out.append(f'<g class="bat" style="animation-delay:-{delay}s"><g transform="translate(0,{y})">'
                   '<path class="wing" d="M0 0 Q-5 -4 -10 0 Q-6 -1 -4 2 Z M0 0 Q5 -4 10 0 Q6 -1 4 2 Z" fill="#4a3a40"/>'
                   '<circle r="1.6" fill="#4a3a40"/></g></g>')

    # Ground line and the graveyard grid.
    gy = TOP + 7 * STEP + 6
    out.append(f'<path d="M0 {gy} Q{width / 4} {gy - 5} {width / 2} {gy} T{width} {gy} V{height} H0 Z" '
               f'fill="#0d0a0e"/>')
    when = {(w, d): t for (w, d, _), t in zip(path, times)}
    for w, d, lv in cells:
        x, y = LEFT + w * STEP, TOP + d * STEP
        if not lv:
            out.append(f'<rect x="{x + 2}" y="{y + 7}" width="{CELL - 4}" height="3" rx="1.5" fill="{SOIL}"/>')
            continue
        t = when[(w, d)]
        # Tombstone: rounded top, flat base.
        out.append(f'<path class="g l{lv}" style="animation-delay:{t:.2f}s" '
                   f'd="M{x + 1} {y + CELL} V{y + 4} Q{x + 1} {y} {x + CELL / 2} {y} Q{x + CELL - 1} {y} '
                   f'{x + CELL - 1} {y + 4} V{y + CELL} Z"/>')
        out.append(f'<circle class="soul" style="animation-delay:{t:.2f}s" cx="{x + CELL / 2}" cy="{y + 2}" '
                   f'r="2.4" fill="#f3e6d8"/>')
        if lv >= 3:
            cx = x + CELL / 2
            out.append(f'<circle cx="{cx}" cy="{y - 4}" r="5" fill="#ff8a3d" opacity=".18"/>'
                       f'<rect x="{cx - 0.9}" y="{y - 3}" width="1.8" height="3.2" fill="#e8dcc4"/>'
                       f'<ellipse class="flame" style="animation-delay:-{(w * 7 + d) % 6 / 10:.1f}s" '
                       f'cx="{cx}" cy="{y - 4.6}" rx="1.1" ry="2" fill="#ffb347"/>')

    fy = TOP + 5 * STEP
    for i, (fx, rx, op) in enumerate([(width * .2, 160, .10), (width * .55, 200, .08), (width * .85, 150, .10)]):
        out.append(f'<ellipse class="fog" style="animation-delay:-{i * 11}s" cx="{fx:.0f}" cy="{fy + i % 2 * 12}" '
                   f'rx="{rx}" ry="14" fill="#cbb9c0" opacity="{op}" filter="url(#blur)"/>')

    # The reaper: one keyframe per grave so it walks the route at constant speed.
    if path:
        start = (LEFT - 20, TOP + 3 * STEP + CELL / 2)
        frames = [f"0%{{transform:translate({start[0]}px,{start[1]}px)}}"]
        frames += [f"{pct(t)}{{transform:translate({centre(w, d)[0]:.1f}px,{centre(w, d)[1]:.1f}px)}}"
                   for (w, d, _), t in zip(path, times)]
        last = centre(*path[-1][:2])
        frames.append(f"100%{{transform:translate({last[0]:.1f}px,{last[1]:.1f}px)}}")
        out.append(f"<style>.reaper{{animation:walk {loop:.2f}s linear infinite}}"
                   f"@keyframes walk{{{''.join(frames)}}}</style>")
        out.append('<g class="reaper"><circle class="glow" r="30" fill="url(#lamp)"/>'
                   '<g transform="translate(0,-9) scale(1.4)">'
                   '<path d="M8 -13 V11" stroke="#7d7378" stroke-width="1.3"/>'
                   '<path d="M8 -13 Q-3 -16 -7 -8 Q0 -12 8 -10 Z" fill="#cfc6c9"/>'
                   '<path d="M0 -11 C-5 -11 -6 -6 -6 -2 L-8 11 L8 11 L6 -2 C6 -6 5 -11 0 -11 Z" '
                   'fill="#0a0709" stroke="#7a1426" stroke-width=".7"/>'
                   '<ellipse cy="-4.5" rx="2.6" ry="3.2" fill="#000"/>'
                   '<circle cx="-1" cy="-5" r=".7" fill="#ff3b52"/><circle cx="1" cy="-5" r=".7" fill="#ff3b52"/>'
                   "</g></g>")

    out.append(f'<text x="{LEFT}" y="{height - 10}" fill="#9e8f94" font-family="Georgia,serif" font-size="11" '
               f'font-style="italic">{total} souls gathered this year</text>')
    out.append("</svg>")
    return "\n".join(out)


def check():
    # Two graves in week 0 (walked downward), two in week 1 (walked upward).
    cells = [(0, 1, 1), (0, 5, 3), (1, 2, 2), (1, 6, 4), (1, 0, 0)]
    path = route(cells)
    assert [(w, d) for w, d, _ in path] == [(0, 1), (0, 5), (1, 6), (1, 2)], path
    times, loop = timings(path)
    assert times == sorted(times) and loop > times[-1]
    ET.fromstring(build(10, 2, cells))     # well-formed XML
    ET.fromstring(build(0, 2, [(0, 0, 0)]))  # empty year still renders
    print("ok")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--user")
    ap.add_argument("--data", help="saved GraphQL response instead of calling the API")
    ap.add_argument("-o", "--out", default="graveyard.svg")
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    if a.check:
        return check()
    if a.data:
        body = json.load(open(a.data))
    else:
        token = os.environ.get("GITHUB_TOKEN") or sys.exit("GITHUB_TOKEN is not set")
        body = fetch(a.user or sys.exit("--user is required"), token)
    os.makedirs(os.path.dirname(a.out) or ".", exist_ok=True)
    with open(a.out, "w") as f:
        f.write(build(*calendar(body)))


if __name__ == "__main__":
    main()
