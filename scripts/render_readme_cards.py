#!/usr/bin/env python3
"""Render every README card as a self-contained animated SVG.

GitHub strips scripts and styles from README HTML but still renders SVG through
<img>, and an SVG carries its own <style> block, so the CSS keyframes below run
inside the card. Fonts are subset and embedded as base64 WOFF2 (see
assets/fonts/), because an SVG in an <img> cannot fetch Google Fonts.

    python scripts/render_readme_cards.py          # animated
    STATIC=1 python scripts/render_readme_cards.py # end frame, for screenshots
"""

from __future__ import annotations

import base64
import json
import os
import re
from collections import OrderedDict
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CARDS = ROOT / "cards"
DATA = ROOT / "data" / "contributions.json"
FONTS = ROOT / "assets" / "fonts"
STATIC = os.environ.get("STATIC") == "1"

USER = "ToTheBlankWorld"
FEATURED = 5  # project cards below

# --- palette ---------------------------------------------------------------

BG = "#0A0F0C"
PANEL = "#0D1613"
INK = "#E9F5EE"
BODY = "#A6BDB0"
DIM = "#7C9488"
FAINT = "#5A7365"
LINE = "#1B2A23"
GREEN = "#2FE08C"
GREEN_DEEP = "#123D29"
BLUE = "#6BA8FF"
AMBER = "#FFC15E"
TEAL = "#4FD8D0"
VIOLET = "#B69CFF"

# --- helpers ---------------------------------------------------------------


def esc(s: str) -> str:
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def b64(name: str) -> str:
    return base64.b64encode((FONTS / name).read_bytes()).decode()


def font_css(need=("g", "m")):
    parts = []
    if "g" in need:
        grotesk = b64("space-grotesk.woff2")
        parts.append(
            "@font-face{font-family:'Space Grotesk';font-style:normal;"
            "font-weight:300 700;font-display:block;"
            f"src:url(data:font/woff2;base64,{grotesk}) format('woff2')}}"
        )
    if "m" in need:
        mono = b64("jetbrains-mono.woff2")
        parts.append(
            "@font-face{font-family:'JetBrains Mono';font-style:normal;"
            "font-weight:100 800;font-display:block;"
            f"src:url(data:font/woff2;base64,{mono}) format('woff2')}}"
        )
    return "".join(parts)


def T(
    x,
    y,
    s,
    size=12,
    fill=INK,
    weight=None,
    ls=None,
    anchor=None,
    family="m",
    opacity=None,
    style="",
    cls="",
):
    a = [f'x="{x:g}"', f'y="{y:g}"', f'font-size="{size:g}"', f'fill="{fill}"']
    if weight:
        a.append(f'font-weight="{weight}"')
    if ls is not None:
        a.append(f'letter-spacing="{ls:g}"')
    if anchor:
        a.append(f'text-anchor="{anchor}"')
    if opacity is not None:
        a.append(f'opacity="{opacity:g}"')
    if style:
        a.append(f'style="{style}"')
    klass = ("m" if family == "m" else "g") + (f" {cls}" if cls else "")
    a.append(f'class="{klass}"')
    return f"<text {' '.join(a)}>{esc(s)}</text>"


def rect(x, y, w, h, fill, rx=0, stroke=None, sw=1, opacity=None, style="", cls=""):
    a = [
        f'x="{x:g}"',
        f'y="{y:g}"',
        f'width="{w:g}"',
        f'height="{h:g}"',
        f'fill="{fill}"',
    ]
    if rx:
        a.append(f'rx="{rx:g}"')
    if stroke:
        a.append(f'stroke="{stroke}" stroke-width="{sw:g}"')
    if opacity is not None:
        a.append(f'opacity="{opacity:g}"')
    if style:
        a.append(f'style="{style}"')
    if cls:
        a.append(f'class="{cls}"')
    return f"<rect {' '.join(a)}/>"


def anim(name, dur, delay, ease="cubic-bezier(.2,.7,.2,1)", extra=""):
    return (
        f"animation:{name} {dur:g}s {ease} both {delay:g}s;"
        f"transform-box:fill-box;{extra}"
    )


