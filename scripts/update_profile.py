#!/usr/bin/env python3
"""Refreshes the live parts of the profile README. Standard library only.

  1. assets/activity.svg  - contribution calendar, drawn as a switch port panel
  2. README.md            - newest videos from the ByteBox.network channel
  3. assets/hero.svg      - career uptime on the "show version" screen

Each part is independent: if a source is down, that part keeps its last good
version and the run reports a warning instead of publishing something broken.
"""
import datetime as dt
import html
import os
import pathlib
import re
import sys
import urllib.request
import xml.etree.ElementTree as ET
from html.parser import HTMLParser

USER = "janjrukiyavivek"
CHANNEL = "UC7sSxMxVD7WHHBeTOlCqdUg"
CAREER_START = dt.date(2008, 2, 25)
VIDEOS = 3
ROOT = pathlib.Path(__file__).resolve().parent.parent


def fetch(url, override):
    """Download a page. An environment variable can point at a saved copy."""
    if os.environ.get(override):
        return pathlib.Path(os.environ[override]).read_text("utf-8")
    req = urllib.request.Request(url, headers={"User-Agent": "profile-readme"})
    with urllib.request.urlopen(req, timeout=30) as res:
        return res.read().decode("utf-8")


# ---------------------------------------------------------------- contributions
class CalendarParser(HTMLParser):
    """Collects the day cells and their tooltips from the contribution page."""

    def __init__(self):
        super().__init__()
        self.cells = []
        self.tips = {}
        self._tip = None

    def handle_starttag(self, tag, attrs):
        attr = dict(attrs)
        if tag == "tool-tip":
            self._tip = attr.get("for")
        elif tag == "td" and "data-date" in attr and "data-level" in attr:
            self.cells.append(attr)

    def handle_endtag(self, tag):
        if tag == "tool-tip":
            self._tip = None

    def handle_data(self, data):
        if self._tip:
            self.tips[self._tip] = self.tips.get(self._tip, "") + data


def tip_count(text):
    """'62 contributions on July 19th.' -> 62, 'No contributions...' -> 0"""
    first = text.split(" ", 1)[0].replace(",", "")
    return int(first) if first.isdecimal() else 0


def contribution_days():
    page = CalendarParser()
    page.feed(fetch(f"https://github.com/users/{USER}/contributions", "CONTRIB_FILE"))
    days = [
        (
            dt.date.fromisoformat(cell["data-date"]),
            int(cell["data-level"]),
            tip_count(page.tips.get(cell.get("id"), "").strip()),
        )
        for cell in page.cells
    ]
    days.sort()
    if len(days) < 300:
        raise ValueError(f"only {len(days)} days found in the contribution calendar")
    return days


def draw_activity(days):
    colors = ["#1c2a44", "#166534", "#16a34a", "#22c55e", "#86efac"]
    # GitHub weeks start on Sunday.
    first = days[0][0] - dt.timedelta(days=(days[0][0].weekday() + 1) % 7)
    cells, months, last_month = [], [], None
    for date, level, _ in days:
        offset = (date - first).days
        col, row = divmod(offset, 7)
        x, y = 62 + col * 20.4, 152 + row * 20.4
        lit = f' class="on" style="animation-delay:{col * 0.09 + row * 0.03:.2f}s"' if level else ""
        cells.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="16" height="16" rx="3.5" fill="{colors[level]}"{lit}/>')
        if row == 0 and date.month != last_month and col < 52:
            if last_month is not None or date.day <= 7:
                months.append(f'<text x="{x:.1f}" y="142">{date:%b}</text>')
            last_month = date.month

    total = sum(c for *_, c in days)
    best = max(days, key=lambda d: d[2])
    figures = [
        (f"{total:,}", "contributions in the last year"),
        (f"{best[2]}", f"on the busiest day, {best[0].day} {best[0]:%b}"),
    ]
    stats = "".join(
        f'<text x="{x}" y="356" class="s n">{html.escape(a)}</text>'
        f'<text x="{x}" y="384" class="s l">{html.escape(b)}</text>'
        for x, (a, b) in zip((62, 420), figures)
    )
    font = (ROOT / "scripts" / "panel-font.css").read_text()
    label = "; ".join(f"{a} {b}" for a, b in figures)
    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 412" role="img" aria-label="GitHub activity drawn as switch ports: {html.escape(label)}">
