"""Day 24. DDM charts -- Buffett-letter aesthetic.
White paper, deep teal primary, gold accent, serif body."""
from __future__ import annotations

import logging
import math
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

log = logging.getLogger(__name__)

PAPER  = "#FFFFFF"
INK    = "#1E1F25"
TEAL   = "#1F5F6B"
TEAL_L = "#9FC1C8"
GOLD   = "#B68B2E"
RED    = "#9E2E2A"
GREEN  = "#3F7A4A"
GREY   = "#6B7280"
GREY_L = "#D6D9DD"

plt.rcParams.update({
    "font.family": ["Garamond", "Georgia", "Cambria", "DejaVu Serif"],
    "font.size": 10,
    "axes.edgecolor": INK,
    "axes.labelcolor": INK,
    "axes.titlesize": 12,
    "xtick.color": INK,
    "ytick.color": INK,
    "grid.color": GREY_L,
    "grid.linewidth": 0.6,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "figure.facecolor": PAPER,
    "axes.facecolor": PAPER,
})


def _save(fig, path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=160, bbox_inches="tight", facecolor=PAPER)
    plt.close(fig)
    return path


def render_dividend_projection(result, out_path: Path) -> Path:
    """Bar chart of projected dividends by year, with stage colours."""
    fig, ax = plt.subplots(figsize=(8.5, 4.4))
    if not result.stages:
        ax.text(0.5, 0.5, "No projection.", ha="center", va="center",
                color=GREY, transform=ax.transAxes)
        ax.set_xticks([]); ax.set_yticks([])
        return _save(fig, out_path)
    years = [s.year for s in result.stages]
    dividends = [s.dividend for s in result.stages]
    colors = [TEAL if s.stage == "high" else GOLD for s in result.stages]
    ax.bar(years, dividends, color=colors, edgecolor=INK, linewidth=0.6)
    ax.set_xticks(years)
    ax.set_xlabel("Years from now")
    ax.set_ylabel(f"Dividend per share ({result.base_currency})")
    ax.set_title("Projected dividends per share, explicit period",
                  loc="left", color=INK)
    ax.grid(axis="y", linewidth=0.5)
    return _save(fig, out_path)


def render_pv_breakdown(result, out_path: Path) -> Path:
    """Stacked bar: PV of dividends vs PV of terminal value."""
    fig, ax = plt.subplots(figsize=(7.0, 4.2))
    pv_explicit = sum(s.present_value for s in result.stages)
    pv_terminal = result.pv_terminal_value
    if not math.isfinite(pv_terminal):
        pv_terminal = 0
    intrinsic = result.intrinsic_value_per_share
    if not math.isfinite(intrinsic):
        ax.text(0.5, 0.5, "Intrinsic diverges (Ke <= g_term).",
                ha="center", va="center", color=GREY,
                transform=ax.transAxes)
        ax.set_xticks([]); ax.set_yticks([])
        return _save(fig, out_path)
    ax.bar([0], [pv_explicit], color=TEAL, edgecolor=INK, linewidth=0.7,
            width=0.5, label="PV of explicit dividends")
    ax.bar([0], [pv_terminal], bottom=[pv_explicit], color=GOLD,
            edgecolor=INK, linewidth=0.7, width=0.5,
            label="PV of terminal value")
    ax.set_xticks([0]); ax.set_xticklabels([
        f"Intrinsic value\n{result.base_currency} {intrinsic:,.2f}"
    ])
    ax.set_ylabel(f"Value per share ({result.base_currency})")
    ax.set_title(f"Intrinsic value = explicit + terminal",
                  loc="left", color=INK)
    ax.legend(facecolor=PAPER, edgecolor=GREY, framealpha=0.95)
    ax.grid(axis="y", linewidth=0.5)
    ax.annotate(f"{result.base_currency} {pv_explicit:,.2f}", (0, pv_explicit/2),
                 ha="center", va="center", color=PAPER, fontsize=10,
                 fontweight="bold")
    ax.annotate(f"{result.base_currency} {pv_terminal:,.2f}",
                 (0, pv_explicit + pv_terminal/2),
                 ha="center", va="center", color=INK, fontsize=10,
                 fontweight="bold")
    return _save(fig, out_path)


def render_sensitivity(sens: dict, base_intrinsic: float,
                        out_path: Path) -> Path:
    """Heatmap of intrinsic value over Ke x g_terminal grid."""
    fig, ax = plt.subplots(figsize=(8.5, 4.6))
    grid = np.array(sens["intrinsic"])
    grid_finite = np.where(np.isinf(grid) | np.isnan(grid), np.nan, grid)
    im = ax.imshow(grid_finite, cmap="YlGn", aspect="auto", origin="lower")
    ax.set_xticks(range(len(sens["kes"])))
    ax.set_xticklabels([f"{k*100:.2f}%" for k in sens["kes"]])
    ax.set_yticks(range(len(sens["gts"])))
    ax.set_yticklabels([f"{g*100:.2f}%" for g in sens["gts"]])
    ax.set_xlabel("Cost of equity (Ke)")
    ax.set_ylabel("Terminal growth (g)")
    ax.set_title("Intrinsic value sensitivity (Ke x g_terminal)",
                  loc="left", color=INK)
    for i in range(grid.shape[0]):
        for j in range(grid.shape[1]):
            v = grid[i, j]
            if math.isfinite(v):
                ax.text(j, i, f"{v:.2f}", ha="center", va="center",
                         color=INK, fontsize=9, fontweight="bold")
            else:
                ax.text(j, i, "inf", ha="center", va="center",
                         color=RED, fontsize=9, fontweight="bold")
    cbar = plt.colorbar(im, ax=ax, shrink=0.85)
    cbar.set_label("Intrinsic value per share", color=INK)
    return _save(fig, out_path)


def render_all(result, sens, out_dir: Path) -> dict[str, Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    out: dict[str, Path] = {}
    try:
        out["projection"] = render_dividend_projection(
            result, out_dir / "projection.png")
    except Exception as e:
        log.warning("projection failed: %s", e)
    try:
        out["breakdown"] = render_pv_breakdown(
            result, out_dir / "breakdown.png")
    except Exception as e:
        log.warning("breakdown failed: %s", e)
    try:
        out["sensitivity"] = render_sensitivity(
            sens, result.intrinsic_value_per_share, out_dir / "sensitivity.png")
    except Exception as e:
        log.warning("sensitivity failed: %s", e)
    return out