KEYFRAMES = """
@keyframes rise{from{opacity:0;transform:translateY(16px)}to{opacity:1;transform:translateY(0)}}
@keyframes fadein{from{opacity:0}to{opacity:1}}
@keyframes cell{from{opacity:0;transform:scale(.15)}to{opacity:1;transform:scale(1)}}
@keyframes bar{from{transform:scaleY(0)}to{transform:scaleY(1)}}
@keyframes swing{0%{opacity:0;transform:translateY(44px) rotate(-5deg)}55%{opacity:1;transform:translateY(-8px) rotate(1.4deg)}80%{transform:translateY(2px) rotate(-.5deg)}100%{opacity:1;transform:translateY(0) rotate(0)}}
@keyframes ring{0%{transform:scale(.5);opacity:.55}70%{opacity:.12}100%{transform:scale(2.6);opacity:0}}
@keyframes sweep{0%{transform:translateX(-300px)}34%{transform:translateX(820px)}100%{transform:translateX(820px)}}
@keyframes nudge{0%,70%,100%{transform:translateX(0)}82%{transform:translateX(5px)}92%{transform:translateX(0)}}
@keyframes pulse{0%,100%{opacity:1}50%{opacity:.3}}
@keyframes grow{from{opacity:0;transform:scale(.92)}to{opacity:1;transform:scale(1)}}
"""

STATIC_CSS = "*{animation:none!important;transition:none!important}"
REDUCED = "@media (prefers-reduced-motion:reduce){*{animation:none!important;transition:none!important}}"


def shell(w, h, body, extra_css="", title="", dots=True, need=("g", "m"), defs=""):
    grid = ""
    if dots:
        grid = (
            rect(0, 0, w, h, "url(#dots)")
            if False
            else f'<rect width="{w}" height="{h}" fill="url(#dots)" opacity=".55"/>'
        )
    css = (
        font_css(need)
        + "text{white-space:pre}"
        + ".m{font-family:'JetBrains Mono',ui-monospace,SFMono-Regular,Menlo,Consolas,monospace}"
        + ".g{font-family:'Space Grotesk',ui-sans-serif,system-ui,-apple-system,'Segoe UI',sans-serif}"
        + KEYFRAMES
        + extra_css
        + REDUCED
        + (STATIC_CSS if STATIC else "")
    )
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="{w}" height="{h}" '
        f'viewBox="0 0 {w} {h}" fill="none" role="img">'
        f"<title>{esc(title)}</title>"
        f"<style>{css}</style>"
        "<defs>"
        '<pattern id="dots" width="18" height="18" patternUnits="userSpaceOnUse">'
        '<circle cx="1" cy="1" r="1" fill="#16231C"/></pattern>'
        '<linearGradient id="shine" x1="0" y1="0" x2="1" y2="0">'
        '<stop offset="0" stop-color="#B9FFDB" stop-opacity="0"/>'
        '<stop offset=".5" stop-color="#B9FFDB" stop-opacity=".65"/>'
        '<stop offset="1" stop-color="#B9FFDB" stop-opacity="0"/>'
        "</linearGradient>"
        f"{defs}"
        "</defs>"
        f'<rect width="{w}" height="{h}" rx="16" fill="{BG}"/>'
        f"{grid}"
        f'<rect x=".5" y=".5" width="{w - 1}" height="{h - 1}" rx="15.5" stroke="{LINE}"/>'
        f"{body}</svg>\n"
    )


def corners(x, y, w, h, colour=FAINT, arm=9, op=0.75):
    p = []
    for sx, sy in ((1, 1), (-1, 1), (1, -1), (-1, -1)):
        cx = x + (0 if sx > 0 else w)
        cy = y + (0 if sy > 0 else h)
        p.append(
            f'<path d="M{cx + sx * arm:g} {cy}H{cx}V{cy + sy * arm:g}" '
            f'stroke="{colour}" stroke-width="1" opacity="{op}"/>'
        )
    return "".join(p)


