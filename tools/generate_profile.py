#!/usr/bin/env python3
"""Generate Obsidian & Ruby Crimson HUD SVG assets for the GitHub profile README.

Uses only the Python standard library so it runs instantaneously locally and in
GitHub Actions without third-party dependencies.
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

PALETTE = {
    "bg": "#0b0e14",
    "panel": "#121722",
    "grid": "#1b2230",
    "border": "#2a3447",
    "ruby": "#e11d48",
    "ruby_soft": "#be123c",
    "rose": "#fb7185",
    "amber": "#f59e0b",
    "emerald": "#10b981",
    "text": "#f8fafc",
    "muted": "#94a3b8",
    "dim": "#64748b",
}

FONT_MONO = "ui-monospace, 'SFMono-Regular', Menlo, Monaco, Consolas, monospace"
FONT_SANS = "system-ui, -apple-system, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif"


def load_config() -> dict[str, Any]:
    with CONFIG_PATH.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def fetch_contributions(username: str, token: str) -> tuple[list[list[dict[str, Any]]], int, bool]:
    """Fetch 52-week contribution calendar from GitHub GraphQL API.

    Returns (weeks, total_contributions, is_live).
    """
    query = """
    query($login: String!) {
      user(login: $login) {
        contributionsCollection {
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
            "User-Agent": f"{username}-profile-hud",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        body = json.loads(resp.read().decode("utf-8"))

    if "errors" in body:
        raise RuntimeError(f"GraphQL error: {body['errors']}")

    calendar = body["data"]["user"]["contributionsCollection"]["contributionCalendar"]
    raw_weeks = calendar["weeks"]
    level_map = {
        "NONE": 0,
        "FIRST_QUARTILE": 1,
        "SECOND_QUARTILE": 2,
        "THIRD_QUARTILE": 3,
        "FOURTH_QUARTILE": 4,
    }
    weeks: list[list[dict[str, Any]]] = []
    for week in raw_weeks[-53:]:
        days = []
        for day in week["contributionDays"]:
            days.append(
                {
                    "date": day["date"],
                    "count": int(day["contributionCount"]),
                    "level": level_map.get(day["contributionLevel"], 0),
                }
            )
        weeks.append(days)
    return weeks, int(calendar["totalContributions"]), True


def build_preview_contributions() -> tuple[list[list[dict[str, Any]]], int, bool]:
    """Generate a deterministic offline waveform pattern for initial local preview."""
    today = date.today()
    start = today - timedelta(days=52 * 7 + today.weekday() + 1)
    weeks: list[list[dict[str, Any]]] = []
    total = 0

    for w in range(53):
        days = []
        wave = 0.55 + 0.45 * math.sin(w * 0.34) + 0.28 * math.cos(w * 0.79)
        for d in range(7):
            current = start + timedelta(days=w * 7 + d)
            if current > today:
                continue
            pulse = ((w * 7 + d * 11) % 9) / 8.0
            weekday_bias = 1.15 if d in (1, 2, 3, 4) else 0.65
            score = max(0.0, wave * weekday_bias * (0.45 + 0.75 * pulse) - 0.35)
            count = int(round(score * 6))
            if count == 0:
                level = 0
            elif count <= 2:
                level = 1
            elif count <= 5:
                level = 2
            elif count <= 9:
                level = 3
            else:
                level = 4
            total += count
            days.append({"date": current.isoformat(), "count": count, "level": level})
        if days:
            weeks.append(days)

    return weeks, total, False


def compute_metrics(weeks: list[list[dict[str, Any]]]) -> dict[str, int]:
    all_days = [day for week in weeks for day in week]
    weekly_totals = [sum(day["count"] for day in week) for week in weeks]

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
    peak_week = max(weekly_totals) if weekly_totals else 0

    return {
        "current_streak": current_streak,
        "best_streak": best_streak,
        "active_days": active_days,
        "peak_week": peak_week,
    }


def chamfer_points(x: int, y: int, w: int, h: int, c: int = 16) -> str:
    return (
        f"{x + c},{y} {x + w - c},{y} {x + w},{y + c} "
        f"{x + w},{y + h - c} {x + w - c},{y + h} {x + c},{y + h} "
        f"{x},{y + h - c} {x},{y + c}"
    )


def corner_brackets(x: int, y: int, w: int, h: int, c: int = 16, arm: int = 24) -> str:
    p = PALETTE["ruby"]
    return f"""
    <path d="M {x},{y + arm} L {x},{y + c} L {x + c},{y} L {x + arm},{y}" fill="none" stroke="{p}" stroke-width="2"/>
    <path d="M {x + w - arm},{y} L {x + w - c},{y} L {x + w},{y + c} L {x + w},{y + arm}" fill="none" stroke="{p}" stroke-width="2"/>
    <path d="M {x},{y + h - arm} L {x},{y + h - c} L {x + c},{y + h} L {x + arm},{y + h}" fill="none" stroke="{p}" stroke-width="2"/>
    <path d="M {x + w - arm},{y + h} L {x + w - c},{y + h} L {x + w},{y + h - c} L {x + w},{y + h - arm}" fill="none" stroke="{p}" stroke-width="2"/>
    """


def render_header_svg(cfg: dict[str, Any]) -> str:
    width, height = 960, 232
    username = escape(cfg.get("username", "muballigh-faraz"))
    display_name = escape(cfg.get("display_name", username.upper()))
    role = escape(cfg.get("role", "SOFTWARE DEVELOPER"))
    tagline = escape(cfg.get("tagline", ""))
    status = escape(cfg.get("status", "ONLINE"))
    focus = escape(cfg.get("focus", ""))
    location = escape(cfg.get("location", "UTC"))
    chips = [escape(str(c)) for c in cfg.get("chips", [])[:5]]

    chip_elems = []
    cx = 40
    for chip in chips:
        cw = max(72, len(chip) * 9 + 24)
        chip_elems.append(
            f'<rect x="{cx}" y="172" width="{cw}" height="24" rx="3" '
            f'fill="{PALETTE["panel"]}" stroke="{PALETTE["ruby_soft"]}" stroke-width="1"/>'
        )
        chip_elems.append(
            f'<text x="{cx + cw / 2:.1f}" y="188" text-anchor="middle" '
            f'font-family="{FONT_MONO}" font-size="11" font-weight="600" '
            f'letter-spacing="1.2" fill="{PALETTE["rose"]}">{chip}</text>'
        )
        cx += cw + 10

    # Right-side decorative ruby circuit emblem
    circuit_nodes = [
        (760, 88), (810, 88), (840, 118), (890, 118),
        (745, 134), (795, 134), (820, 160), (885, 160),
        (775, 176), (855, 176),
    ]
    node_circles = "\n".join(
        f'<circle cx="{nx}" cy="{ny}" r="3.2" fill="{PALETTE["bg"]}" stroke="{PALETTE["ruby"]}" stroke-width="1.8"/>'
        for nx, ny in circuit_nodes
    )

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-label="{display_name} Obsidian Ruby HUD Header">
  <defs>
    <pattern id="hudGrid" width="24" height="24" patternUnits="userSpaceOnUse">
      <path d="M 24 0 L 0 0 0 24" fill="none" stroke="{PALETTE["grid"]}" stroke-width="0.8"/>
    </pattern>
    <linearGradient id="rubyBeam" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="{PALETTE["ruby"]}" stop-opacity="0"/>
      <stop offset="45%" stop-color="{PALETTE["ruby"]}" stop-opacity="0.9"/>
      <stop offset="100%" stop-color="{PALETTE["rose"]}" stop-opacity="0"/>
    </linearGradient>
    <radialGradient id="rubyGlow" cx="78%" cy="48%" r="42%">
      <stop offset="0%" stop-color="{PALETTE["ruby"]}" stop-opacity="0.18"/>
      <stop offset="100%" stop-color="{PALETTE["bg"]}" stop-opacity="0"/>
    </radialGradient>
    <style>
      @keyframes pulseLed {{
        0%, 100% {{ opacity: 1; }}
        50% {{ opacity: 0.35; }}
      }}
      @keyframes scanMove {{
        0% {{ transform: translateX(-220px); opacity: 0; }}
        20% {{ opacity: 0.7; }}
        80% {{ opacity: 0.7; }}
        100% {{ transform: translateX(960px); opacity: 0; }}
      }}
      .led-pulse {{ animation: pulseLed 2.2s ease-in-out infinite; }}
      .scan-beam {{ animation: scanMove 6s linear infinite; }}
    </style>
  </defs>

  <polygon points="{chamfer_points(2, 2, width - 4, height - 4, 18)}" fill="{PALETTE["bg"]}" stroke="{PALETTE["border"]}" stroke-width="1.2"/>
  <polygon points="{chamfer_points(10, 10, width - 20, height - 20, 14)}" fill="url(#hudGrid)" opacity="0.65"/>
  <polygon points="{chamfer_points(10, 10, width - 20, height - 20, 14)}" fill="url(#rubyGlow)"/>

  <!-- Top telemetry bar -->
  <rect x="20" y="18" width="{width - 40}" height="28" rx="3" fill="{PALETTE["panel"]}" stroke="{PALETTE["border"]}" stroke-width="1"/>
  <circle class="led-pulse" cx="36" cy="32" r="4" fill="{PALETTE["emerald"]}"/>
  <text x="50" y="36" font-family="{FONT_MONO}" font-size="11" letter-spacing="1.4" fill="{PALETTE["muted"]}">SYS://GITHUB/{username.upper()}</text>
  <text x="480" y="36" text-anchor="middle" font-family="{FONT_MONO}" font-size="11" letter-spacing="1.4" fill="{PALETTE["amber"]}">{status}</text>
  <text x="922" y="36" text-anchor="end" font-family="{FONT_MONO}" font-size="11" letter-spacing="1.2" fill="{PALETTE["dim"]}">ZONE {location}</text>

  <!-- Animated crimson scan accent -->
  <rect class="scan-beam" x="0" y="46" width="220" height="1.5" fill="url(#rubyBeam)"/>

  <!-- Main identity block -->
  <rect x="40" y="72" width="4" height="80" fill="{PALETTE["ruby"]}"/>
  <text x="58" y="88" font-family="{FONT_MONO}" font-size="12" font-weight="600" letter-spacing="2.2" fill="{PALETTE["rose"]}">{role}</text>
  <text x="58" y="128" font-family="{FONT_SANS}" font-size="36" font-weight="800" letter-spacing="1.6" fill="{PALETTE["text"]}">{display_name}</text>
  <text x="58" y="153" font-family="{FONT_MONO}" font-size="13" fill="{PALETTE["muted"]}">{tagline}</text>

  <!-- Right-side schematic emblem (Ruby PCB motif) -->
  <g opacity="0.95">
    <rect x="706" y="66" width="214" height="130" rx="6" fill="{PALETTE["panel"]}" stroke="{PALETTE["border"]}" stroke-width="1"/>
    <text x="720" y="84" font-family="{FONT_MONO}" font-size="10" letter-spacing="1.4" fill="{PALETTE["dim"]}">CORE // MODULE_01</text>
    <path d="M 760 88 L 810 88 L 840 118 L 890 118" fill="none" stroke="{PALETTE["ruby"]}" stroke-width="1.6"/>
    <path d="M 745 134 L 795 134 L 820 160 L 885 160" fill="none" stroke="{PALETTE["rose"]}" stroke-width="1.3" opacity="0.75"/>
    <path d="M 775 176 L 855 176" fill="none" stroke="{PALETTE["amber"]}" stroke-width="1.3" opacity="0.8"/>
    <polygon points="845,78 866,78 876,90 855,112 834,90" fill="{PALETTE["ruby"]}" fill-opacity="0.16" stroke="{PALETTE["rose"]}" stroke-width="1.4"/>
    {node_circles}
    <text x="720" y="186" font-family="{FONT_MONO}" font-size="10" letter-spacing="1" fill="{PALETTE["muted"]}">{focus[:28]}</text>
  </g>

  <!-- Stack chips -->
  {"".join(chip_elems)}

  {corner_brackets(2, 2, width - 4, height - 4, 18, 28)}
</svg>
"""


def render_circuit_svg(
    cfg: dict[str, Any],
    weeks: list[list[dict[str, Any]]],
    total: int,
    is_live: bool,
) -> str:
    width, height = 960, 364
    metrics = compute_metrics(weeks)
    weekly_totals = [sum(day["count"] for day in week) for week in weeks]
    max_week = max(weekly_totals) if weekly_totals and max(weekly_totals) > 0 else 1

    # Waveform coordinates
    wave_x0, wave_y0 = 44, 90
    wave_w, wave_h = 872, 114
    step_x = wave_w / max(1, len(weekly_totals) - 1)

    pts: list[tuple[float, float, int]] = []
    for idx, wt in enumerate(weekly_totals):
        px = wave_x0 + idx * step_x
        ratio = wt / max_week
        py = wave_y0 + wave_h - (ratio * (wave_h - 14)) - 4
        pts.append((px, py, wt))

    # Build smooth cubic Bezier path for signal waveform
    if pts:
        line_cmds = [f"M {pts[0][0]:.1f},{pts[0][1]:.1f}"]
        for i in range(1, len(pts)):
            x0, y0, _ = pts[i - 1]
            x1, y1, _ = pts[i]
            mx = (x0 + x1) / 2.0
            line_cmds.append(f"C {mx:.1f},{y0:.1f} {mx:.1f},{y1:.1f} {x1:.1f},{y1:.1f}")
        wave_path = " ".join(line_cmds)
        area_path = (
            f"{wave_path} L {pts[-1][0]:.1f},{wave_y0 + wave_h} "
            f"L {pts[0][0]:.1f},{wave_y0 + wave_h} Z"
        )
    else:
        wave_path = f"M {wave_x0},{wave_y0 + wave_h} L {wave_x0 + wave_w},{wave_y0 + wave_h}"
        area_path = ""

    # Circuit vertical drop-lines & glowing nodes on peaks
    peak_nodes = []
    for idx, (px, py, wt) in enumerate(pts):
        if wt >= max(1, int(max_week * 0.55)):
            peak_nodes.append(
                f'<line x1="{px:.1f}" y1="{py:.1f}" x2="{px:.1f}" y2="{wave_y0 + wave_h}" '
                f'stroke="{PALETTE["ruby"]}" stroke-width="0.9" stroke-dasharray="2,3" opacity="0.55"/>'
            )
            peak_nodes.append(
                f'<circle cx="{px:.1f}" cy="{py:.1f}" r="3.4" fill="{PALETTE["bg"]}" '
                f'stroke="{PALETTE["rose"]}" stroke-width="1.6"/>'
            )
        elif wt > 0 and idx % 4 == 0:
            peak_nodes.append(
                f'<circle cx="{px:.1f}" cy="{py:.1f}" r="2.1" fill="{PALETTE["ruby"]}" opacity="0.85"/>'
            )

    # 53x7 micro-LED circuit matrix underneath waveform
    mat_x0, mat_y0 = 44, 238
    cell = 10
    gap_x = 16.57
    gap_y = 12.0
    level_colors = [
        "#161d2b",
        "#4c1124",
        "#881337",
        "#be123c",
        "#fb7185",
    ]
    matrix_cells = []
    circuit_links = []
    for w_idx, week in enumerate(weeks):
        cx = mat_x0 + w_idx * gap_x
        prev_hot_y: float | None = None
        for d_idx, day in enumerate(week[:7]):
            cy = mat_y0 + d_idx * gap_y
            lvl = day["level"]
            fill = level_colors[lvl]
            stroke = PALETTE["ruby"] if lvl >= 3 else PALETTE["border"]
            sw = "0.8" if lvl >= 3 else "0.5"
            matrix_cells.append(
                f'<rect x="{cx:.1f}" y="{cy:.1f}" width="{cell}" height="8" rx="1.5" '
                f'fill="{fill}" stroke="{stroke}" stroke-width="{sw}"/>'
            )
            if lvl >= 3:
                center_x = cx + cell / 2
                center_y = cy + 4
                if prev_hot_y is not None:
                    circuit_links.append(
                        f'<line x1="{center_x:.1f}" y1="{prev_hot_y:.1f}" '
                        f'x2="{center_x:.1f}" y2="{center_y:.1f}" '
                        f'stroke="{PALETTE["rose"]}" stroke-width="0.9" opacity="0.5"/>'
                    )
                prev_hot_y = center_y

    # Horizontal wave reference lines
    ref_lines = []
    for frac in (0.25, 0.5, 0.75):
        ry = wave_y0 + wave_h * frac
        ref_lines.append(
            f'<line x1="{wave_x0}" y1="{ry:.1f}" x2="{wave_x0 + wave_w}" y2="{ry:.1f}" '
            f'stroke="{PALETTE["grid"]}" stroke-width="1" stroke-dasharray="4,4"/>'
        )

    sync_label = "LIVE TELEMETRY // SYNCED" if is_live else "SIGNAL PREVIEW // RUN ACTION TO SYNC LIVE DATA"
    sync_color = PALETTE["emerald"] if is_live else PALETTE["amber"]
    timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

    # Legend swatches
    legend_elems = []
    lx = 770
    for idx, lcol in enumerate(level_colors):
        legend_elems.append(
            f'<rect x="{lx + idx * 16}" y="334" width="11" height="8" rx="1.5" '
            f'fill="{lcol}" stroke="{PALETTE["border"]}" stroke-width="0.6"/>'
        )

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-label="52-Week Contribution Circuit and Signal Waveform">
  <defs>
    <linearGradient id="waveArea" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="{PALETTE["ruby"]}" stop-opacity="0.38"/>
      <stop offset="100%" stop-color="{PALETTE["ruby"]}" stop-opacity="0.02"/>
    </linearGradient>
    <linearGradient id="waveStroke" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="{PALETTE["ruby_soft"]}"/>
      <stop offset="50%" stop-color="{PALETTE["ruby"]}"/>
      <stop offset="100%" stop-color="{PALETTE["rose"]}"/>
    </linearGradient>
    <pattern id="circuitGrid" width="24" height="24" patternUnits="userSpaceOnUse">
      <path d="M 24 0 L 0 0 0 24" fill="none" stroke="{PALETTE["grid"]}" stroke-width="0.7"/>
    </pattern>
  </defs>

  <polygon points="{chamfer_points(2, 2, width - 4, height - 4, 16)}" fill="{PALETTE["bg"]}" stroke="{PALETTE["border"]}" stroke-width="1.2"/>
  <polygon points="{chamfer_points(10, 10, width - 20, height - 20, 12)}" fill="url(#circuitGrid)" opacity="0.5"/>

  <!-- Top Telemetry Header -->
  <rect x="20" y="18" width="{width - 40}" height="28" rx="3" fill="{PALETTE["panel"]}" stroke="{PALETTE["border"]}" stroke-width="1"/>
  <circle cx="36" cy="32" r="3.5" fill="{sync_color}"/>
  <text x="48" y="36" font-family="{FONT_MONO}" font-size="11" font-weight="600" letter-spacing="1.3" fill="{PALETTE["text"]}">CONTRIBUTION CIRCUIT // 52-WEEK SIGNAL</text>
  <text x="922" y="36" text-anchor="end" font-family="{FONT_MONO}" font-size="10.5" letter-spacing="1.1" fill="{sync_color}">{sync_label}</text>

  <!-- Stat Readout Strip -->
  <g font-family="{FONT_MONO}">
    <text x="44" y="72" font-size="10" letter-spacing="1.2" fill="{PALETTE["dim"]}">TOTAL SIGNALS</text>
    <text x="148" y="72" font-size="13" font-weight="700" fill="{PALETTE["rose"]}">{total}</text>

    <text x="240" y="72" font-size="10" letter-spacing="1.2" fill="{PALETTE["dim"]}">ACTIVE DAYS</text>
    <text x="332" y="72" font-size="13" font-weight="700" fill="{PALETTE["text"]}">{metrics["active_days"]}</text>

    <text x="414" y="72" font-size="10" letter-spacing="1.2" fill="{PALETTE["dim"]}">CURRENT STREAK</text>
    <text x="530" y="72" font-size="13" font-weight="700" fill="{PALETTE["emerald"]}">{metrics["current_streak"]}d</text>

    <text x="610" y="72" font-size="10" letter-spacing="1.2" fill="{PALETTE["dim"]}">BEST STREAK</text>
    <text x="706" y="72" font-size="13" font-weight="700" fill="{PALETTE["amber"]}">{metrics["best_streak"]}d</text>

    <text x="786" y="72" font-size="10" letter-spacing="1.2" fill="{PALETTE["dim"]}">PEAK WEEK</text>
    <text x="916" y="72" text-anchor="end" font-size="13" font-weight="700" fill="{PALETTE["text"]}">{metrics["peak_week"]}</text>
  </g>

  <!-- Waveform Oscilloscope Panel -->
  <rect x="32" y="84" width="896" height="126" rx="4" fill="{PALETTE["panel"]}" fill-opacity="0.72" stroke="{PALETTE["border"]}" stroke-width="1"/>
  {"".join(ref_lines)}
  <line x1="{wave_x0}" y1="{wave_y0 + wave_h}" x2="{wave_x0 + wave_w}" y2="{wave_y0 + wave_h}" stroke="{PALETTE["border"]}" stroke-width="1"/>
  {f'<path d="{area_path}" fill="url(#waveArea)"/>' if area_path else ''}
  <path d="{wave_path}" fill="none" stroke="url(#waveStroke)" stroke-width="2.2" stroke-linecap="round"/>
  {"".join(peak_nodes)}

  <!-- 53x7 Circuit Matrix -->
  <text x="44" y="229" font-family="{FONT_MONO}" font-size="9.5" letter-spacing="1.3" fill="{PALETTE["dim"]}">PCB ACTIVITY MATRIX // 53 WEEKS x 7 DAYS</text>
  {"".join(circuit_links)}
  {"".join(matrix_cells)}

  <!-- Footer legend -->
  <text x="44" y="342" font-family="{FONT_MONO}" font-size="10" fill="{PALETTE["dim"]}">UPDATED {timestamp}</text>
  <text x="760" y="342" text-anchor="end" font-family="{FONT_MONO}" font-size="10" fill="{PALETTE["dim"]}">LESS</text>
  {"".join(legend_elems)}
  <text x="858" y="342" font-family="{FONT_MONO}" font-size="10" fill="{PALETTE["dim"]}">MORE</text>

  {corner_brackets(2, 2, width - 4, height - 4, 16, 22)}
</svg>
"""


def render_footer_svg(cfg: dict[str, Any]) -> str:
    width, height = 960, 56
    username = escape(cfg.get("username", "muballigh-faraz").upper())
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-label="End of Transmission Footer">
  <polygon points="{chamfer_points(2, 2, width - 4, height - 4, 12)}" fill="{PALETTE["bg"]}" stroke="{PALETTE["border"]}" stroke-width="1.1"/>
  <line x1="28" y1="28" x2="290" y2="28" stroke="{PALETTE["border"]}" stroke-width="1"/>
  <circle cx="298" cy="28" r="3" fill="{PALETTE["ruby"]}"/>
  <text x="480" y="32" text-anchor="middle" font-family="{FONT_MONO}" font-size="11" letter-spacing="1.8" fill="{PALETTE["muted"]}">END OF TRANSMISSION // {username}</text>
  <circle cx="662" cy="28" r="3" fill="{PALETTE["ruby"]}"/>
  <line x1="670" y1="28" x2="932" y2="28" stroke="{PALETTE["border"]}" stroke-width="1"/>
  {corner_brackets(2, 2, width - 4, height - 4, 12, 18)}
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
            weeks, total, is_live = fetch_contributions(username, token)
        except (urllib.error.URLError, RuntimeError, KeyError, json.JSONDecodeError) as exc:
            print(f"Warning: live fetch failed ({exc}); falling back to preview signal.")
            weeks, total, is_live = build_preview_contributions()
    else:
        weeks, total, is_live = build_preview_contributions()

    (ASSETS_DIR / "header-hud.svg").write_text(render_header_svg(cfg), encoding="utf-8")
    (ASSETS_DIR / "contribution-circuit.svg").write_text(
        render_circuit_svg(cfg, weeks, total, is_live), encoding="utf-8"
    )
    (ASSETS_DIR / "footer-hud.svg").write_text(render_footer_svg(cfg), encoding="utf-8")
    print(f"Generated HUD SVGs in {ASSETS_DIR} (live={is_live}, total={total})")


if __name__ == "__main__":
    main()
