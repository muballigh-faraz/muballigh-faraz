#!/usr/bin/env python3
"""Generate georgekobaidze-style stitched Cyberpunk Console SVG slices for GitHub README.

All full-width slices share an 880px canvas with continuous outer neon rails at
x=16 and x=864, a #03040a void background, and an aligned 40x40 grid. Horizontal
multi-slice rows (4x 220px link cards, 2x 440px project cards) align their grid
phase and outer rails so they stitch seamlessly with `align="top"`.
"""

from __future__ import annotations

import json
import math
import os
import urllib.error
import urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = ROOT / "profile.config.json"
ASSETS_DIR = ROOT / "assets"

CY = "#00d9ff"
BG = "#03040a"
FG = "#c9d1d9"
DIM = "#8b949e"
MUTED = "#6e7681"
GR = "#3fb950"
WH = "#f0fbff"
MG = "#ff2bd6"
GOLD = "#e3b341"
DARK = "#484f58"

FONT = "ui-monospace, 'SFMono-Regular', Menlo, Monaco, Consolas, monospace"

SHARED_STYLE = f"""
text{{font-family:{FONT};font-size:15px}}
.dim{{fill:{DIM}}}.cy{{fill:{CY}}}.fg{{fill:{FG}}}.gr{{fill:{GR}}}.wh{{fill:{WH}}}
@keyframes fadein{{from{{opacity:0;transform:translateX(-6px)}}to{{opacity:1;transform:none}}}}
@keyframes blink{{0%,49%{{opacity:1}}50%,100%{{opacity:0}}}}
@keyframes pulse{{0%,100%{{opacity:1}}50%{{opacity:.35}}}}
.ln{{animation:fadein .35s ease-out both}}
.cursor{{animation:blink 1.05s step-end infinite}}
.dot{{animation:pulse 2s ease-in-out infinite}}
@media (prefers-reduced-motion:reduce){{*{{animation:none!important}}}}
"""


def load_config() -> dict[str, Any]:
    with CONFIG_PATH.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def shared_defs(grid_x: int = 0, extra: str = "") -> str:
    gx = f' x="{grid_x}"' if grid_x else ""
    return f"""<defs>
<pattern id="grid"{gx} width="40" height="40" patternUnits="userSpaceOnUse"><path d="M40 0H0V40" fill="none" stroke="{CY}" stroke-opacity=".06"/></pattern>
<filter id="glow" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="6"/></filter>
<filter id="g" x="-20%" y="-60%" width="140%" height="220%"><feGaussianBlur stdDeviation="4"/></filter>
{extra}
</defs>"""


def full_slice_shell(
    height: int,
    title: str,
    desc: str,
    body: str,
    extra_style: str = "",
    extra_defs: str = "",
) -> str:
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="880" height="{height}" viewBox="0 0 880 {height}" role="img" aria-labelledby="t d">
<title id="t">{escape(title)}</title>
<desc id="d">{escape(desc)}</desc>
<style>{SHARED_STYLE}{extra_style}</style>
{shared_defs(0, extra_defs)}
<path d="M16 -40V{height + 40}M864 -40V{height + 40}" fill="none" stroke="{CY}" stroke-width="3" opacity=".55" filter="url(#glow)"/>
<rect x="16" y="0" width="848" height="{height}" fill="{BG}"/>
<rect x="16" y="0" width="848" height="{height}" fill="url(#grid)"/>
{body}
<path d="M16 0V{height}M864 0V{height}" fill="none" stroke="{CY}" stroke-width="1.2"/>
</svg>
"""


def section_banner(title: str, num: str, cmd: str, comment: str = "", highlight_w: int = 120) -> str:
    c_part = f' <tspan fill="{DARK}"># {escape(comment)}</tspan>' if comment else ""
    return f"""<text x="52" y="44" font-weight="700" fill="{CY}" filter="url(#g)" opacity=".8" style="font-size:20px">~/</text>