def head_label(x, y, text, fill=FAINT):
    return T(x, y, text, size=9.5, fill=fill, ls=2.2, weight=400)


def sheet_label(x, y, text, fill=GREEN):
    return T(x, y, text, size=9.5, fill=fill, ls=2.2)


def chip(x, y, text, h=23, fill=DIM, size=9.5, stroke=None, dot=None):
    w = len(text) * size * 0.6 + 22
    out = rect(x, y, w, h, PANEL, rx=6, stroke=stroke or LINE)
    tx = x + 11
    if dot:
        out += f'<circle cx="{x + 12}" cy="{y + h / 2}" r="2.6" fill="{dot}"/>'
        tx = x + 22
    out += T(tx, y + h / 2 + 3.4, text, size=size, fill=fill, ls=0.5)
    return out, w


# --- data ------------------------------------------------------------------


def load_data():
    return json.loads(DATA.read_text(encoding="utf-8"))


def stats(data):
    days = data["days"]
    streak = best = 0
    for d in days:
        streak = streak + 1 if d["count"] > 0 else 0
        best = max(best, streak)
    active = sum(1 for d in days if d["count"] > 0)
    busiest = max(days, key=lambda d: (d["count"], d["date"]))
    months = OrderedDict()
    for d in days:
        key = d["date"][:7]
        months.setdefault(key, 0)
        months[key] += d["count"]
    return best, active, busiest, months


def month_label(key: str) -> str:
    names = "JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC".split()
    return names[int(key[5:7]) - 1]


def short_date(iso: str) -> str:
    names = "jan feb mar apr may jun jul aug sep oct nov dec".split()
    return f"{names[int(iso[5:7]) - 1]} {int(iso[8:10])}"


# --- cards -----------------------------------------------------------------


def hero(data):
    W, H = 880, 300
    avatar = base64.b64encode((ROOT / "assets" / "avatar.png").read_bytes()).decode()
    name = "NAREEN"
    name_x, name_y = 40, 142

    body = []
    body.append(
        T(40, 38, "[ SYS.PROFILE ]", size=9.5, fill=GREEN, ls=2.6,
          style=anim("fadein", 0.6, 0.1))
    )
    body.append(
        f'<g style="{anim("fadein", 1, 1.2)}">'
        f'<circle cx="712" cy="35" r="3.2" fill="{GREEN}" style="animation:pulse 2.6s ease-in-out 2.2s infinite"/>'
        + T(724, 38.5, "ONLINE", size=9.5, fill=DIM, ls=2.2)
        + "</g>"
    )

    body.append(
        f"<clipPath id=\"nameclip\">"
        f"<text x=\"{name_x}\" y=\"{name_y}\" class=\"g\" font-size=\"98\" "
        f"font-weight=\"700\" letter-spacing=\"-3.4\">{name}</text></clipPath>"
    )
    body.append(
        f'<g style="{anim("rise", 0.85, 0.25)}">'
        + T(name_x, name_y, name, size=98, weight=700, ls=-3.4, family="g")
        + "</g>"
    )
    body.append(
        f'<g clip-path="url(#nameclip)" style="{anim("fadein", 0.4, 1.4)}">'
        f'<rect class="sh" x="-300" y="50" width="150" height="110" fill="url(#shine)" '
        f'style="animation:sweep 7.5s ease-in-out 2s infinite"/></g>'
    )

    body.append(
        T(42, 176, "REVERSE ENGINEERING  ·  OFFENSIVE TOOLING  ·  PRODUCT ENGINEERING",
          size=10, fill=GREEN, ls=2.4, style=anim("rise", 0.8, 0.55))
    )
    body.append(
        T(42, 214, "I take binaries and portals apart to understand how they fail,",
          size=17, fill=BODY, weight=500, family="g", style=anim("rise", 0.8, 0.75))
    )
    body.append(
        T(42, 238, "then ship the tools that make that understanding useful.",
          size=17, fill=BODY, weight=500, family="g", style=anim("rise", 0.8, 0.85))
    )

    chips = [
        ("INDIA / IST", None),
        ("BTECH Y4 · CSE", None),
        ("SECURITY & SYSTEMS", None),
        ("OPEN TO COLLAB", GREEN),
    ]
    x = 40
    for i, (label, dot) in enumerate(chips):
        c, w = chip(x, 258, label, dot=dot,
                    fill=INK if dot else DIM, size=9)
        body.append(f'<g style="{anim("rise", 0.6, 1.0 + i * 0.08)}">{c}</g>')
        x += w + 8

    # portrait, brackets instead of a frame
    body.append(corners(676, 46, 150, 196, colour="#2A6B4A", arm=13, op=1))
    body.append(
        f'<g style="{anim("fadein", 1.1, 0.9)}">'
        f'<image href="data:image/png;base64,{avatar}" x="682" y="52" width="120" height="160" '
        f'preserveAspectRatio="xMidYMid slice" opacity=".92"/></g>'
    )
    body.append(T(676, 258, "AVATAR.RAW", size=8, fill=FAINT, ls=2))
    body.append(T(826, 258, "01", size=8, fill=FAINT, ls=1, anchor="end"))

    extra = ""
    return shell(W, H, "".join(body), extra, "Nareen — reverse engineer, security researcher, builder")