<style>{font}
.s{{font-family:BB,Inter,'Segoe UI',Arial,sans-serif}}.m{{font-family:BM,Consolas,Menlo,monospace}}
.n{{font-size:32px;font-weight:600;fill:#f8fafc}}.l{{font-size:17px;fill:#a3b4cc}}
.on{{animation:link 5.4s ease-in-out infinite}}
@keyframes link{{0%,14%,100%{{opacity:1}}6%{{opacity:.25}}}}
@media (prefers-reduced-motion:reduce){{.on{{animation:none}}}}</style>
<rect width="1200" height="412" rx="18" fill="#0d1526"/>
<g class="m"><text x="62" y="58" font-size="21" xml:space="preserve"><tspan fill="#4ade80">core-01# </tspan><tspan fill="#f8fafc">show interfaces github status</tspan></text></g>
<path d="M62 92H1138" stroke="#1e3a5f" stroke-width="3"/>
<circle r="5.5" fill="#22c55e"><animateMotion dur="5.4s" repeatCount="indefinite" path="M62 92H1138"/></circle>
<circle r="5.5" fill="#38bdf8"><animateMotion dur="5.4s" begin="-2.7s" repeatCount="indefinite" path="M62 92H1138"/></circle>
<g class="m" font-size="14.5" fill="#a3b4cc">{''.join(months)}</g>
{''.join(cells)}
{stats}
</svg>
"""
    (ROOT / "assets" / "activity.svg").write_text(svg, "utf-8")
    return label


# ----------------------------------------------------------------------- videos
def update_videos():
    feed = fetch(f"https://www.youtube.com/feeds/videos.xml?channel_id={CHANNEL}", "FEED_FILE")
    full, shorts = [], []
    for entry in ET.fromstring(feed).findall("{*}entry"):
        link = entry.find("{*}link").get("href")
        item = (
            entry.findtext("{*}videoId"),
            entry.findtext("{*}title").strip(),
            dt.date.fromisoformat(entry.findtext("{*}published")[:10]),
            link,
        )
        (shorts if "/shorts/" in link else full).append(item)
    videos = (full + shorts)[:VIDEOS]
    if not videos:
        raise ValueError("the channel feed is empty")
    cells = []
    for vid, title, date, link in videos:
        if not re.fullmatch(r"[\w-]{11}", vid):
            raise ValueError("unexpected video id in the feed")
        url = html.escape(link, quote=True)
        name = html.escape(title, quote=True)
        cells.append(
            f'<td width="{100 // VIDEOS}%" valign="top">\n'
            f'<a href="{url}"><img src="https://i.ytimg.com/vi/{vid}/mqdefault.jpg" width="100%" alt="Watch: {name}"></a>\n'
            f'<br><a href="{url}"><b>{name}</b></a><br><sub>{date.day} {date:%b %Y}</sub>\n</td>'
        )
    block = "<table>\n<tr>\n" + "\n".join(cells) + "\n</tr>\n</table>"
    path = ROOT / "README.md"
    text = path.read_text("utf-8")
    new, hits = re.subn(
        r"(<!-- VIDEOS:START -->\n).*?(<!-- VIDEOS:END -->)",
        lambda m: m.group(1) + block + "\n" + m.group(2),
        text,
        flags=re.S,
    )
    if hits != 1:
        raise ValueError("video markers not found in README.md")
    path.write_text(new, "utf-8")
    return ", ".join(v[1] for v in videos)


# ----------------------------------------------------------------------- uptime
def update_uptime():
    today = dt.date.today()
    months = (today.year - CAREER_START.year) * 12 + today.month - CAREER_START.month
    months -= today.day < CAREER_START.day
    years, months = divmod(months, 12)
    text = f"{years} years" + (f", {months} month{'s' * (months != 1)}" if months else "")
    path = ROOT / "assets" / "hero.svg"
    new, hits = re.subn(r'(id="uptime">)[^<]*', lambda m: m.group(1) + text, path.read_text("utf-8"))
    if hits != 1:
        raise ValueError("uptime marker not found in hero.svg")
    path.write_text(new, "utf-8")
    return text


if __name__ == "__main__":
    failed = 0
    jobs = {
        "activity": lambda: draw_activity(contribution_days()),
        "videos": update_videos,
        "uptime": update_uptime,
    }
    for name, job in jobs.items():
        try:
            print(f"{name}: {job()}")
        except Exception as error:  # keep the last good version of this part
            failed += 1
            print(f"::warning::{name} kept its previous version: {error}")
    sys.exit(1 if failed == len(jobs) else 0)