<text x="52" y="44" font-weight="700" style="font-size:20px"><tspan class="cy">~/</tspan><tspan class="wh">{escape(title)}</tspan></text>
<text x="828" y="44" text-anchor="end" letter-spacing="2" fill="{MUTED}" style="font-size:12px">// {escape(num)}</text>
<line x1="52" y1="58" x2="828" y2="58" stroke="{CY}" stroke-opacity=".4"/>
<line x1="52" y1="58" x2="{52 + highlight_w}" y2="58" stroke="{CY}" stroke-width="2"/>
<line x1="52" y1="58" x2="{52 + highlight_w}" y2="58" stroke="{CY}" stroke-width="3" filter="url(#g)"/>
<g class="ln" style="animation-delay:.15s"><text x="52" y="96" class="dim"><tspan class="gr">$</tspan> {escape(cmd)}{c_part}</text></g>"""


def fetch_github_telemetry(username: str, token: str) -> tuple[list[list[dict[str, Any]]], dict[str, Any], bool]:
    """Fetch 52-week contribution calendar, PRs, repos, stars, followers, forks, and top languages."""
    query = """
    query($login: String!) {
      user(login: $login) {
        createdAt
        followers { totalCount }
        repositories(first: 100, ownerAffiliations: OWNER, isFork: false, privacy: PUBLIC) {
          totalCount
          nodes {
            stargazerCount
            forkCount
            languages(first: 6, orderBy: {field: SIZE, direction: DESC}) {
              edges {
                size
                node { name color }
              }
            }
          }
        }
        pullRequests(states: [OPEN, MERGED]) { totalCount }
        mergedPRs: pullRequests(states: [MERGED]) { totalCount }
        contributionsCollection {
          totalCommitContributions
          contributionCalendar {
            totalContributions
            weeks {
              contributionDays {
                date
                contributionCount
                contributionLevel
              }
            }
          }
        }
      }
    }
    """
    payload = json.dumps({"query": query, "variables": {"login": username}}).encode("utf-8")
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=payload,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": f"{username}-profile-console",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        body = json.loads(resp.read().decode("utf-8"))

    if "errors" in body:
        raise RuntimeError(f"GraphQL error: {body['errors']}")

    user = body["data"]["user"]
    calendar = user["contributionsCollection"]["contributionCalendar"]
    level_map = {
        "NONE": 0,
        "FIRST_QUARTILE": 1,
        "SECOND_QUARTILE": 2,
        "THIRD_QUARTILE": 3,
        "FOURTH_QUARTILE": 4,
    }
    weeks: list[list[dict[str, Any]]] = []
    for week in calendar["weeks"][-53:]:
        weeks.append(
            [
                {
                    "date": d["date"],
                    "count": int(d["contributionCount"]),
                    "level": level_map.get(d["contributionLevel"], 0),
                }
                for d in week["contributionDays"]
            ]
        )

    repos_nodes = user["repositories"]["nodes"]
    total_stars = sum(int(n["stargazerCount"]) for n in repos_nodes)
    total_forks = sum(int(n["forkCount"]) for n in repos_nodes)

    lang_sizes: dict[str, tuple[int, str]] = {}
    for repo in repos_nodes:
        for edge in repo.get("languages", {}).get("edges", []):
            lname = edge["node"]["name"]
            lcol = edge["node"].get("color") or CY
            prev_sz, _ = lang_sizes.get(lname, (0, lcol))
            lang_sizes[lname] = (prev_sz + int(edge["size"]), lcol)

    top_langs = sorted(lang_sizes.items(), key=lambda kv: kv[1][0], reverse=True)[:5]
    lang_total = sum(sz for _, (sz, _) in top_langs) or 1
    languages = [
        {"name": name, "pct": round((sz / lang_total) * 100, 1), "color": col}
        for name, (sz, col) in top_langs
    ]

    created_dt = datetime.fromisoformat(user["createdAt"].replace("Z", "+00:00"))
    years = max(1, datetime.now(timezone.utc).year - created_dt.year)
    member_since = f"{created_dt.strftime('%b %Y')} ({years}y)"

    stats = {
        "total_contributions": int(calendar["totalContributions"]),
        "commits": int(user["contributionsCollection"]["totalCommitContributions"]),
        "prs": int(user["pullRequests"]["totalCount"]),
        "merged_prs": int(user["mergedPRs"]["totalCount"]),
        "repos": int(user["repositories"]["totalCount"]),
        "stars": total_stars,
        "forks": total_forks,
        "followers": int(user["followers"]["totalCount"]),
        "member_since": member_since,
        "languages": languages,
    }
    return weeks, stats, True


def build_preview_telemetry() -> tuple[list[list[dict[str, Any]]], dict[str, Any], bool]:
    """Generate deterministic offline skyline data for local preview when GITHUB_TOKEN is unset."""
    today = date.today()
    start = today - timedelta(days=52 * 7 + today.weekday() + 1)
    weeks: list[list[dict[str, Any]]] = []
    total = 0

    for w in range(53):
        days = []
        district = (
            0.9 * math.exp(-((w - 11) ** 2) / 55.0)
            + 0.75 * math.exp(-((w - 23) ** 2) / 40.0)
            + 1.05 * math.exp(-((w - 43) ** 2) / 50.0)
            + 0.25
        )
        for d in range(7):
            current = start + timedelta(days=w * 7 + d)
            if current > today:
                continue
            pulse = ((w * 13 + d * 17) % 11) / 10.0
            weekday_bias = 1.15 if d in (1, 2, 3, 4) else 0.55
            raw = district * weekday_bias * (0.25 + 0.95 * pulse) - 0.28
            count = max(0, int(round(raw * 11)))
            if count == 0:
                level = 0
            elif count <= 3:
                level = 1
            elif count <= 7:
                level = 2
            elif count <= 12:
                level = 3
            else:
                level = 4
            total += count
            days.append({"date": current.isoformat(), "count": count, "level": level})
        if days:
            weeks.append(days)

    stats = {
        "total_contributions": total,
        "commits": None,
        "prs": None,
        "merged_prs": None,
        "repos": None,
        "stars": None,
        "forks": None,
        "followers": None,
        "member_since": "Shadbox · 2025",
        "languages": [
            {"name": "Ruby", "pct": 38.0, "color": "#cc342d"},
            {"name": "TypeScript", "pct": 28.0, "color": "#3178c6"},
            {"name": "JavaScript", "pct": 16.0, "color": "#f1e05a"},
            {"name": "SQL / Postgres", "pct": 10.0, "color": "#336791"},
            {"name": "Docker / YAML", "pct": 8.0, "color": "#00d9ff"},
        ],
    }
    return weeks, stats, False


def compute_metrics(weeks: list[list[dict[str, Any]]]) -> dict[str, Any]:
    all_days = [day for week in weeks for day in week]
    current_streak = 0
    for day in reversed(all_days):
        if day["count"] > 0:
            current_streak += 1
        elif current_streak > 0:
            break

    best_streak = 0
    running = 0
    for day in all_days:
        if day["count"] > 0:
            running += 1
            best_streak = max(best_streak, running)
        else:
            running = 0

    active_days = sum(1 for day in all_days if day["count"] > 0)
    busiest = max(all_days, key=lambda d: d["count"], default={"date": "", "count": 0})
    busiest_label = "—"
    if busiest["date"]:
        dt = datetime.strptime(busiest["date"], "%Y-%m-%d")
        busiest_label = f"{dt.strftime('%b')} {dt.day}"

    return {
        "current_streak": current_streak,
        "best_streak": best_streak,
        "active_days": active_days,
        "busiest_date": busiest_label,
        "busiest_count": busiest["count"],
    }


def render_header_svg(cfg: dict[str, Any]) -> str:
    username = escape(cfg.get("username", "muballigh-faraz"))
    display_name = escape(cfg.get("display_name", "MUBALLIGH FARAZ"))
    extra_style = """
@keyframes type{from{width:0}}
@keyframes flicker{0%{opacity:0}10%{opacity:1}14%{opacity:.2}22%{opacity:1}30%{opacity:.4}40%,100%{opacity:1}}
@keyframes gm{0%,92%,100%{transform:translate(0,0)}93%{transform:translate(5px,-1px)}95%{transform:translate(-3px,1px)}97%{transform:translate(2px,0)}}
@keyframes gc{0%,92%,100%{transform:translate(0,0)}93%{transform:translate(-5px,1px)}95%{transform:translate(4px,-1px)}97%{transform:translate(-2px,0)}}
.typing{animation:type .7s steps(8) .3s both}
.name{animation:flicker .9s linear 1.1s both}
.gm{animation:gm 6s linear 2s infinite}.gc{animation:gc 6s linear 2s infinite}
"""
    extra_defs = f"""