def heatmap(data):
    W, H = 880, 214
    days = data["days"]
    pitch, cell = 14.6, 11
    x0, y0 = 62, 66

    levels = ["#141F1A", "#12502F", "#1A874E", "#25BE72", "#45F4A0"]
    defs = "".join(
        f'<rect id="lv{i}" width="{cell}" height="{cell}" rx="2.2" fill="{c}"/>'
        for i, c in enumerate(levels)
    )
    body = []
    body.append(head_label(40, 38, "// CONTRIBUTION GRAPH"))
    body.append(
        T(840, 38, f"{data['from'][:7].replace('-', '.')}  —  {data['to'][:7].replace('-', '.')}",
          size=9, fill=FAINT, ls=1.6, anchor="end")
    )

    columns: dict[int, list[str]] = {}
    month_seen = set()
    labels = []
    for i, d in enumerate(days):
        day = date.fromisoformat(d["date"])
        col, row = i // 7, i % 7
        x, y = x0 + col * pitch, y0 + row * pitch
        lvl = min(4, max(0, d["level"]))
        columns.setdefault(col, []).append(f'<use href="#lv{lvl}" x="{x:g}" y="{y:g}"/>')
        key = d["date"][:7]
        if key not in month_seen:
            month_seen.add(key)
            if 0 < day.day <= 7 and (not labels or col - labels[-1][0] > 2):
                labels.append((col, month_label(key)))

    for col in sorted(columns):
        body.append(
            f'<g style="{anim("colin", 0.5, 0.2 + col * 0.014)}">'
            + "".join(columns[col])
            + "</g>"
        )
    for col, label in labels:
        body.append(
            T(x0 + col * pitch, 56, label, size=8.5, fill=FAINT, ls=1.4,
              style=anim("fadein", 0.5, 0.9 + col * 0.01))
        )
    for row, label in ((1, "MON"), (3, "WED"), (5, "FRI")):
        body.append(T(48, y0 + row * pitch + 9, label, size=8, fill=FAINT, ls=1, anchor="end"))

    body.append(T(62, 200, "LAST 12 MONTHS  ·  REFRESHED DAILY", size=8.5, fill=FAINT, ls=1.6))
    lx = 700
    body.append(T(lx, 203, "LESS", size=8, fill=FAINT, ls=1.2))
    for i, c in enumerate(levels):
        body.append(rect(lx + 40 + i * 15, 195, 10, 10, c, rx=2))
    body.append(T(lx + 40 + 5 * 15 + 2, 203, "MORE", size=8, fill=FAINT, ls=1.2))

    extra = (
        "@keyframes colin{from{opacity:0;transform:translateY(7px)}"
        "to{opacity:1;transform:translateY(0)}}"
    )
    return shell(
        W, H, "".join(body), extra,
        title="Contribution graph for the last twelve months",
        need=("m",), defs=defs,
    )


