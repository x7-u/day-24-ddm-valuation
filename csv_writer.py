"""Day 24. CSV writers."""
from __future__ import annotations

import csv
import math
from pathlib import Path

_DANGEROUS = ("=", "+", "-", "@", "\t", "\r")


def _safe(s: str) -> str:
    if not s:
        return s
    if s[0] in _DANGEROUS:
        return "'" + s
    return s


def write_stages_csv(result, out_path: Path) -> Path:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["year", "stage", "growth_rate", "dividend",
                     "discount_factor", "present_value"])
        for s in result.stages:
            w.writerow([s.year, _safe(s.stage),
                          f"{s.growth_rate:.6f}",
                          f"{s.dividend:.4f}",
                          f"{s.discount_factor:.6f}",
                          f"{s.present_value:.4f}"])
        w.writerow(["terminal", "terminal", "",
                      "" if not math.isfinite(result.terminal_value) else f"{result.terminal_value:.4f}",
                      "",
                      "" if not math.isfinite(result.pv_terminal_value) else f"{result.pv_terminal_value:.4f}"])
    return out_path


def write_sensitivity_csv(sens: dict, out_path: Path) -> Path:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    kes = sens.get("kes") or []
    gts = sens.get("gts") or []
    grid = sens.get("intrinsic") or []
    with open(out_path, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["gt_pct"] + [f"ke_{k*100:.2f}pct" for k in kes])
        for gt, row in zip(gts, grid):
            cells = []
            for v in row:
                if v is None or not math.isfinite(v):
                    cells.append("inf")
                else:
                    cells.append(f"{v:.4f}")
            w.writerow([f"{gt*100:.2f}"] + cells)
    return out_path


def write_commentary_csv(commentary, out_path: Path) -> Path:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["section", "content"])
        w.writerow(["headline", _safe(commentary.headline)])
        for k, v in commentary.assumption_review.items():
            w.writerow([f"assumption_{k}", _safe(v)])
        w.writerow(["valuation_view", _safe(commentary.valuation_view)])
        for i, r in enumerate(commentary.risks_to_thesis, 1):
            w.writerow([f"risk_{i}", _safe(r)])
    return out_path