<pattern id="scan" width="4" height="3" patternUnits="userSpaceOnUse"><rect width="4" height="1" fill="#000" fill-opacity=".2"/></pattern>
<filter id="tglow" x="-5%" y="-40%" width="110%" height="180%"><feGaussianBlur stdDeviation="9"/></filter>
<filter id="sglow" x="-20%" y="-60%" width="140%" height="220%"><feGaussianBlur stdDeviation="3"/></filter>
<clipPath id="typeclip"><rect class="typing" x="52" y="80" width="140" height="30"/></clipPath>
"""
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="880" height="360" viewBox="0 0 880 360" role="img" aria-labelledby="t d">
<title id="t">{display_name}</title>
<desc id="d">Full-Stack Software Engineer at Shadbox Infosystem. Ruby on Rails, React, TypeScript, AWS, Docker, Kubernetes, and AI/RAG solutions.</desc>
<style>{SHARED_STYLE}{extra_style}</style>
{shared_defs(0, extra_defs)}
<path d="M16 16V400M864 16V400M16 16H864" fill="none" stroke="{CY}" stroke-width="3" opacity=".55" filter="url(#glow)"/>
<rect x="16" y="16" width="848" height="344" fill="{BG}"/>
<rect x="16" y="16" width="848" height="344" fill="url(#grid)"/>
<rect x="16" y="16" width="848" height="34" fill="{CY}" fill-opacity=".08"/>
<line x1="16" y1="50" x2="864" y2="50" stroke="{CY}" stroke-opacity=".5"/>
<text x="32" y="38" letter-spacing="1" class="cy" style="font-size:12px">SYS://SHADBOX // NODE:{username.upper()}</text>
<text x="844" y="38" letter-spacing="1" class="dim" text-anchor="end" style="font-size:12px">ONLINE · ALL SYSTEMS NOMINAL</text>
<circle class="dot" cx="614" cy="34" r="4" fill="{GR}"/>
<circle class="dot" cx="614" cy="34" r="4" fill="{GR}" filter="url(#sglow)"/>
<g clip-path="url(#typeclip)"><text x="52" y="102" class="dim"><tspan class="gr">$</tspan> whoami</text></g>
<g class="name" font-weight="800" letter-spacing="2" style="font-size:52px">
<text x="52" y="172" fill="{CY}" opacity=".55" filter="url(#tglow)" style="font-size:52px">{display_name}</text>
<g class="gm"><text x="55" y="172" fill="{MG}" opacity=".75" style="font-size:52px">{display_name}</text></g>
<g class="gc"><text x="49" y="172" fill="{CY}" opacity=".85" style="font-size:52px">{display_name}</text></g>
<text x="52" y="172" fill="{WH}" style="font-size:52px">{display_name}</text>
</g>
<g class="ln" style="animation-delay:2.00s"><text class="fg" x="52" y="218"><tspan class="cy">&gt;&gt;</tspan> full-stack software engineer · shadbox infosystem</text></g>
<g class="ln" style="animation-delay:2.25s"><text class="fg" x="52" y="242"><tspan class="cy">&gt;&gt;</tspan> ruby on rails · react · typescript · aws · k8s · rag</text></g>
<g class="ln" style="animation-delay:2.50s"><text class="fg" x="52" y="266"><tspan class="cy">&gt;&gt;</tspan> building scalable APIs &amp; <tspan class="cy" font-weight="700">CASHFREE_PG</tspan> · nagpur, india</text></g>
<g class="ln" style="animation-delay:2.8s">
<text x="52" y="304" class="gr">$</text>
<rect class="cursor" x="70" y="291" width="10" height="17" fill="{CY}"/>
<rect class="cursor" x="70" y="291" width="10" height="17" fill="{CY}" filter="url(#sglow)"/>
</g>
<rect x="16" y="51" width="848" height="309" fill="url(#scan)"/>
<path d="M16 16V360M864 16V360M16 16H864" fill="none" stroke="{CY}" stroke-width="1.2"/>
<g fill="none" stroke="{CY}" stroke-width="2"><path d="M9 40V15H34"/><path d="M846 15H871V40"/></g>
</svg>
"""


def render_links_header_svg() -> str:
    return full_slice_shell(
        120,
        "Links",
        "Where to find me",
        section_banner("links", "01", "cat links.json", "where to find me", 120),
    )


def render_link_slice(
    filename: str,
    title: str,
    subtitle: str,
    icon_markup: str,
    slice_idx: int,
    delay: float,
) -> None:
    """Render one of 4 horizontal 220x80 link slices stitching seamlessly across 880px."""
    # Total span: 52..828 (776px). 4 cards x 166px = 664px, gaps = 37.33px.
    w = 220
    h = 80
    card_w = 166.0
    gap = (776.0 - 4.0 * card_w) / 3.0
    global_x = 52.0 + slice_idx * (card_w + gap)
    slice_origin = slice_idx * 220.0
    local_x = global_x - slice_origin
    grid_x = (slice_idx * 220) % 40

    if slice_idx == 0:
        bg_x, bg_w = 16, 204
        outer_glow = f'<path d="M16 -40V{h + 40}" fill="none" stroke="{CY}" stroke-width="3" opacity=".55" filter="url(#glow)"/>'
        outer_line = f'<path d="M16 0V{h}" fill="none" stroke="{CY}" stroke-width="1.2"/>'
    elif slice_idx == 3:
        bg_x, bg_w = 0, 204
        outer_glow = f'<path d="M204 -40V{h + 40}" fill="none" stroke="{CY}" stroke-width="3" opacity=".55" filter="url(#glow)"/>'
        outer_line = f'<path d="M204 0V{h}" fill="none" stroke="{CY}" stroke-width="1.2"/>'
    else:
        bg_x, bg_w = 0, 220
        outer_glow = ""
        outer_line = ""

    x0 = local_x
    x1 = local_x + card_w
    cham = 12.0
    card_path = f"M{x0:.1f} 12H{x1 - cham:.1f}L{x1:.1f} {12 + cham:.0f}V68H{x0:.1f}Z"

    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-labelledby="t d">