def activity(data):
    W, H = 880, 240
    best_streak, active, busiest, months = stats(data)

    # the last twelve complete months; the month in progress is not a fair comparison
    keys = list(months.keys())
    if int(data["to"][8:10]) < 15 and len(keys) > 1:
        keys = keys[:-1]
    keys = keys[-12:]
    vals = [months[k] for k in keys]
    peak = max(vals) if vals else 0

    body = []
    body.append(head_label(40, 38, "// ACTIVITY"))
    body.append(
        T(560, 40, str(data["total"]), size=24, weight=700, fill=GREEN,
          family="g", anchor="end", style=anim("fadein", 0.7, 0.35))
    )
    body.append(T(570, 40, "TOTAL CONTRIBUTIONS", size=9, fill=FAINT, ls=1.6))

    x0, base, maxh = 40, 182, 94
    bw, gap = 26, 17.1
    body.append(f'<path d="M{x0} {base}.5H{x0 + 12 * bw + 11 * gap:.0f}" stroke="{LINE}"/>')
    for i, (k, v) in enumerate(zip(keys, vals)):
        h = maxh * (v / peak) if peak else 0
        x = x0 + i * (bw + gap)
        colour = GREEN if v == peak and v > 0 else "#1D4B34"
        body.append(
            f'<rect x="{x:g}" y="{base - h:.1f}" width="{bw}" height="{h:.1f}" rx="3" fill="{colour}" '
            f'style="{anim("bar", 0.75, 0.3 + i * 0.05)};transform-origin:50% 100%"/>'
        )
        body.append(
            T(x + bw / 2, base + 20, month_label(k), size=8.5,
              fill=DIM if v else FAINT, ls=1.2, anchor="middle")
        )
    if peak:
        i = vals.index(peak)
        x = x0 + i * (bw + gap) + bw / 2
        body.append(
            T(x, base - maxh - 10, str(peak), size=10, fill=GREEN, ls=1,
              anchor="middle", style=anim("fadein", 0.5, 1.15))
        )

    body.append(f'<path d="M566 60V212" stroke="{LINE}"/>')
    blocks = [
        ("LONGEST STREAK", str(best_streak), "days, unbroken"),
        ("ACTIVE DAYS", str(active), "days with commits"),
        ("BUSIEST DAY", str(busiest["count"]), short_date(busiest["date"]) + ", " + busiest["date"][:4]),
    ]
    for i, (label, value, sub) in enumerate(blocks):
        y = 76 + i * 54
        body.append(T(592, y, label, size=8.5, fill=FAINT, ls=1.8))
        body.append(
            T(590, y + 30, value, size=25, weight=700, fill=INK, family="g",
              style=anim("rise", 0.6, 0.5 + i * 0.12))
        )
        body.append(T(656, y + 30, sub, size=8.5, fill=DIM, ls=0.6))

    return shell(W, H, "".join(body), title="Contributions per month, streak, active days and busiest day")


def tile(idx, number, caption, footer, accent, delay):
    W, H = 286, 168
    body = []
    body.append(T(22, 30, f"[0{idx}]", size=8.5, fill=FAINT, ls=1.6))
    body.append(
        f'<circle cx="246" cy="26" r="13" fill="none" stroke="{accent}" stroke-width="1" '
        f'style="animation:ring 2.4s ease-out {delay + 1.1:g}s infinite;transform-origin:246px 26px"/>'
    )
    body.append(f'<circle cx="252" cy="20" r="2.4" fill="{accent}"/>')
    body.append(
        T(20, 100, number, size=54, weight=700, fill=accent, family="g", ls=-1.5)
    )
    body.append(T(22, 122, caption, size=8.5, fill=BODY, ls=1.9))
    body.append(f'<path d="M22 138H264" stroke="{LINE}"/>')
    body.append(T(22, 153, footer, size=8, fill=FAINT, ls=1.2))
    body.append(
        f'<g style="{anim("nudge", 1.6, delay + 1.3, "ease-in-out", "animation-iteration-count:infinite")}">'
        + T(258, 153, "→", size=11, fill=accent, anchor="end")
        + "</g>"
    )
    swing = f'<g style="{anim("swing", 0.95, delay, "cubic-bezier(.22,1,.3,1)")}">'
    return shell(W, H, swing + "".join(body) + "</g>", title=caption.title())


