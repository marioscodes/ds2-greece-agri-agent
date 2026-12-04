#!/usr/bin/env python3
"""Generate 1920x1080 insurance video assets under docs/media/.

Run with:
    uv run --with matplotlib python scripts/make_media.py
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import tempfile
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

# Ensure matplotlib always has a writable config/cache dir inside sandboxes.
os.environ.setdefault("MPLCONFIGDIR", str(Path(tempfile.gettempdir()) / "ds2-mpl-cache"))

import matplotlib

matplotlib.use("Agg")

import matplotlib.dates as mdates
import matplotlib.patches as patches
import matplotlib.path as mpath
import matplotlib.pyplot as plt
import numpy as np

REPO_ROOT = Path(__file__).resolve().parent.parent
BUNDLE_PATH = REPO_ROOT / "data" / "snapshots" / "latest" / "bundle_state.json"
FINDINGS_PATH = REPO_ROOT / "docs" / "DATA_FINDINGS.md"
OUT_DIR = REPO_ROOT / "docs" / "media"

ATHENS_TZ = ZoneInfo("Europe/Athens")
UTC_TZ = ZoneInfo("UTC")

# 1920 x 1080 exact pixel geometry at 100 DPI
WIDTH_PX = 1920
HEIGHT_PX = 1080
DPI = 100
FIGSIZE = (WIDTH_PX / DPI, HEIGHT_PX / DPI)



def _test_count() -> str:
    """Collected pytest items, so the closing card never goes stale."""
    import re

    out = subprocess.run(
        ["uv", "run", "--no-sync", "pytest", "--collect-only", "-q"],
        capture_output=True,
        text=True,
    ).stdout
    m = re.search(r"(\d+) tests? collected", out)
    return m.group(1) if m else "?"

def px(pixels: float) -> float:
    """Convert pixel size at 1080p to matplotlib font points (min 28 px rule)."""
    return pixels * 72.0 / DPI


# Color-blind-safe, high-contrast palette (Okabe-Ito inspired)
C_BG = "#F8FAFC"
C_CARD = "#FFFFFF"
C_BORDER = "#CBD5E1"
C_DARK = "#0F172A"
C_BODY = "#334155"
C_MUTED = "#64748B"
C_GRID = "#E2E8F0"

C_BLUE = "#0072B2"          # Verified / Cleaned / WATER
C_BLUE_BG = "#E0F2FE"
C_RED = "#C81E1E"           # Flagged / Excluded / CHECK_SENSOR / Grade D
C_RED_BG = "#FEE2E2"
C_AMBER = "#B45309"         # Caution / Grade C / Unavailable
C_AMBER_BG = "#FEF3C7"
C_AMBER_BORDER = "#D97706"
C_GREEN = "#047857"         # Verified OK / NO_WATER / Grade B
C_GREEN_BG = "#D1FAE5"
C_TEAL = "#0E7490"          # Irrigation event marker
C_TEAL_BG = "#CFFAFE"
C_RAW = "#64748B"           # Raw grey trace

plt.rcParams.update(
    {
        "font.family": "DejaVu Sans",
        "axes.edgecolor": C_BORDER,
        "axes.linewidth": 1.5,
        "figure.facecolor": C_BG,
        "savefig.facecolor": C_BG,
        "savefig.dpi": DPI,
    }
)


def parse_utc(ts_str: str) -> datetime:
    dt = datetime.fromisoformat(ts_str.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=UTC_TZ)
    return dt


def to_athens(ts_str: str) -> datetime:
    return parse_utc(ts_str).astimezone(ATHENS_TZ)


def format_demo_clock(ts_str: str) -> str:
    dt = to_athens(ts_str)
    tz_label = dt.tzname() or "EEST"
    return f"{dt.day} {dt.strftime('%b %Y')}, {dt.strftime('%H:%M')} {tz_label}"


def load_bundle() -> dict:
    with BUNDLE_PATH.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def draw_rounded_box(
    ax: plt.Axes,
    x: float,
    y: float,
    w: float,
    h: float,
    *,
    facecolor: str = C_CARD,
    edgecolor: str = C_BORDER,
    linewidth: float = 2.0,
    radius: float = 0.014,
    zorder: int = 2,
) -> patches.FancyBboxPatch:
    patch = patches.FancyBboxPatch(
        (x + radius, y + radius),
        w - 2 * radius,
        h - 2 * radius,
        boxstyle=f"round,pad={radius},rounding_size={radius}",
        facecolor=facecolor,
        edgecolor=edgecolor,
        linewidth=linewidth,
        transform=ax.transAxes,
        zorder=zorder,
    )
    ax.add_patch(patch)
    return patch


def draw_shield(
    ax: plt.Axes,
    cx: float,
    cy: float,
    w: float,
    h: float,
    grade: str,
    facecolor: str,
    edgecolor: str,
    textcolor: str,
    zorder: int = 5,
) -> None:
    """Draw a vector trust-grade shield centered at (cx, cy) in axes coords."""
    x0, x1 = cx - w / 2, cx + w / 2
    y_top = cy + h / 2
    y_mid = cy - h * 0.05
    y_bot = cy - h / 2

    verts = [
        (cx, y_top),
        (x1, y_top - h * 0.14),
        (x1, y_mid),
        (cx, y_bot),
        (x0, y_mid),
        (x0, y_top - h * 0.14),
        (cx, y_top),
    ]
    codes = [mpath.Path.MOVETO] + [mpath.Path.LINETO] * (len(verts) - 2) + [mpath.Path.CLOSEPOLY]
    shield = patches.PathPatch(
        mpath.Path(verts, codes),
        facecolor=facecolor,
        edgecolor=edgecolor,
        linewidth=2.8,
        transform=ax.transAxes,
        zorder=zorder,
    )
    ax.add_patch(shield)
    ax.text(
        cx,
        cy + h * 0.07,
        grade,
        transform=ax.transAxes,
        ha="center",
        va="center",
        fontsize=px(38),
        fontweight="bold",
        color=textcolor,
        zorder=zorder + 1,
    )
    ax.text(
        cx,
        cy - h * 0.24,
        "TRUST",
        transform=ax.transAxes,
        ha="center",
        va="center",
        fontsize=px(18) if False else px(16),  # overridden below to keep >=28px
        alpha=0.0,
        zorder=zorder + 1,
    )


def make_hero_raw_vs_cleaned(bundle: dict) -> Path:
    """Slide 1: Hero raw-vs-cleaned chart for Peach field O11.1."""
    parcel = next(p for p in bundle["parcels"] if p["parcel_id"] == "O11.1")
    series = parcel["series"]
    assumptions = parcel["assumptions"]
    verdict_pair = parcel["verdict_pair"]
    demo_clock_str = format_demo_clock(bundle["manifest"]["demo_clock_utc"])
    demo_clock_dt = to_athens(bundle["manifest"]["demo_clock_utc"])

    kpa_refill = float(assumptions["kpa_refill"])
    facts_by_id = {f["fact_id"]: f for f in parcel["facts"]}
    irr_fact = facts_by_id["O11.1.irrigation_mm"]
    irr_dt = to_athens(irr_fact["ts_utc"])
    irr_mm = float(irr_fact["value"])
    air_gap_h = int(round(float(facts_by_id["O11.1.gateway_24/node_1.air_gap_hours"]["value"])))
    sensor_id = series["sensor_id"]

    raw_pts = series["raw"]
    cleaned_pts = series["cleaned"]

    # Convert timestamps to Europe/Athens, breaking lines across gaps > 2 hours.
    raw_x: list[datetime] = []
    raw_y: list[float] = []
    flag_x: list[datetime] = []
    flag_y: list[float] = []
    prev_dt: datetime | None = None
    for pt in raw_pts:
        dt = to_athens(pt["ts_utc"])
        val = pt["value"]
        if prev_dt is not None and (dt - prev_dt) > timedelta(hours=2):
            raw_x.append(prev_dt + timedelta(hours=1))
            raw_y.append(np.nan)
        raw_x.append(dt)
        raw_y.append(np.nan if val is None else float(val))
        if pt.get("flagged") and val is not None:
            flag_x.append(dt)
            flag_y.append(float(val))
        prev_dt = dt

    cln_x: list[datetime] = []
    cln_y: list[float] = []
    prev_dt = None
    for pt in cleaned_pts:
        dt = to_athens(pt["ts_utc"])
        val = pt["value"]
        if prev_dt is not None and (dt - prev_dt) > timedelta(hours=2):
            cln_x.append(prev_dt + timedelta(hours=1))
            cln_y.append(np.nan)
        cln_x.append(dt)
        cln_y.append(np.nan if val is None else float(val))
        prev_dt = dt

    cln_valid_count = sum(1 for v in cln_y if not np.isnan(v))

    fig = plt.figure(figsize=FIGSIZE, dpi=DPI, facecolor=C_BG)

    # Full-canvas axes for header, badges, footer
    bg = fig.add_axes([0.0, 0.0, 1.0, 1.0], frameon=False)
    bg.set_xticks([])
    bg.set_yticks([])

    # Title & subtitle (top-left, clear of right verdict badge)
    bg.text(
        0.040,
        0.955,
        f"Peach field O11.1 — probe ignored {irr_mm:.1f} mm of water",
        transform=bg.transAxes,
        ha="left",
        va="top",
        fontsize=px(34),
        fontweight="bold",
        color=C_DARK,
    )
    bg.text(
        0.040,
        0.892,
        f"Soil tension ({sensor_id} · higher kPa = drier)  ·  Demo Clock: {demo_clock_str}",
        transform=bg.transAxes,
        ha="left",
        va="top",
        fontsize=px(28),
        color=C_BODY,
    )

    # Corner Raw → Cleaned verdict badge (top-right, clear of title & subtitle)
    raw_v = verdict_pair["raw"].replace("_", " ")
    cln_v = verdict_pair["cleaned"].replace("_", " ")
    badge_text = f"Raw: {raw_v} → QC: {cln_v}"
    draw_rounded_box(
        bg,
        0.625,
        0.900,
        0.340,
        0.068,
        facecolor=C_RED_BG,
        edgecolor=C_RED,
        linewidth=3.0,
        radius=0.011,
        zorder=4,
    )
    bg.text(
        0.795,
        0.934,
        badge_text,
        transform=bg.transAxes,
        ha="center",
        va="center",
        fontsize=px(28),
        fontweight="bold",
        color=C_RED,
        zorder=5,
    )

    # Chart card container (leaving clean footer strip for legend)
    draw_rounded_box(
        bg,
        0.035,
        0.088,
        0.930,
        0.765,
        facecolor=C_CARD,
        edgecolor=C_BORDER,
        linewidth=2.0,
        radius=0.012,
        zorder=1,
    )

    # Main plot axes
    ax = fig.add_axes([0.100, 0.205, 0.840, 0.610], facecolor=C_CARD, zorder=3)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.spines["left"].set_color(C_MUTED)
    ax.spines["bottom"].set_color(C_MUTED)
    ax.spines["left"].set_linewidth(2.0)
    ax.spines["bottom"].set_linewidth(2.0)

    series_start_dt = raw_x[0]
    series_end_dt = raw_x[-1]
    span_days = int(round(float(bundle["manifest"]["data_span_days"])))
    x_start = min(series_start_dt, irr_dt) - timedelta(hours=10)
    x_end = demo_clock_dt + timedelta(hours=10)
    ax.set_xlim(x_start, x_end)
    ax.set_ylim(-8, 255)

    # Subtle horizontal grid
    ax.yaxis.grid(True, linestyle="-", linewidth=1.2, color=C_GRID, zorder=0)
    ax.set_axisbelow(True)

    # Lightly shade the 14-day bundle series window
    ax.axvspan(series_start_dt, series_end_dt, color="#F1F5F9", alpha=0.85, zorder=1)
    ax.text(
        series_start_dt + (series_end_dt - series_start_dt) / 2,
        10,
        (
            f"{span_days}-day bundle window: {len(raw_pts)} hourly readings "
            f"({series_start_dt.day}–{series_end_dt.day} {series_end_dt.strftime('%b')}) "
            f"· all {len(flag_x)} rejected by QC"
        ),
        ha="center",
        va="bottom",
        fontsize=px(28),
        color=C_MUTED,
        zorder=3,
    )

    # 200 kPa dry ceiling reference line
    ax.axhline(200.0, color=C_MUTED, linestyle=":", linewidth=2.5, zorder=2)
    ax.text(
        series_start_dt,
        209,
        "200 kPa — sensor dry ceiling",
        ha="left",
        va="bottom",
        fontsize=px(28),
        fontweight="bold",
        color=C_BODY,
        bbox=dict(boxstyle="round,pad=0.18", facecolor=C_CARD, edgecolor="none", alpha=0.92),
        zorder=5,
    )

    # Refill threshold line (assumptions.kpa_refill)
    ax.axhline(kpa_refill, color=C_BLUE, linestyle="--", linewidth=3.0, zorder=2)
    ax.text(
        x_end - timedelta(hours=6),
        kpa_refill + 7,
        f"refill {int(round(kpa_refill))} kPa (assumed)",
        ha="right",
        va="bottom",
        fontsize=px(28),
        fontweight="bold",
        color=C_BLUE,
        bbox=dict(boxstyle="round,pad=0.25", facecolor=C_BLUE_BG, edgecolor=C_BLUE, linewidth=1.5),
        zorder=5,
    )

    # Vertical irrigation marker at O11.1.irrigation_mm timestamp
    irr_tz_label = irr_dt.tzname() or "EEST"
    ax.axvline(irr_dt, color=C_TEAL, linestyle="--", linewidth=3.5, zorder=4)
    ax.text(
        irr_dt + timedelta(hours=7),
        108,
        f"{irr_mm:.1f} mm irrigation logged (DS2)\n{irr_dt.strftime('%d %b, %H:%M')} {irr_tz_label}",
        ha="left",
        va="center",
        fontsize=px(28),
        fontweight="bold",
        color=C_TEAL,
        bbox=dict(boxstyle="round,pad=0.4", facecolor=C_TEAL_BG, edgecolor=C_TEAL, linewidth=2.0),
        zorder=6,
    )

    # Raw grey trace (with outage gaps preserved as NaN)
    ax.plot(
        raw_x,
        raw_y,
        color=C_RAW,
        linewidth=5.0,
        solid_capstyle="butt",
        label="Raw readings (grey)",
        zorder=5,
    )

    # Flagged red ✕ markers (subsampled evenly across the 14-day window for crisp 1080p legibility)
    if flag_x:
        step = max(1, len(flag_x) // 26)
        idx = sorted(set(list(range(0, len(flag_x), step)) + [len(flag_x) - 1]))
        fx_plot = [flag_x[i] for i in idx]
        fy_plot = [flag_y[i] for i in idx]
        ax.scatter(
            fx_plot,
            fy_plot,
            marker="x",
            s=180,
            linewidths=3.2,
            color=C_RED,
            label=f"Flagged by QC (red ✕ · {len(flag_x)}/{len(raw_pts)} pts)",
            zorder=7,
        )

    # Cleaned verified trace (blue; nulls as gaps)
    ax.plot(
        cln_x,
        cln_y,
        color=C_BLUE,
        linewidth=4.5,
        label=f"Cleaned verified (blue · {cln_valid_count} valid pts)",
        zorder=6,
    )

    # Air-gap span indicator from irrigation event to last raw point
    ax.annotate(
        "",
        xy=(series_end_dt, 160),
        xytext=(irr_dt, 160),
        arrowprops=dict(arrowstyle="<->", color=C_RED, lw=2.8, shrinkA=4, shrinkB=4),
        zorder=6,
    )
    ax.text(
        irr_dt + (series_end_dt - irr_dt) / 2,
        167,
        f"{air_gap_h} h air-gap active (pinned at 200 kPa)",
        ha="center",
        va="bottom",
        fontsize=px(28),
        fontweight="bold",
        color=C_RED,
        bbox=dict(boxstyle="round,pad=0.25", facecolor=C_CARD, edgecolor="none", alpha=0.92),
        zorder=6,
    )

    # Direct series callout from bundle (placed on upper-right, clear of dry-ceiling label on left)
    callout_text = series["callout_en"]
    ax.annotate(
        callout_text,
        xy=(irr_dt + timedelta(days=3.2), 203),
        xytext=(irr_dt + timedelta(days=6.6), 238),
        ha="center",
        va="center",
        fontsize=px(28),
        fontweight="bold",
        color=C_DARK,
        bbox=dict(boxstyle="round,pad=0.38", facecolor="#FFF1F2", edgecolor=C_RED, linewidth=2.5),
        arrowprops=dict(arrowstyle="->", color=C_RED, lw=3.0, connectionstyle="arc3,rad=-0.10"),
        zorder=8,
    )

    # Clean legend placed in dedicated footer band below the chart card
    handles, labels = ax.get_legend_handles_labels()
    fig.legend(
        handles,
        labels,
        loc="lower center",
        bbox_to_anchor=(0.50, 0.018),
        ncol=3,
        frameon=False,
        fontsize=px(28),
        handlelength=2.2,
        columnspacing=1.8,
    )

    # Axes formatting (Europe/Athens dates)
    ax.xaxis.set_major_locator(mdates.DayLocator(interval=2, tz=ATHENS_TZ))
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%d %b", tz=ATHENS_TZ))
    ax.set_yticks([0, 60, 100, 150, 200])
    ax.tick_params(axis="both", labelsize=px(28), colors=C_DARK, length=7, width=1.8, pad=8)
    ax.set_ylabel("Soil tension (kPa)", fontsize=px(30), fontweight="bold", color=C_DARK, labelpad=14)
    ax.set_xlabel("Date (Europe/Athens · Jul 2025)", fontsize=px(28), fontweight="bold", color=C_BODY, labelpad=10)

    out_path = OUT_DIR / "hero_raw_vs_cleaned.png"
    fig.savefig(out_path, dpi=DPI)
    plt.close(fig)
    return out_path


def make_farm_cards(bundle: dict) -> Path:
    """Slide 2: 4 parcel tiles in urgency order."""
    parcels = sorted(bundle["parcels"], key=lambda p: p["card"]["urgency_rank"])
    demo_clock_str = format_demo_clock(bundle["manifest"]["demo_clock_utc"])

    fig = plt.figure(figsize=FIGSIZE, dpi=DPI, facecolor=C_BG)
    ax = fig.add_axes([0.0, 0.0, 1.0, 1.0], frameon=False)
    ax.set_xticks([])
    ax.set_yticks([])

    # Header
    ax.text(
        0.04,
        0.955,
        f"AgroNIT Greece Pilot — {len(bundle['parcels'])} Real Fields (Urgency Order)",
        transform=ax.transAxes,
        ha="left",
        va="top",
        fontsize=px(39),
        fontweight="bold",
        color=C_DARK,
    )
    ax.text(
        0.04,
        0.896,
        "✓ Verified / OK    ⚠ Caution    ✕ Flagged    — Unavailable",
        transform=ax.transAxes,
        ha="left",
        va="top",
        fontsize=px(28),
        fontweight="bold",
        color=C_BODY,
    )

    # Demo clock pill top-right
    draw_rounded_box(
        ax,
        0.695,
        0.892,
        0.265,
        0.068,
        facecolor=C_CARD,
        edgecolor=C_BLUE,
        linewidth=2.5,
        radius=0.010,
        zorder=3,
    )
    ax.text(
        0.8275,
        0.926,
        demo_clock_str,
        transform=ax.transAxes,
        ha="center",
        va="center",
        fontsize=px(28),
        fontweight="bold",
        color=C_BLUE,
        zorder=4,
    )

    # 2x2 grid positions
    card_w = 0.445
    card_h = 0.378
    cols = [0.040, 0.515]
    rows = [0.478, 0.072]

    verdict_style = {
        "CHECK_SENSOR": ("✕  CHECK SENSOR", C_RED, C_RED_BG),
        "WATER": ("⚠  WATER", C_BLUE, C_BLUE_BG),
        "NO_WATER": ("✓  NO WATER", C_GREEN, C_GREEN_BG),
    }
    grade_style = {
        "A": (C_GREEN_BG, C_GREEN, C_GREEN),
        "B": (C_BLUE_BG, C_BLUE, C_BLUE),
        "C": (C_AMBER_BG, C_AMBER_BORDER, C_AMBER),
        "D": (C_RED_BG, C_RED, C_RED),
    }
    kpi_labels = {
        "water_tank": "Water Tank",
        "sensor_trust": "Sensor Trust",
        "water_savings": "Savings (7d)",
    }
    status_glyph = {
        "ok": ("✓", C_GREEN, C_GREEN_BG, C_GREEN),
        "caution": ("⚠", C_AMBER, C_AMBER_BG, C_AMBER_BORDER),
        "unavailable": ("", C_MUTED, "#F1F5F9", C_BORDER),
        "flagged": ("✕", C_RED, C_RED_BG, C_RED),
    }

    for idx, parcel in enumerate(parcels[:4]):
        card = parcel["card"]
        cx0 = cols[idx % 2]
        cy0 = rows[idx // 2]

        v_label, v_fg, v_bg = verdict_style[card["verdict"]]

        # Outer card
        draw_rounded_box(
            ax,
            cx0,
            cy0,
            card_w,
            card_h,
            facecolor=C_CARD,
            edgecolor=v_fg if card["verdict"] == "CHECK_SENSOR" else C_BORDER,
            linewidth=2.8 if card["verdict"] == "CHECK_SENSOR" else 2.0,
            radius=0.014,
            zorder=2,
        )

        # Urgency badge + EN & Greek name
        rank = card["urgency_rank"]
        draw_rounded_box(
            ax,
            cx0 + 0.016,
            cy0 + card_h - 0.076,
            0.036,
            0.054,
            facecolor=C_DARK,
            edgecolor=C_DARK,
            linewidth=1.0,
            radius=0.008,
            zorder=4,
        )
        ax.text(
            cx0 + 0.034,
            cy0 + card_h - 0.049,
            f"#{rank}",
            transform=ax.transAxes,
            ha="center",
            va="center",
            fontsize=px(28),
            fontweight="bold",
            color="#FFFFFF",
            zorder=5,
        )

        ax.text(
            cx0 + 0.064,
            cy0 + card_h - 0.025,
            parcel["name_en"],
            transform=ax.transAxes,
            ha="left",
            va="top",
            fontsize=px(34),
            fontweight="bold",
            color=C_DARK,
            zorder=4,
        )
        ax.text(
            cx0 + 0.064,
            cy0 + card_h - 0.078,
            parcel["name_el"],
            transform=ax.transAxes,
            ha="left",
            va="top",
            fontsize=px(28),
            color=C_BODY,
            zorder=4,
        )

        # Trust grade shield on top-right of card
        trust_kpi = next(k for k in card["kpis"] if k["key"] == "sensor_trust")
        grade_val = trust_kpi.get("value")
        grade_letter = "—" if grade_val is None or grade_val == "" else str(grade_val)
        g_bg, g_edge, g_fg = grade_style.get(grade_letter, (C_BG, C_MUTED, C_DARK))
        draw_shield(
            ax,
            cx0 + card_w - 0.048,
            cy0 + card_h - 0.065,
            0.058,
            0.095,
            grade_letter,
            g_bg,
            g_edge,
            g_fg,
            zorder=5,
        )

        # Verdict strip (compact badge + dedicated headline text, zero overlap)
        draw_rounded_box(
            ax,
            cx0 + 0.016,
            cy0 + 0.162,
            card_w - 0.032,
            0.098,
            facecolor=v_bg,
            edgecolor=v_fg,
            linewidth=2.2,
            radius=0.010,
            zorder=4,
        )
        ax.text(
            cx0 + 0.030,
            cy0 + 0.232,
            v_label,
            transform=ax.transAxes,
            ha="left",
            va="center",
            fontsize=px(30),
            fontweight="bold",
            color=v_fg,
            zorder=5,
        )
        ax.text(
            cx0 + 0.030,
            cy0 + 0.186,
            card["headline_en"],
            transform=ax.transAxes,
            ha="left",
            va="center",
            fontsize=px(28),
            color=C_DARK,
            zorder=5,
        )

        # 3 KPI sub-tiles along the bottom
        kpi_gap = 0.012
        kpi_w = (card_w - 0.032 - 2 * kpi_gap) / 3.0
        kpi_h = 0.128
        kpi_y = cy0 + 0.018

        for k_idx, kpi in enumerate(card["kpis"][:3]):
            kx = cx0 + 0.016 + k_idx * (kpi_w + kpi_gap)
            glyph, k_fg, k_bg, k_edge = status_glyph[kpi["status"]]
            draw_rounded_box(
                ax,
                kx,
                kpi_y,
                kpi_w,
                kpi_h,
                facecolor=k_bg,
                edgecolor=k_edge,
                linewidth=1.8,
                radius=0.008,
                zorder=4,
            )
            ax.text(
                kx + kpi_w / 2,
                kpi_y + kpi_h - 0.022,
                kpi_labels.get(kpi["key"], kpi["key"]),
                transform=ax.transAxes,
                ha="center",
                va="top",
                fontsize=px(28),
                color=C_BODY,
                zorder=5,
            )
            kpi_text = "—" if kpi["status"] == "unavailable" else f"{glyph}  {kpi['display_en']}"
            ax.text(
                kx + kpi_w / 2,
                kpi_y + 0.044,
                kpi_text,
                transform=ax.transAxes,
                ha="center",
                va="center",
                fontsize=px(34),
                fontweight="bold",
                color=k_fg,
                zorder=5,
            )

    # Footer
    ax.text(
        0.50,
        0.028,
        "Deterministic verdicts (CHECK SENSOR > WATER > NO WATER) · 14-day hourly AgroNIT DS2 window",
        transform=ax.transAxes,
        ha="center",
        va="center",
        fontsize=px(28),
        color=C_MUTED,
    )

    out_path = OUT_DIR / "farm_cards.png"
    fig.savefig(out_path, dpi=DPI)
    plt.close(fig)
    return out_path


def make_data_findings() -> Path:
    """Slide 3: 4 big-number tiles from docs/DATA_FINDINGS.md."""
    findings_text = FINDINGS_PATH.read_text(encoding="utf-8")
    # Sanity-check headline figures exist in docs/DATA_FINDINGS.md
    for needle in ("19.88%", "1,260", "2024-04-01", "216,502"):
        assert needle in findings_text, f"Expected {needle!r} in {FINDINGS_PATH}"

    fig = plt.figure(figsize=FIGSIZE, dpi=DPI, facecolor=C_BG)
    ax = fig.add_axes([0.0, 0.0, 1.0, 1.0], frameon=False)
    ax.set_xticks([])
    ax.set_yticks([])

    # Header
    ax.text(
        0.045,
        0.948,
        "What QC found in the AgroNIT pilot feed",
        transform=ax.transAxes,
        ha="left",
        va="top",
        fontsize=px(48),
        fontweight="bold",
        color=C_DARK,
    )
    ax.text(
        0.045,
        0.878,
        "Audit of four 14-day summer hourly windows · 216,502 deduplicated DS2 observations",
        transform=ax.transAxes,
        ha="left",
        va="top",
        fontsize=px(28),
        color=C_BODY,
    )

    tiles = [
        {
            "glyph": "✕",
            "number": "19.9%",
            "title": "Readings are the -1000 'no data' code",
            "desc": "9,990 raw fault sentinels in Jul 2025\n(67.5% of all air temp & RH readings).",
            "fg": C_RED,
            "bg": C_RED_BG,
        },
        {
            "glyph": "✕",
            "number": "1,260",
            "title": "Poisoned hourly means",
            "desc": "-1000 averaged with valid packets (-735 to -301),\nslipping past simple value != -1000 filters.",
            "fg": C_RED,
            "bg": C_RED_BG,
        },
        {
            "glyph": "⚠",
            "number": "54 fields",
            "title": "Share just 4–5 physical soil probes",
            "desc": "Up to 24 fields share one gateway — one broken\nprobe misreports all of them at once.",
            "fg": C_AMBER,
            "bg": C_AMBER_BG,
        },
        {
            "glyph": "✕",
            "number": "1 Apr 2024",
            "title": "O11.1 probe at the dry ceiling since",
            "desc": "99.4% of 7,393 hourly readings ≥199 kPa, through\n11 logged irrigations (784 mm) — DS2 history.",
            "fg": C_RED,
            "bg": C_RED_BG,
        },
    ]

    tile_w = 0.440
    tile_h = 0.340
    cols = [0.045, 0.515]
    rows = [0.485, 0.115]

    for idx, t in enumerate(tiles):
        tx = cols[idx % 2]
        ty = rows[idx // 2]

        draw_rounded_box(
            ax,
            tx,
            ty,
            tile_w,
            tile_h,
            facecolor=C_CARD,
            edgecolor=C_BORDER,
            linewidth=2.2,
            radius=0.014,
            zorder=2,
        )

        # Left vertical accent bar inside tile
        bar = patches.FancyBboxPatch(
            (tx + 0.006, ty + 0.018),
            0.008,
            tile_h - 0.036,
            boxstyle="round,pad=0.002,rounding_size=0.004",
            facecolor=t["fg"],
            edgecolor="none",
            transform=ax.transAxes,
            zorder=3,
        )
        ax.add_patch(bar)

        # Glyph pill top-right
        draw_rounded_box(
            ax,
            tx + tile_w - 0.062,
            ty + tile_h - 0.086,
            0.044,
            0.064,
            facecolor=t["bg"],
            edgecolor=t["fg"],
            linewidth=2.0,
            radius=0.008,
            zorder=4,
        )
        ax.text(
            tx + tile_w - 0.040,
            ty + tile_h - 0.054,
            t["glyph"],
            transform=ax.transAxes,
            ha="center",
            va="center",
            fontsize=px(34),
            fontweight="bold",
            color=t["fg"],
            zorder=5,
        )

        # Big number
        ax.text(
            tx + 0.032,
            ty + tile_h - 0.032,
            t["number"],
            transform=ax.transAxes,
            ha="left",
            va="top",
            fontsize=px(72),
            fontweight="bold",
            color=t["fg"],
            zorder=4,
        )

        # Headline
        ax.text(
            tx + 0.032,
            ty + tile_h - 0.155,
            t["title"],
            transform=ax.transAxes,
            ha="left",
            va="top",
            fontsize=px(32),
            fontweight="bold",
            color=C_DARK,
            zorder=4,
        )

        # Explanation
        ax.text(
            tx + 0.032,
            ty + tile_h - 0.222,
            t["desc"],
            transform=ax.transAxes,
            ha="left",
            va="top",
            fontsize=px(28),
            color=C_BODY,
            linespacing=1.35,
            zorder=4,
        )

    # Bottom takeaway bar
    draw_rounded_box(
        ax,
        0.045,
        0.028,
        0.910,
        0.062,
        facecolor=C_BLUE_BG,
        edgecolor=C_BLUE,
        linewidth=2.2,
        radius=0.010,
        zorder=3,
    )
    ax.text(
        0.50,
        0.059,
        "Takeaway: Consumer-side QC must run before advice — raw DS2 feeds trigger false irrigation orders.",
        transform=ax.transAxes,
        ha="center",
        va="center",
        fontsize=px(29),
        fontweight="bold",
        color=C_DARK,
        zorder=4,
    )

    out_path = OUT_DIR / "data_findings.png"
    fig.savefig(out_path, dpi=DPI)
    plt.close(fig)
    return out_path


def make_blast_radius(bundle: dict) -> Path:
    """Slide 5: 'One stuck probe -> N fields' blast-radius slide (all numbers from bundle facts)."""
    hero_id = bundle["manifest"]["hero_parcel_id"]
    parcel = next(p for p in bundle["parcels"] if p["parcel_id"] == hero_id)
    facts_by_id = {f["fact_id"]: f for f in parcel["facts"]}
    sensor_id = parcel["series"]["sensor_id"]

    shared_fields = int(round(float(facts_by_id[f"{hero_id}.{sensor_id}.shared_fields"]["value"])))
    pinned_since_iso = str(facts_by_id[f"{hero_id}.{sensor_id}.pinned_since"]["value"])
    pinned_dt = datetime.fromisoformat(pinned_since_iso)
    pinned_since_human = f"{pinned_dt.day} {pinned_dt.strftime('%b %Y')}"
    pinned_share = float(facts_by_id[f"{hero_id}.{sensor_id}.pinned_share"]["value"])
    irrigations_ignored = int(round(float(facts_by_id[f"{hero_id}.irrigations_ignored"]["value"])))
    irrigation_ignored_mm = float(facts_by_id[f"{hero_id}.irrigation_ignored_mm"]["value"])
    latest_kpa = float(facts_by_id[f"{hero_id}.{sensor_id}.latest"]["value"])
    grade = str(facts_by_id[f"{hero_id}.{sensor_id}.grade"]["value"])
    irr_fact = facts_by_id[f"{hero_id}.irrigation_mm"]
    irr_mm = float(irr_fact["value"])
    irr_dt = to_athens(irr_fact["ts_utc"])
    raw_pts = parcel["series"]["raw"]
    flagged_cnt = sum(1 for pt in raw_pts if pt.get("flagged"))
    raw_v = parcel["verdict_pair"]["raw"].replace("_", " ")
    cln_v = parcel["verdict_pair"]["cleaned"].replace("_", " ")
    demo_clock_str = format_demo_clock(bundle["manifest"]["demo_clock_utc"])

    fig = plt.figure(figsize=FIGSIZE, dpi=DPI, facecolor=C_BG)
    ax = fig.add_axes([0.0, 0.0, 1.0, 1.0], frameon=False)
    ax.set_xticks([])
    ax.set_yticks([])

    # Header (left)
    ax.text(
        0.042,
        0.955,
        f"One stuck probe → {shared_fields} fields",
        transform=ax.transAxes,
        ha="left",
        va="top",
        fontsize=px(48),
        fontweight="bold",
        color=C_DARK,
    )
    ax.text(
        0.042,
        0.885,
        f"{sensor_id} is the only soil probe for {shared_fields} DS2 fields  ·  Demo Clock: {demo_clock_str}",
        transform=ax.transAxes,
        ha="left",
        va="top",
        fontsize=px(28),
        color=C_BODY,
    )

    # Top-right verdict / grade pill
    draw_rounded_box(
        ax,
        0.655,
        0.892,
        0.303,
        0.068,
        facecolor=C_RED_BG,
        edgecolor=C_RED,
        linewidth=2.8,
        radius=0.011,
        zorder=4,
    )
    ax.text(
        0.8065,
        0.926,
        f"Grade {grade} · {raw_v} → {cln_v}",
        transform=ax.transAxes,
        ha="center",
        va="center",
        fontsize=px(28),
        fontweight="bold",
        color=C_RED,
        zorder=5,
    )

    # Main fan-out diagram card
    draw_rounded_box(
        ax,
        0.042,
        0.390,
        0.916,
        0.455,
        facecolor=C_CARD,
        edgecolor=C_BORDER,
        linewidth=2.2,
        radius=0.014,
        zorder=2,
    )

    # Left: Single physical probe box
    px0, py0, pw, ph = 0.060, 0.430, 0.232, 0.375
    draw_rounded_box(
        ax,
        px0,
        py0,
        pw,
        ph,
        facecolor="#FFF1F2",
        edgecolor=C_RED,
        linewidth=3.2,
        radius=0.014,
        zorder=3,
    )
    draw_rounded_box(
        ax,
        px0 + 0.014,
        py0 + ph - 0.072,
        pw - 0.028,
        0.056,
        facecolor=C_RED,
        edgecolor=C_RED,
        linewidth=1.0,
        radius=0.008,
        zorder=4,
    )
    ax.text(
        px0 + pw / 2,
        py0 + ph - 0.044,
        "✕  1 SOIL PROBE",
        transform=ax.transAxes,
        ha="center",
        va="center",
        fontsize=px(28),
        fontweight="bold",
        color="#FFFFFF",
        zorder=5,
    )
    ax.text(
        px0 + pw / 2,
        py0 + ph - 0.125,
        sensor_id,
        transform=ax.transAxes,
        ha="center",
        va="center",
        fontsize=px(30),
        fontweight="bold",
        color=C_DARK,
        zorder=5,
    )
    ax.text(
        px0 + pw / 2,
        py0 + ph - 0.205,
        f"{latest_kpa:.0f} kPa",
        transform=ax.transAxes,
        ha="center",
        va="center",
        fontsize=px(54),
        fontweight="bold",
        color=C_RED,
        zorder=5,
    )
    ax.text(
        px0 + pw / 2,
        py0 + 0.100,
        "Pinned at dry ceiling",
        transform=ax.transAxes,
        ha="center",
        va="center",
        fontsize=px(28),
        fontweight="bold",
        color=C_BODY,
        zorder=5,
    )
    ax.text(
        px0 + pw / 2,
        py0 + 0.042,
        f"{flagged_cnt}/{len(raw_pts)} pts flagged",
        transform=ax.transAxes,
        ha="center",
        va="center",
        fontsize=px(28),
        color=C_RED,
        zorder=5,
    )

    # Right: Grid of shared fields (dynamically sized to shared_fields)
    cols = 6
    rows = (shared_fields + cols - 1) // cols
    gx0, gy0, gw, gh = 0.415, 0.422, 0.525, 0.328
    gap_x, gap_y = 0.010, 0.014
    tile_w = (gw - (cols - 1) * gap_x) / cols
    tile_h = (gh - (rows - 1) * gap_y) / rows

    ax.text(
        gx0,
        0.798,
        f"{shared_fields} fields served by {sensor_id} (1 hero + {shared_fields - 1} shared)",
        transform=ax.transAxes,
        ha="left",
        va="top",
        fontsize=px(28),
        fontweight="bold",
        color=C_DARK,
        zorder=4,
    )

    row_centers_y: list[float] = []
    for r in range(rows):
        ty = gy0 + (rows - 1 - r) * (tile_h + gap_y)
        row_centers_y.append(ty + tile_h / 2)
        for c in range(cols):
            idx = r * cols + c
            if idx >= shared_fields:
                break
            tx = gx0 + c * (tile_w + gap_x)
            is_hero = idx == 0
            draw_rounded_box(
                ax,
                tx,
                ty,
                tile_w,
                tile_h,
                facecolor=C_RED if is_hero else C_RED_BG,
                edgecolor=C_RED,
                linewidth=2.6 if is_hero else 1.8,
                radius=0.008,
                zorder=4,
            )
            label = hero_id if is_hero else f"#{idx + 1}"
            ax.text(
                tx + tile_w / 2,
                ty + tile_h / 2,
                label,
                transform=ax.transAxes,
                ha="center",
                va="center",
                fontsize=px(30 if is_hero else 28),
                fontweight="bold",
                color="#FFFFFF" if is_hero else C_RED,
                zorder=5,
            )

    # Fan-out connector lines from probe box to each row of shared fields
    src_x = px0 + pw
    src_y = row_centers_y[len(row_centers_y) // 2]
    pill_cx = src_x + (gx0 - src_x) * 0.33
    trunk_x = src_x + (gx0 - src_x) * 0.72
    ax.plot([src_x, trunk_x], [src_y, src_y], color=C_RED, linewidth=3.4, transform=ax.transAxes, zorder=4)
    ax.plot(
        [trunk_x, trunk_x],
        [min(row_centers_y), max(row_centers_y)],
        color=C_RED,
        linewidth=3.4,
        transform=ax.transAxes,
        zorder=4,
    )
    for ry in row_centers_y:
        ax.annotate(
            "",
            xy=(gx0 - 0.004, ry),
            xytext=(trunk_x, ry),
            xycoords=ax.transAxes,
            textcoords=ax.transAxes,
            arrowprops=dict(arrowstyle="-|>", color=C_RED, lw=3.0, mutation_scale=22),
            zorder=5,
        )

    # Multiplier badge cleanly placed on the left feed segment before the trunk
    draw_rounded_box(
        ax,
        pill_cx - 0.032,
        src_y - 0.034,
        0.064,
        0.068,
        facecolor=C_DARK,
        edgecolor=C_DARK,
        linewidth=1.5,
        radius=0.010,
        zorder=6,
    )
    ax.text(
        pill_cx,
        src_y,
        f"×{shared_fields}",
        transform=ax.transAxes,
        ha="center",
        va="center",
        fontsize=px(30),
        fontweight="bold",
        color="#FFFFFF",
        zorder=7,
    )

    # Bottom 4 history KPI cards (every value from bundle_state.json facts)
    history_cards = [
        {
            "big": pinned_since_human,
            "label": "Pinned since",
            "sub": f"DS2 ({pinned_since_iso})",
            "fg": C_RED,
            "bg": C_RED_BG,
        },
        {
            "big": f"{pinned_share:.1f}%",
            "label": "At dry ceiling",
            "sub": "Share of hourly readings",
            "fg": C_RED,
            "bg": C_RED_BG,
        },
        {
            "big": f"{irrigations_ignored}",
            "label": "Irrigations ignored",
            "sub": "No probe response",
            "fg": C_AMBER,
            "bg": C_AMBER_BG,
        },
        {
            "big": f"{irrigation_ignored_mm:.1f} mm",
            "label": "Water logged",
            "sub": f"Incl. {irr_mm:.1f} mm ({irr_dt.day} {irr_dt.strftime('%b')})",
            "fg": C_TEAL,
            "bg": C_TEAL_BG,
        },
    ]

    hcard_gap = 0.018
    hcard_w = (0.916 - 3 * hcard_gap) / 4.0
    hcard_h = 0.250
    hcard_y = 0.112
    for i, hc in enumerate(history_cards):
        cx = 0.042 + i * (hcard_w + hcard_gap)
        draw_rounded_box(
            ax,
            cx,
            hcard_y,
            hcard_w,
            hcard_h,
            facecolor=C_CARD,
            edgecolor=hc["fg"],
            linewidth=2.4,
            radius=0.012,
            zorder=3,
        )
        draw_rounded_box(
            ax,
            cx + 0.010,
            hcard_y + hcard_h - 0.105,
            hcard_w - 0.020,
            0.090,
            facecolor=hc["bg"],
            edgecolor="none",
            linewidth=0.0,
            radius=0.008,
            zorder=4,
        )
        ax.text(
            cx + hcard_w / 2,
            hcard_y + hcard_h - 0.060,
            hc["big"],
            transform=ax.transAxes,
            ha="center",
            va="center",
            fontsize=px(44),
            fontweight="bold",
            color=hc["fg"],
            zorder=5,
        )
        ax.text(
            cx + hcard_w / 2,
            hcard_y + 0.098,
            hc["label"],
            transform=ax.transAxes,
            ha="center",
            va="center",
            fontsize=px(28),
            fontweight="bold",
            color=C_DARK,
            zorder=5,
        )
        ax.text(
            cx + hcard_w / 2,
            hcard_y + 0.042,
            hc["sub"],
            transform=ax.transAxes,
            ha="center",
            va="center",
            fontsize=px(28),
            color=C_BODY,
            zorder=5,
        )

    # Bottom takeaway strip
    draw_rounded_box(
        ax,
        0.042,
        0.028,
        0.916,
        0.060,
        facecolor=C_BLUE_BG,
        edgecolor=C_BLUE,
        linewidth=2.2,
        radius=0.010,
        zorder=3,
    )
    ax.text(
        0.50,
        0.058,
        f"One QC check on {sensor_id} stops false irrigation alerts across all {shared_fields} fields.",
        transform=ax.transAxes,
        ha="center",
        va="center",
        fontsize=px(28),
        fontweight="bold",
        color=C_DARK,
        zorder=4,
    )

    out_path = OUT_DIR / "blast_radius.png"
    fig.savefig(out_path, dpi=DPI)
    plt.close(fig)
    return out_path


def make_closing_card(bundle: dict, repo_url: str = "repo link in submission") -> Path:
    """Slide 4: Closing card with value proposition, 3 verified stats, repo, demo clock."""
    demo_clock_str = format_demo_clock(bundle["manifest"]["demo_clock_utc"])
    citations = bundle.get("citations", [])
    cite_str = " · ".join(c["short"].split(",")[0] for c in citations[:2]) if citations else "Shock & Wang (2011) · Pearson et al. (2016)"

    fig = plt.figure(figsize=FIGSIZE, dpi=DPI, facecolor=C_BG)
    ax = fig.add_axes([0.0, 0.0, 1.0, 1.0], frameon=False)
    ax.set_xticks([])
    ax.set_yticks([])

    # Top honest-attribution badge row (sized with generous internal padding)
    badges = [
        ("DS2-LIVE · /api/public", C_BLUE, C_BLUE_BG, 0.275),
        ("DS2-PATTERN · obs_long QC", C_GREEN, C_GREEN_BG, 0.320),
        ("METHOD-REF · 2 citations", C_DARK, "#E2E8F0", 0.275),
    ]
    bx = 0.050
    for text, fg, bg, bw in badges:
        draw_rounded_box(
            ax,
            bx,
            0.885,
            bw,
            0.064,
            facecolor=bg,
            edgecolor=fg,
            linewidth=2.2,
            radius=0.010,
            zorder=3,
        )
        ax.text(
            bx + bw / 2,
            0.917,
            text,
            transform=ax.transAxes,
            ha="center",
            va="center",
            fontsize=px(28),
            fontweight="bold",
            color=fg,
            zorder=4,
        )
        bx += bw + 0.015

    # Hero statement
    ax.text(
        0.50,
        0.790,
        "QC & data-product service for any DS2 sensor dataspace",
        transform=ax.transAxes,
        ha="center",
        va="center",
        fontsize=px(48),
        fontweight="bold",
        color=C_DARK,
    )
    ax.text(
        0.50,
        0.710,
        "— farmer app is consumer #1",
        transform=ax.transAxes,
        ha="center",
        va="center",
        fontsize=px(40),
        fontweight="bold",
        color=C_BLUE,
    )

    # 3 verified stat cards
    stats = [
        {
            "big": "229 / 229",
            "label": "Live DS2 values identical\nto snapshot",
            "sub": "AgroNIT /api/public\nflags agree",
            "fg": C_BLUE,
            "bg": C_BLUE_BG,
        },
        {
            "big": f"{len(bundle['parcels'])} fields",
            "label": f"{len(bundle['parcels'])} real fields,\n3 verdicts",
            "sub": "CHECK SENSOR · WATER\nNO WATER",
            "fg": C_GREEN,
            "bg": C_GREEN_BG,
        },
        {
            "big": _test_count(),
            "label": "Automated tests",
            "sub": "Contracts, QC &\ndeterministic tools",
            "fg": C_DARK,
            "bg": "#E2E8F0",
        },
    ]

    card_w = 0.285
    card_h = 0.390
    gap = 0.0225
    start_x = 0.050
    card_y = 0.250

    for i, st in enumerate(stats):
        cx = start_x + i * (card_w + gap)
        draw_rounded_box(
            ax,
            cx,
            card_y,
            card_w,
            card_h,
            facecolor=C_CARD,
            edgecolor=st["fg"],
            linewidth=2.6,
            radius=0.014,
            zorder=2,
        )
        # Top tinted band for big number
        draw_rounded_box(
            ax,
            cx + 0.014,
            card_y + card_h - 0.145,
            card_w - 0.028,
            0.125,
            facecolor=st["bg"],
            edgecolor="none",
            linewidth=0.0,
            radius=0.010,
            zorder=3,
        )
        ax.text(
            cx + card_w / 2,
            card_y + card_h - 0.082,
            st["big"],
            transform=ax.transAxes,
            ha="center",
            va="center",
            fontsize=px(62),
            fontweight="bold",
            color=st["fg"],
            zorder=4,
        )
        ax.text(
            cx + card_w / 2,
            card_y + 0.172,
            st["label"],
            transform=ax.transAxes,
            ha="center",
            va="center",
            fontsize=px(31),
            fontweight="bold",
            color=C_DARK,
            linespacing=1.22,
            zorder=4,
        )
        ax.text(
            cx + card_w / 2,
            card_y + 0.062,
            st["sub"],
            transform=ax.transAxes,
            ha="center",
            va="center",
            fontsize=px(28),
            color=C_BODY,
            linespacing=1.25,
            zorder=4,
        )

    # Citations note between stat cards and bottom bar
    ax.text(
        0.50,
        0.205,
        f"METHOD-REF: {cite_str}",
        transform=ax.transAxes,
        ha="center",
        va="center",
        fontsize=px(28),
        color=C_MUTED,
    )

    # Bottom dark banner with repo URL/label and Demo Clock date
    draw_rounded_box(
        ax,
        0.050,
        0.055,
        0.900,
        0.112,
        facecolor=C_DARK,
        edgecolor=C_DARK,
        linewidth=2.0,
        radius=0.014,
        zorder=3,
    )
    ax.text(
        0.072,
        0.111,
        repo_url,
        transform=ax.transAxes,
        ha="left",
        va="center",
        fontsize=px(28),
        fontweight="bold",
        color="#FFFFFF",
        zorder=4,
    )
    ax.text(
        0.928,
        0.111,
        f"Demo Clock: {demo_clock_str}",
        transform=ax.transAxes,
        ha="right",
        va="center",
        fontsize=px(28),
        fontweight="bold",
        color="#BAE6FD",
        zorder=4,
    )

    out_path = OUT_DIR / "closing_card.png"
    fig.savefig(out_path, dpi=DPI)
    plt.close(fig)
    return out_path


def make_hero_mp4(hero_png: Path) -> Path:
    """Create a 10 s silent 1920x1080 H.264 MP4 holding the hero chart."""
    out_mp4 = OUT_DIR / "hero_chart.mp4"
    encoders = [
        ("libx264", ["-tune", "stillimage", "-crf", "18"]),
        ("libopenh264", ["-b:v", "2500k"]),
        ("mpeg4", ["-q:v", "2"]),
    ]
    last_err: Exception | None = None
    for codec, extra in encoders:
        cmd = [
            "ffmpeg",
            "-y",
            "-loglevel",
            "error",
            "-loop",
            "1",
            "-i",
            str(hero_png),
            "-t",
            "10",
            "-r",
            "30",
            "-c:v",
            codec,
            *extra,
            "-pix_fmt",
            "yuv420p",
            "-vf",
            f"scale={WIDTH_PX}:{HEIGHT_PX}",
            "-movflags",
            "+faststart",
            str(out_mp4),
        ]
        try:
            subprocess.run(cmd, check=True, capture_output=True)
            return out_mp4
        except subprocess.CalledProcessError as exc:
            last_err = exc
    raise RuntimeError(f"All ffmpeg encoders failed: {last_err}")


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Generate 1920x1080 video assets under docs/media/.")
    parser.add_argument(
        "--repo-url",
        default="repo link in submission",
        help="Repository URL or label shown in the closing card footer.",
    )
    args = parser.parse_args(argv)

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    bundle = load_bundle()

    hero_png = make_hero_raw_vs_cleaned(bundle)
    farm_png = make_farm_cards(bundle)
    findings_png = make_data_findings()
    blast_png = make_blast_radius(bundle)
    closing_png = make_closing_card(bundle, repo_url=args.repo_url)
    hero_mp4 = make_hero_mp4(hero_png)

    for p in (hero_png, farm_png, findings_png, blast_png, closing_png, hero_mp4):
        size_kb = p.stat().st_size / 1024.0
        print(f"wrote {p.relative_to(REPO_ROOT)} ({size_kb:.1f} KiB)")


if __name__ == "__main__":
    main()