<title id="t">{escape(title)}</title>
<desc id="d">{escape(title)}: {escape(subtitle)}</desc>
<style>{SHARED_STYLE}</style>
{shared_defs(grid_x)}
{outer_glow}
<rect x="{bg_x}" y="0" width="{bg_w}" height="{h}" fill="{BG}"/>
<rect x="{bg_x}" y="0" width="{bg_w}" height="{h}" fill="url(#grid)"/>
<g class="ln" style="animation-delay:{delay:.2f}s">
<path d="{card_path}" fill="{CY}" fill-opacity=".05"/>
<path d="{card_path}" fill="none" stroke="{CY}" stroke-opacity=".55"/>
<path d="M{x1 - cham:.1f} 12L{x1:.1f} {12 + cham:.0f}" stroke="{CY}" stroke-width="2"/>
<g transform="translate({x0 + 12:.1f}, 23)">
  <g filter="url(#g)" opacity=".45">{icon_markup}</g>
  {icon_markup}
</g>
<text x="{x0 + 38:.1f}" y="37" font-weight="700" class="cy" style="font-size:13px">{escape(title)}</text>
<text x="{x0 + 12:.1f}" y="58" class="dim" style="font-size:10px">{escape(subtitle)}</text>
</g>
{outer_line}
</svg>
"""
    links_dir = ASSETS_DIR / "links"
    links_dir.mkdir(parents=True, exist_ok=True)
    (links_dir / filename).write_text(svg, encoding="utf-8")


def render_all_links() -> None:
    li_icon = (
        f'<rect x="0" y="0" width="18" height="18" rx="3" fill="{CY}"/>'
        f'<text x="9" y="13.5" text-anchor="middle" font-weight="700" fill="{BG}" style="font-size:12px">in</text>'
    )
    gh_icon = (
        f'<g transform="scale(0.75)"><path fill="{CY}" fill-rule="evenodd" clip-rule="evenodd" '
        f'd="M12 .5C5.65.5.5 5.65.5 12c0 5.08 3.29 9.39 7.86 10.91.58.11.79-.25.79-.56 0-.28-.01-1.02-.02-2'
        f'-3.2.7-3.88-1.54-3.88-1.54-.52-1.33-1.28-1.69-1.28-1.69-1.05-.72.08-.7.08-.7 1.16.08 1.77 1.19 '
        f'1.77 1.19 1.03 1.76 2.7 1.25 3.36.96.1-.75.4-1.25.73-1.54-2.55-.29-5.24-1.28-5.24-5.69 0-1.26.45-2.29 '
        f'1.19-3.1-.12-.29-.52-1.47.11-3.06 0 0 .97-.31 3.18 1.18a11.1 11.1 0 0 1 5.8 0c2.2-1.49 3.17-1.18 '
        f'3.17-1.18.63 1.59.23 2.77.11 3.06.74.81 1.19 1.84 1.19 3.1 0 4.42-2.7 5.39-5.26 5.68.41.35.78 1.05.78 2.12 '
        f'0 1.53-.01 2.76-.01 3.14 0 .31.21.67.8.56A11.5 11.5 0 0 0 23.5 12C23.5 5.65 18.35.5 12 .5z"/></g>'
    )
    em_icon = (
        f'<g transform="scale(0.75)"><path fill="none" stroke="{CY}" stroke-width="2" stroke-linecap="round" '
        f'stroke-linejoin="round" d="M2 5h20v14H2z"/><path fill="none" stroke="{CY}" stroke-width="2" '
        f'stroke-linecap="round" stroke-linejoin="round" d="M2 6l10 7 10-7"/></g>'
    )
    rg_icon = (
        f'<g transform="scale(0.75)"><polygon points="12,1 22,8 12,23 2,8" fill="{CY}" fill-opacity="0.22" '
        f'stroke="{CY}" stroke-width="1.8" stroke-linejoin="round"/><polyline points="2,8 22,8" fill="none" '
        f'stroke="{CY}" stroke-width="1.4"/><polyline points="7,8 12,23 17,8" fill="none" stroke="{CY}" '
        f'stroke-width="1.2"/></g>'
    )
    render_link_slice("linkedin.svg", "LinkedIn", "/in/muballigh-faraz", li_icon, 0, 0.25)
    render_link_slice("github.svg", "GitHub", "@muballigh-faraz", gh_icon, 1, 0.33)
    render_link_slice("email.svg", "Email", "muballigh.shahid@...", em_icon, 2, 0.41)
    render_link_slice("rubygems.svg", "RubyGems", "gem: cashfree_pg", rg_icon, 3, 0.49)


def render_stats_svg(cfg: dict[str, Any], stats: dict[str, Any], metrics: dict[str, Any], is_live: bool) -> str:
    username = escape(cfg.get("username", "muballigh-faraz"))
    height = 436
    stars_val = f"{stats['stars']:,}" if stats["stars"] is not None else "SYNC"
    contrib_val = f"{stats['total_contributions']:,}"
    contrib_sub = "last 365 days" if is_live else "preview signal"
    prs_val = f"{stats['prs']:,}" if stats["prs"] is not None else "SYNC"
    prs_sub = f"{stats['merged_prs']} merged" if stats["merged_prs"] is not None else "run action"
    streak_val = f"{metrics['current_streak']}d"
    streak_sub = f"longest: {metrics['best_streak']} days"

    cards = [
        ("TOTAL STARS", stars_val, "across all repos", 52, 0.25),
        ("CONTRIBUTIONS", contrib_val, contrib_sub, 250, 0.33),
        ("PULL REQUESTS", prs_val, prs_sub, 448, 0.41),
        ("CURRENT STREAK", streak_val, streak_sub, 646, 0.49),
    ]
    top_cards = []
    for lbl, val, sub, x, delay in cards:
        top_cards.append(f"""<g class="ln" style="animation-delay:{delay:.2f}s">