def stack():
    W, H = 880, 200
    columns = [
        (40, [("SYSTEMS", "LINUX KALI BASH WIRESHARK ADB".split()),
              ("LANGUAGES", "PYTHON TYPESCRIPT JAVASCRIPT RUST C SQL".split())]),
        (460, [("FRAMEWORKS", "NEXT.JS REACT NODE.JS FASTAPI FLASK".split()),
               ("TOOLS", ["GIT", "GITHUB ACTIONS", "DOCKER", "POSTMAN", "VS CODE"])]),
    ]
    body = [head_label(40, 34, "// ARSENAL")]
    body.append(T(840, 34, "21 TOOLS  ·  4 GROUPS", size=9, fill=FAINT, ls=1.6, anchor="end"))
    for col, (x, groups) in enumerate(columns):
        for r, (label, items) in enumerate(groups):
            y = 58 + r * 64
            body.append(T(x, y + 10, label, size=8.5, fill=FAINT, ls=1.8))
            cx = x
            for i, item in enumerate(items):
                c, w = chip(cx, y + 22, item, size=9, fill="#B9D2C4")
                body.append(
                    f'<g style="{anim("fadein", 0.45, 0.15 + col * 0.12 + r * 0.1 + i * 0.04)}">{c}</g>'
                )
                cx += w + 7
    return shell(W, H, "".join(body), title="Toolkit: systems, languages, frameworks and tools", need=("m",))


def project(idx, name, domain, desc, meta, status, accent, href, delay):
    W, H = 880, 150
    lines = wrap(desc, 104)
    body = [
        f'<rect x="32" y="36" width="2" height="78" rx="1" fill="{accent}" opacity=".7"/>',
        T(44, 86, f"0{idx}", size=26, weight=700, fill=accent, family="g", ls=-1, opacity=0.22),
        T(82, 40, "// " + domain, size=8.5, fill=accent, ls=1.7),
        T(82, 67, name, size=20, weight=700, fill=INK, family="g", ls=-0.3),
    ]
    for i, line in enumerate(lines[:2]):
        body.append(T(82, 89 + i * 16, line, size=10.5, fill=BODY, ls=0.1))

    pw = len(status) * 8.5 * 0.6 + 22
    body.append(rect(792 - pw, 22, pw, 20, PANEL, rx=5, stroke=accent, sw=1, opacity=0.9))
    body.append(T(792 - pw + 11, 36, status, size=8, fill=accent, ls=1.4))
    body.append(T(82, 128, meta, size=8.5, fill=FAINT, ls=1.3))

    body.append(f'<circle cx="824" cy="75" r="15" stroke="{LINE}" fill="{PANEL}"/>')
    body.append(
        f'<g style="{anim("nudge", 1.8, 1.4, "ease-in-out", "animation-iteration-count:infinite")}">'
        + T(824, 80, "→", size=13, fill=accent, anchor="middle")
        + "</g>"
    )
    wrapped = f'<g style="{anim("rise", 0.7, delay)}">' + "".join(body) + "</g>"
    return shell(W, H, wrapped, "", f"{name} — {domain.lower()}")


def wrap(text, max_chars):
    words, lines, line = text.split(), [], ""
    for w in words:
        trial = (line + " " + w).strip()
        if len(trial) > max_chars and line:
            lines.append(line)
            line = w
        else:
            line = trial
    if line:
        lines.append(line)
    return lines