<rect x="{x}" y="118" width="182" height="92" fill="{CY}" fill-opacity=".035" stroke="{CY}" stroke-opacity=".35"/>
<path d="M{x} 130V118H{x + 12}" fill="none" stroke="{CY}" stroke-width="2"/>
<text x="{x + 16}" y="140" letter-spacing="1.5" class="dim" style="font-size:10.5px">{lbl}</text>
<text x="{x + 16}" y="168" font-weight="700" fill="{CY}" filter="url(#g)" opacity=".55" style="font-size:30px">{val}</text>
<text x="{x + 16}" y="168" font-weight="700" fill="{CY}" style="font-size:30px">{val}</text>
<text x="{x + 16}" y="198" fill="{MUTED}" style="font-size:12px">{escape(sub)}</text>
</g>""")

    followers = str(stats["followers"]) if stats["followers"] is not None else "SYNC"
    forks = str(stats["forks"]) if stats["forks"] is not None else "SYNC"
    repos_cnt = str(stats["repos"]) if stats["repos"] is not None else "SYNC"
    member_since = stats["member_since"]

    # Language segmented bar
    langs = stats["languages"]
    bar_x, bar_y, bar_w = 384.0, 268, 428.0
    segs = []
    leg_items = []
    cur_x = bar_x
    for idx, lang in enumerate(langs):
        seg_w = max(4.0, bar_w * (lang["pct"] / 100.0))
        if idx == len(langs) - 1:
            seg_w = max(4.0, (bar_x + bar_w) - cur_x)
        segs.append(f'<rect x="{cur_x:.1f}" y="{bar_y}" width="{seg_w:.1f}" height="8" fill="{lang["color"]}"/>')
        cur_x += seg_w
        lx = 384 + (idx % 2) * 220
        ly = 304 + (idx // 2) * 22
        leg_items.append(
            f'<circle cx="{lx + 4}" cy="{ly - 4}" r="4" fill="{lang["color"]}"/>'
            f'<text x="{lx + 14}" y="{ly}" class="fg" style="font-size:12px">{escape(lang["name"])}</text>'
            f'<text x="{lx + 190}" y="{ly}" text-anchor="end" class="dim" style="font-size:12px">{lang["pct"]:.0f}%</text>'
        )

    today_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    sync_note = f"// last sync {today_str}" if is_live else f"// preview · push &amp; run action to sync ({today_str})"

    body = f"""{section_banner("stats", "02", f"gh stats --user {username}", "", 120)}
{"".join(top_cards)}
<g class="ln" style="animation-delay:.6s">
<rect x="52" y="226" width="300" height="154" fill="{CY}" fill-opacity=".035" stroke="{CY}" stroke-opacity=".35"/>
<path d="M52 238V226H64" fill="none" stroke="{CY}" stroke-width="2"/>
<text x="68" y="264" xml:space="preserve"><tspan class="cy">public repos</tspan><tspan class="dim">....</tspan> <tspan class="fg">{repos_cnt}</tspan></text>
<text x="68" y="292" xml:space="preserve"><tspan class="cy">followers</tspan><tspan class="dim">.......</tspan> <tspan class="fg">{followers}</tspan></text>
<text x="68" y="320" xml:space="preserve"><tspan class="cy">forks</tspan><tspan class="dim">...........</tspan> <tspan class="fg">{forks}</tspan></text>
<text x="68" y="348" xml:space="preserve"><tspan class="cy">role</tspan><tspan class="dim">............</tspan> <tspan class="fg">{escape(member_since)}</tspan></text>
</g>
<g class="ln" style="animation-delay:.7s">
<rect x="368" y="226" width="460" height="154" fill="{CY}" fill-opacity=".035" stroke="{CY}" stroke-opacity=".35"/>
<path d="M368 238V226H380" fill="none" stroke="{CY}" stroke-width="2"/>
<text x="384" y="250" letter-spacing="1.5" class="dim" style="font-size:10.5px">TOP LANGUAGES</text>
<rect x="384" y="268" width="428" height="8" fill="#11161d"/>
{"".join(segs)}
{"".join(leg_items)}
</g>
<text x="828" y="410" text-anchor="end" fill="{DARK}" style="font-size:11px">{sync_note}</text>"""
    return full_slice_shell(
        height,
        "Stats",
        f"GitHub stats and top languages for {username}.",
        body,
    )


def iso_window_poly(
    x0: float,
    y0: float,
    x1: float,
    y1: float,
    u0: float,
    u1: float,
    z_top: float,
    z_bot: float,
    fill: str,
    twinkle_delay: float | None = None,
) -> str:
    wx0 = x0 + (x1 - x0) * u0
    wy0 = y0 + (y1 - y0) * u0
    wx1 = x0 + (x1 - x0) * u1
    wy1 = y0 + (y1 - y0) * u1
    pts = (
        f"{wx0:.1f},{wy0 - z_top:.1f} {wx1:.1f},{wy1 - z_top:.1f} "
        f"{wx1:.1f},{wy1 - z_bot:.1f} {wx0:.1f},{wy0 - z_bot:.1f}"
    )
    if twinkle_delay is not None:
        return (
            f'<polygon points="{pts}" fill="{fill}">'
            f'<animate attributeName="opacity" values="0.95;0.25;0.95" dur="3.4s" begin="{twinkle_delay:.1f}s" repeatCount="indefinite"/>'
            f'</polygon>'
        )
    return f'<polygon points="{pts}" fill="{fill}" opacity="0.92"/>'


def render_contribution_city_svg(
    weeks: list[list[dict[str, Any]]],
    total: int,
    metrics: dict[str, Any],
) -> str:
    height = 510
    extra_defs = f"""
<radialGradient id="cityMoonGlow" cx="50%" cy="50%" r="50%">
  <stop offset="0%" stop-color="#e2e8f0" stop-opacity="0.34"/>
  <stop offset="55%" stop-color="{CY}" stop-opacity="0.08"/>
  <stop offset="100%" stop-color="{BG}" stop-opacity="0"/>
</radialGradient>
"""
    stars = []
    for idx in range(36):
        sx = 420 + ((idx * 97 + 31) % 405)
        sy = 92 + ((idx * 53 + 17) % 120)
        if (sx - 756) ** 2 + (sy - 134) ** 2 < 40 ** 2:
            continue
        sr = 0.8 if idx % 3 else 1.25
        op = 0.35 + (idx % 4) * 0.16
        if idx % 4 == 0:
            stars.append(
                f'<circle cx="{sx}" cy="{sy}" r="{sr}" fill="#e2e8f0">'
                f'<animate attributeName="opacity" values="{op:.2f};0.15;{op:.2f}" dur="{2.5 + (idx % 3):.1f}s" repeatCount="indefinite"/>'
                f'</circle>'
            )
        else:
            stars.append(f'<circle cx="{sx}" cy="{sy}" r="{sr}" fill="#e2e8f0" opacity="{op:.2f}"/>')

    moon = f"""
<circle cx="756" cy="134" r="38" fill="url(#cityMoonGlow)"/>
<circle cx="756" cy="134" r="14" fill="#f8fafc"/>
<circle cx="763" cy="131" r="11.5" fill="{BG}"/>
"""

    origin_x, origin_y = 174.0, 178.0
    step_wx, step_wy = 9.7, 4.95
    step_dx, step_dy = -9.7, 4.95
    tw, th = 8.1, 4.15

    all_counts = [d["count"] for w in weeks for d in w]
    max_count = max(all_counts) if all_counts and max(all_counts) > 0 else 1

    tiles = []
    for w_idx, week in enumerate(weeks):
        for d_idx, day in enumerate(week[:7]):
            tiles.append((w_idx + d_idx, d_idx, w_idx, day))
    tiles.sort(key=lambda item: (item[0], item[1]))

    roof_pal = ["#1e3a8a", "#1d4ed8", "#0284c7", "#06b6d4", "#22d3ee"]
    left_pal = ["#0f172a", "#172554", "#1e3a8a", "#1d4ed8", "#0369a1"]
    right_pal = ["#090d16", "#0f172a", "#172554", "#1e3a8a", "#0c4a6e"]

    ground, buildings = [], []
    for _, d_idx, w_idx, day in tiles:
        cx = origin_x + w_idx * step_wx + d_idx * step_dx
        cy = origin_y + w_idx * step_wy + d_idx * step_dy
        g_pts = f"{cx:.1f},{cy - th:.1f} {cx + tw:.1f},{cy:.1f} {cx:.1f},{cy + th:.1f} {cx - tw:.1f},{cy:.1f}"
        ground.append(f'<polygon points="{g_pts}" fill="#111827" stroke="{BG}" stroke-width="0.6" opacity="0.85"/>')

        cnt, lvl = day["count"], day["level"]
        if cnt <= 0:
            continue
        h = 9.0 + ((cnt / max_count) ** 0.72) * 72.0
        lw = f"{cx - tw:.1f},{cy:.1f} {cx:.1f},{cy + th:.1f} {cx:.1f},{cy + th - h:.1f} {cx - tw:.1f},{cy - h:.1f}"
        rw = f"{cx:.1f},{cy + th:.1f} {cx + tw:.1f},{cy:.1f} {cx + tw:.1f},{cy - h:.1f} {cx:.1f},{cy + th - h:.1f}"
        rf = f"{cx:.1f},{cy - th - h:.1f} {cx + tw:.1f},{cy - h:.1f} {cx:.1f},{cy + th - h:.1f} {cx - tw:.1f},{cy - h:.1f}"

        parts = [
            f'<polygon points="{lw}" fill="{left_pal[lvl]}" stroke="{BG}" stroke-width="0.35"/>',
            f'<polygon points="{rw}" fill="{right_pal[lvl]}" stroke="{BG}" stroke-width="0.35"/>',
            f'<polygon points="{rf}" fill="{roof_pal[lvl]}" stroke="{CY if lvl == 4 else BG}" stroke-width="0.4"/>',
        ]
        if h >= 12.5:
            rows = max(1, min(10, int((h - 5.5) / 6.4)))
            for r in range(rows):
                zb = 3.5 + r * 6.0
                zt = zb + 2.4
                if zt >= h - 2.0:
                    break
                for ci, (u0, u1) in enumerate(((0.22, 0.42), (0.58, 0.78))):
                    sl = (w_idx * 17 + d_idx * 11 + r * 5 + ci * 3) % 9
                    if sl > 1:
                        wcol = "#e0f2fe" if (lvl >= 3 and sl == 4) else "#7dd3fc"
                        twk = ((w_idx + r) % 4) * 0.7 if sl == 8 else None
                        parts.append(iso_window_poly(cx - tw, cy, cx, cy + th, u0, u1, zt, zb, wcol, twk))
                    sr = (w_idx * 13 + d_idx * 19 + r * 7 + ci * 5) % 9
                    if sr > 2:
                        wcol = "#e0f2fe" if (lvl >= 4 and sr == 5) else "#7dd3fc"
                        parts.append(iso_window_poly(cx, cy + th, cx + tw, cy, u0, u1, zt, zb, wcol, None))
        buildings.append("".join(parts))

    total_fmt = f"{total:,}"
    stats_block = f"""
<g text-anchor="end">
  <text x="828" y="250" style="font-size:12px"><tspan class="cy" font-weight="700">{total_fmt}</tspan><tspan class="dim"> contributions · last 365 days</tspan></text>
  <text x="828" y="272" style="font-size:12px"><tspan fill="{MUTED}">busiest day </tspan><tspan class="wh" font-weight="600">{escape(metrics["busiest_date"])}</tspan><tspan fill="{MUTED}"> · </tspan><tspan class="wh" font-weight="600">{metrics["busiest_count"]}</tspan></text>
  <text x="828" y="294" fill="{MUTED}" style="font-size:12px">{metrics["active_days"]} active days</text>