def footer():
    W, H = 880, 104
    binary = " ".join(f"{b:08b}" for b in "Nareen".encode())
    body = [
        T(440, 34, binary, size=8.5, fill="#1E7C4F", ls=3, anchor="middle",
          style=anim("fadein", 0.8, 0.2)),
        T(440, 66, '"The system is always breakable. The question is whether you understand it first."',
          size=15, fill=DIM, family="g", weight=500, anchor="middle",
          style=anim("fadein", 0.8, 0.45)),
        T(40, 92, "// EOF", size=8, fill="#2A3F33", ls=1.6),
        T(840, 92, "CARDS RENDERED FROM DATA · DAILY", size=8, fill="#2A3F33", ls=1.6, anchor="end"),
    ]
    return shell(W, H, "".join(body), title="Sign-off")


# --- write -----------------------------------------------------------------

PROJECTS = [
    dict(
        name="V-Scanner",
        domain="OFFENSIVE SECURITY",
        desc="Android security and privacy auditing from a Windows PC: risky permissions, outdated SDK targets and cleartext endpoints. Local-only, no telemetry.",
        meta="PYTHON  ·  WINDOWS 11  ·  ADB  ·  MIT",
        status="ALPHA v3.0",
        accent=GREEN,
        slug="project-v-scanner",
    ),
    dict(
        name="Gitam-Portal",
        domain="PRODUCT ENGINEERING",
        desc="GITAM's scattered portals behind one login: email OTP, results, attendance, timetable and fees, cached and batched into an installable PWA.",
        meta="NEXT.JS 16  ·  REACT 19  ·  TYPESCRIPT  ·  PWA",
        status="LIVE",
        accent=BLUE,
        slug="project-gitam-portal",
    ),
    dict(
        name="NIMBUSA",
        domain="SYSTEMS & DEFENCE",
        desc="One Rust binary that turns a bare VPS into a SOC: autonomous DDoS detection, layered mitigation, verified recovery and a tamper-evident audit trail.",
        meta="RUST  ·  LINUX  ·  131 TESTS  ·  SIH1649 / MoD",
        status="SHIPPED",
        accent=AMBER,
        slug="project-nimbusa",
    ),
    dict(
        name="CXR-AIM",
        domain="COMPUTER VISION",
        desc="Live marksmanship analytics: an OpenCV difference engine finds each new hole, YOLOv8 verifies it, and scores stream to a role-based dashboard.",
        meta="FASTAPI  ·  OPENCV  ·  YOLOV8  ·  WEBSOCKET",
        status="ACTIVE",
        accent=TEAL,
        slug="project-cxr-aim",
    ),
    dict(
        name="CXR-Attendance-System",
        domain="APPLIED ML",
        desc="Face-recognition attendance for classrooms: InsightFace embeddings, a FastAPI backend and a React console that marks a full room in seconds.",
        meta="PYTHON  ·  INSIGHTFACE  ·  FASTAPI  ·  REACT",
        status="v2.0.0",
        accent=VIOLET,
        slug="project-cxr-attendance-system",
    ),
]


def main() -> int:
    data = load_data()
    CARDS.mkdir(exist_ok=True)
    repo_count = data.get("public_repos", 46)

    files = {
        "hero.svg": hero(data),
        "heatmap.svg": heatmap(data),
        "activity.svg": activity(data),
        "tile-contributions.svg": tile(1, f"{data['total']:,}", "CONTRIBUTIONS", "THIS YEAR", GREEN, 0.0),
        "tile-repos.svg": tile(2, str(repo_count), "PUBLIC REPOS", "OPEN SOURCE", BLUE, 0.12),
        "tile-projects.svg": tile(3, str(FEATURED), "SHIPPED PROJECTS", "FEATURED BELOW", AMBER, 0.24),
        "stack.svg": stack(),
        "footer.svg": footer(),
    }
    for i, p in enumerate(PROJECTS, start=1):
        files[f"{p['slug']}.svg"] = project(
            i, p["name"], p["domain"], p["desc"], p["meta"], p["status"], p["accent"],
            p["slug"], 0.15 + (i - 1) * 0.1,
        )

    total = 0
    for name, svg in files.items():
        path = CARDS / name
        path.write_text(svg, encoding="utf-8")
        total += path.stat().st_size
    print(f"rendered {len(files)} cards, {total / 1024:.0f} KB total")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