</g>"""

    swatches = ["#111827", "#172554", "#1d4ed8", "#0284c7", "#00f0ff"]
    legend = [f'<text x="52" y="486" fill="{MUTED}" style="font-size:11px">quiet</text>']
    for idx, scol in enumerate(swatches):
        legend.append(f'<rect x="{98 + idx * 17}" y="476" width="12" height="12" rx="1.5" fill="{scol}" stroke="#192642" stroke-width="0.6"/>')
    legend.append(f'<text x="190" y="486" fill="{MUTED}" style="font-size:11px">skyscraper</text>')

    body = f"""{section_banner("contribution-city", "03", "render-city --last 365d", "one building per day", 160)}
{"".join(stars)}
{moon}
{"".join(ground)}
{"".join(buildings)}
{stats_block}
{"".join(legend)}"""
    return full_slice_shell(
        height,
        "Contribution City",
        f"Isometric night skyline with one building per day of the last year. {total_fmt} contributions.",
        body,
        extra_defs=extra_defs,
    )


def render_projects_header_svg() -> str:
    return full_slice_shell(
        120,
        "Projects",
        "Featured engineering work",
        section_banner("projects", "04", "ls -la ~/projects", "featured work", 120),
    )


def render_project_card(
    filename: str,
    side: str,
    title: str,
    badge: str,
    lines: list[str],
    tech: str,
    metric_text: str,
    delay: float,
    badge_color: str = GR,
) -> None:
    """Render a 440x200 half-width project card matching card-noterunway.svg / card-metal-birds-watch.svg."""
    w, h = 440, 200
    is_left = side == "left"
    grid_x = 0 if is_left else 0  # 440 % 40 == 0!
    bg_x = 16 if is_left else 0
    rail_x = 16 if is_left else 424
    cx0 = 52 if is_left else 10
    cx1 = 430 if is_left else 388
    cham = 16
    card_path = f"M{cx0} 12H{cx1 - cham}L{cx1} {12 + cham}V188H{cx0 + cham}L{cx0} {188 - cham}Z"
    tx = cx0 + 18
    title_e = escape(title)
    arrow_x = tx + len(title) * 10.6 + 10
    badge_w = len(badge) * 7.4 + 16
    line_elems = "\n".join(
        f'<text x="{tx}" y="{100 + i * 20}" class="fg" style="font-size:13px">{escape(line)}</text>'
        for i, line in enumerate(lines[:3])
    )
    star_x = cx1 - 52.4
    star_markup = ""
    if metric_text:
        star_markup = (
            f'<path transform="translate({star_x:.1f} 158) scale(.55)" '
            f'd="M10 0l2.9 6.6 7.1.6-5.4 4.7 1.6 7L10 15.2 3.8 18.9l1.6-7L0 7.2l7.1-.6z" fill="{GOLD}"/>'
            f'<text x="{cx1 - 18}" y="170" text-anchor="end" class="dim" style="font-size:12px">{escape(metric_text)}</text>'
        )

    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-labelledby="t d">
<title id="t">{title_e}</title>
<desc id="d">{title_e}: {escape(" ".join(lines))}</desc>
<style>{SHARED_STYLE}</style>
{shared_defs(grid_x)}
<path d="M{rail_x} -40V240" fill="none" stroke="{CY}" stroke-width="3" opacity=".55" filter="url(#glow)"/>
<rect x="{bg_x}" y="0" width="424" height="{h}" fill="{BG}"/>
<rect x="{bg_x}" y="0" width="424" height="{h}" fill="url(#grid)"/>
<g class="ln" style="animation-delay:{delay:.2f}s">
<path d="{card_path}" fill="{CY}" fill-opacity=".035"/>
<path d="{card_path}" fill="none" stroke="{CY}" stroke-opacity=".4"/>
<path d="M{cx1 - cham} 12L{cx1} {12 + cham}" stroke="{CY}" stroke-width="2"/>
<text x="{tx}" y="46" font-weight="700" fill="{CY}" filter="url(#g)" opacity=".6" style="font-size:17px">{title_e}</text>
<text x="{tx}" y="46" font-weight="700" class="cy" style="font-size:17px">{title_e}</text>
<path d="M{arrow_x:.1f} 43l8-8M{arrow_x + 2:.1f} 35h6v6" fill="none" stroke="{CY}" stroke-width="1.6"/>
<rect x="{tx}" y="58" width="{badge_w:.1f}" height="18" fill="none" stroke="{badge_color}" stroke-opacity=".8"/>
<text x="{tx + 8}" y="71" letter-spacing="1" fill="{badge_color}" style="font-size:11px">{escape(badge)}</text>
{line_elems}
<text x="{tx}" y="170" class="dim" style="font-size:12px">{escape(tech)}</text>
{star_markup}
</g>
<path d="M{rail_x} 0V{h}" fill="none" stroke="{CY}" stroke-width="1.2"/>
</svg>
"""
    (ASSETS_DIR / filename).write_text(svg, encoding="utf-8")


def render_all_projects() -> None:
    render_project_card(
        "card-cashfree-pg.svg",
        "left",
        "cashfree_pg",
        "RUBY GEM // PAYMENTS",
        [
            "Unofficial, thread-safe Ruby client for",
            "Cashfree PG API: orders, UPI, refunds,",
            "Exact BigDecimal math & webhook verify.",
        ],
        "Ruby 3.3+ · HTTP · BigDecimal",
        "gem",
        0.30,
        GR,
    )
    render_project_card(
        "card-shadbox.svg",
        "right",
        "Shadbox Production",
        "FULL-STACK ENGINEER",
        [
            "Production web apps & REST APIs built",
            "with Rails, React, TypeScript & Postgres,",
            "deployed via AWS, Docker & Kubernetes.",
        ],
        "Rails · React · AWS · K8s",
        "prod",
        0.42,
        CY,
    )
    render_project_card(
        "card-rag-ai.svg",
        "left",
        "AI & RAG Systems",
        "AZURE AI CERTIFIED",
        [
            "Retrieval-Augmented Generation (RAG)",
            "workflows, prompt engineering & scalable",
            "AI-powered application integrations.",
        ],
        "RAG · Azure AI · GenAI · APIs",
        "AI",
        0.54,
        MG,
    )
    render_project_card(
        "card-repos.svg",
        "right",
        "Open Source Archive",
        "GITHUB REPOSITORIES",
        [
            "Explore all public repositories, Ruby",
            "libraries, backend services, and active",
            "experiments on GitHub.",
        ],
        "Ruby · TypeScript · DevOps",
        "OSS",
        0.66,
        GR,
    )


def render_stack_svg() -> str:
    height = 360
    rows = [
        ("languages", ["Ruby", "TypeScript", "JavaScript", "SQL"], 0.25),
        ("frameworks", ["Ruby on Rails", "React", "REST APIs"], 0.35),
        ("databases", ["PostgreSQL"], 0.45),
        ("cloud", ["AWS", "Docker", "Kubernetes", "GitHub Actions"], 0.55),
        ("ai & tools", ["RAG", "Azure AI", "Git", "GitLab", "Jira"], 0.65),
    ]
    row_markup = []
    for r_idx, (cat, items, delay) in enumerate(rows):
        y_text = 146 + r_idx * 44
        y_box = 126 + r_idx * 44
        pills = []
        px = 176.0
        for item in items:
            pw = max(48.0, len(item) * 8.0 + 26.0)
            pills.append(
                f'<rect x="{px:.1f}" y="{y_box}" width="{pw:.1f}" height="30" fill="{CY}" fill-opacity=".06" stroke="{CY}" stroke-opacity=".55"/>'
                f'<path d="M{px:.1f} {y_box + 8}V{y_box}H{px + 8:.1f}" fill="none" stroke="{CY}" stroke-width="2"/>'
                f'<text x="{px + 13:.1f}" y="{y_text}" font-weight="700" class="cy" style="font-size:13px">{escape(item)}</text>'
            )
            px += pw + 10.0
        row_markup.append(
            f'<g class="ln" style="animation-delay:{delay:.2f}s">'
            f'<text x="52" y="{y_text}" class="dim" style="font-size:13px">{escape(cat)}</text>'
            f'<text x="156" y="{y_text}" class="cy" style="font-size:13px">›</text>'
            f'{"".join(pills)}</g>'
        )

    body = f"""{section_banner("stack", "05", "scan --loadout --top-level", "", 120)}
{"".join(row_markup)}"""
    return full_slice_shell(
        height,
        "Tech Stack",
        "Languages, frameworks, databases, cloud, and AI tooling.",
        body,
    )


def render_certs_section() -> None:
    certs_dir = ASSETS_DIR / "certs"
    certs_dir.mkdir(parents=True, exist_ok=True)

    header = full_slice_shell(
        120,
        "Certifications",
        "Verified credentials from Microsoft & LinkedIn",
        section_banner("certifications", "06", "tail -n 5 ~/linkedin/certs.log", "verified", 190),
    )
    (ASSETS_DIR / "certifications.svg").write_text(header, encoding="utf-8")

    certs = [
        ("cert-1.svg", "2025", "Microsoft Azure AI Essentials (Microsoft & LinkedIn)", "Azure AI", 0.20),
        ("cert-2.svg", "2025", "Generative AI: From Prompts to Partnership", "GenAI", 0.28),
        ("cert-3.svg", "2025", "The GenAI Prompt Playbook: Ready-Made Prompts", "Prompts", 0.36),
        ("cert-4.svg", "2025", "Everyday AI Concepts", "AI", 0.44),
        ("cert-5.svg", "2025", "Your Top AI Questions Answered: AI Literacy for Everyone", "Literacy", 0.52),
    ]
    for fname, yr, title, tag, delay in certs:
        body = f"""<g class="ln" style="animation-delay:{delay:.2f}s">
<rect x="42" y="4" width="796" height="32" fill="{CY}" fill-opacity=".04"/>
<text x="52" y="25" class="dim" style="font-size:13px">{yr}</text>
<text x="104" y="25" class="cy" style="font-size:13px">›</text>
<text x="122" y="25" class="fg" style="font-size:13.5px">{escape(title)}</text>
<text x="794" y="25" text-anchor="end" fill="{MG}" style="font-size:11px">{escape(tag)}</text>
<path d="M812 25l8-8M814 17h6v6" fill="none" stroke="{CY}" stroke-width="1.5"/>
</g>"""
        (certs_dir / fname).write_text(
            full_slice_shell(40, title, title, body), encoding="utf-8"
        )

    all_body = f"""<g class="ln" style="animation-delay:.65s">
<text x="52" y="26" style="font-size:13px"><tspan class="gr">&gt;&gt;</tspan><tspan class="cy"> view full experience &amp; certifications on LinkedIn</tspan></text>
<path d="M466 26l8-8M468 18h6v6" fill="none" stroke="{CY}" stroke-width="1.5"/>
</g>"""
    (certs_dir / "all-certs.svg").write_text(
        full_slice_shell(40, "All Certifications", "View LinkedIn profile", all_body),
        encoding="utf-8",
    )


def render_footer_svg(cfg: dict[str, Any]) -> str:
    username = escape(cfg.get("username", "muballigh-faraz"))
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="880" height="80" viewBox="0 0 880 80" role="img" aria-labelledby="t d">
<title id="t">End of profile</title>
<desc id="d">Connection closed.</desc>
<style>{SHARED_STYLE}</style>
{shared_defs(0)}
<path d="M16 -40V64M864 -40V64M16 64H864" fill="none" stroke="{CY}" stroke-width="3" opacity=".55" filter="url(#glow)"/>
<rect x="16" y="0" width="848" height="64" fill="{BG}"/>
<rect x="16" y="0" width="848" height="64" fill="url(#grid)"/>
<text x="52" y="30" class="dim"><tspan class="gr">$</tspan> exit</text>
<text x="52" y="52" class="dim">connection to <tspan class="cy">{username}</tspan> closed. <tspan fill="{DARK}">// EOF</tspan></text>
<path d="M16 0V64M864 0V64M16 64H864" fill="none" stroke="{CY}" stroke-width="1.2"/>
<g fill="none" stroke="{CY}" stroke-width="2"><path d="M9 46V71H34"/><path d="M846 71H871V46"/></g>
</svg>
"""


def main() -> None:
    cfg = load_config()
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    username = cfg.get("username", "muballigh-faraz")
    token = os.environ.get("GITHUB_TOKEN", "").strip()

    is_live = False
    if token:
        try:
            weeks, stats, is_live = fetch_github_telemetry(username, token)
        except (urllib.error.URLError, RuntimeError, KeyError, json.JSONDecodeError) as exc:
            print(f"Warning: live fetch failed ({exc}); falling back to preview telemetry.")
            weeks, stats, is_live = build_preview_telemetry()
    else:
        weeks, stats, is_live = build_preview_telemetry()

    metrics = compute_metrics(weeks)

    (ASSETS_DIR / "header.svg").write_text(render_header_svg(cfg), encoding="utf-8")
    (ASSETS_DIR / "links.svg").write_text(render_links_header_svg(), encoding="utf-8")
    render_all_links()
    (ASSETS_DIR / "stats.svg").write_text(render_stats_svg(cfg, stats, metrics, is_live), encoding="utf-8")
    (ASSETS_DIR / "contribution-city.svg").write_text(
        render_contribution_city_svg(weeks, stats["total_contributions"], metrics), encoding="utf-8"
    )
    (ASSETS_DIR / "projects.svg").write_text(render_projects_header_svg(), encoding="utf-8")
    render_all_projects()
    (ASSETS_DIR / "stack.svg").write_text(render_stack_svg(), encoding="utf-8")
    render_certs_section()
    (ASSETS_DIR / "footer.svg").write_text(render_footer_svg(cfg), encoding="utf-8")
    print(f"Generated georgekobaidze-style console slices in {ASSETS_DIR} (live={is_live}, total={stats['total_contributions']})")


if __name__ == "__main__":
    main()
