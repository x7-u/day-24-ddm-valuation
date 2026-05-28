"""Day 24. Dividend discount model maths.

Three-stage DDM:
    Stage 1 (high growth):
        D_t = D0 * (1 + g1) ** t for t = 1..N1
    Stage 2 (transition):
        g_t = g1 - (g1 - g_term) * (t - N1) / N2 for t = N1+1..N1+N2
        D_t = D_{t-1} * (1 + g_t)
    Stage 3 (terminal):
        Terminal value at the end of N1+N2:
            TV = D_{N1+N2+1} / (Ke - g_term)
            D_{N1+N2+1} = D_{N1+N2} * (1 + g_term)

Intrinsic value:
    V = sum( D_t / (1+Ke)**t for t = 1..N1+N2 ) + TV / (1+Ke)**(N1+N2)

Plus:
    - Implied historic growth rate (CAGR over dividend history)
    - Implied payout sustainability check (D0 / EPS)
    - Sensitivity table: Ke axis x g_terminal axis
    - Compare intrinsic vs market price -> upside / downside %
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from ddm_schema import DdmInput


@dataclass
class StageDividend:
    """One projected period in the DDM."""
    year: int                 # offset 1..N1+N2
    stage: str                # 'high' / 'transition' / 'terminal_first'
    growth_rate: float        # the rate applied for this year
    dividend: float           # nominal D_t
    discount_factor: float    # 1 / (1+Ke)**t
    present_value: float      # D_t * discount_factor

    def to_dict(self) -> dict:
        return {
            "year": self.year,
            "stage": self.stage,
            "growth_rate": self.growth_rate,
            "dividend": self.dividend,
            "discount_factor": self.discount_factor,
            "present_value": self.present_value,
        }


@dataclass
class DdmResult:
    company_name: str
    ticker: str
    base_currency: str

    # Inputs echoed
    d0: float
    cost_of_equity: float
    high_growth_rate: float
    high_growth_years: int
    transition_years: int
    terminal_growth_rate: float

    # Projection
    stages: list[StageDividend] = field(default_factory=list)
    terminal_value: float = 0.0
    pv_terminal_value: float = 0.0

    # Output
    intrinsic_value_per_share: float = 0.0
    current_market_price: float = 0.0
    upside_pct: float | None = None        # (intrinsic - market) / market

    # Payout sustainability
    payout_ratio_implied: float | None = None    # D0 / EPS
    implied_history_cagr: float | None = None

    warnings: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "company_name": self.company_name,
            "ticker": self.ticker,
            "base_currency": self.base_currency,
            "d0": self.d0,
            "cost_of_equity": self.cost_of_equity,
            "high_growth_rate": self.high_growth_rate,
            "high_growth_years": self.high_growth_years,
            "transition_years": self.transition_years,
            "terminal_growth_rate": self.terminal_growth_rate,
            "stages": [s.to_dict() for s in self.stages],
            "terminal_value": self.terminal_value,
            "pv_terminal_value": self.pv_terminal_value,
            "intrinsic_value_per_share": self.intrinsic_value_per_share,
            "current_market_price": self.current_market_price,
            "upside_pct": self.upside_pct,
            "payout_ratio_implied": self.payout_ratio_implied,
            "implied_history_cagr": self.implied_history_cagr,
            "warnings": self.warnings,
        }


def _history_cagr(history) -> float | None:
    """Compound annual growth rate over the supplied history."""
    if not history or len(history) < 2:
        return None
    start = history[0]
    end = history[-1]
    if start.dividend_per_share <= 0 or end.dividend_per_share <= 0:
        return None
    years = end.year - start.year
    if years <= 0:
        return None
    try:
        return (end.dividend_per_share / start.dividend_per_share) ** (1 / years) - 1
    except (ValueError, ZeroDivisionError):
        return None


def compute(inp: DdmInput) -> DdmResult:
    """Build the stage-by-stage projection and compute intrinsic value."""
    warnings: list[str] = []
    ke = inp.cost_of_equity
    g1 = inp.high_growth_rate
    n1 = inp.high_growth_years
    n2 = inp.transition_years
    g_term = inp.terminal_growth_rate
    d0 = inp.current_dividend_per_share

    stages: list[StageDividend] = []
    prev_d = d0

    # Stage 1: high-growth
    for t in range(1, n1 + 1):
        d_t = d0 * (1 + g1) ** t
        df = 1 / (1 + ke) ** t
        stages.append(StageDividend(
            year=t, stage="high", growth_rate=g1,
            dividend=d_t, discount_factor=df,
            present_value=d_t * df,
        ))
        prev_d = d_t

    # Stage 2: transition (linear taper from g1 to g_term)
    for t in range(n1 + 1, n1 + n2 + 1):
        if n2 > 0:
            ratio = (t - n1) / n2
            g_t = g1 - (g1 - g_term) * ratio
        else:
            g_t = g_term
        d_t = prev_d * (1 + g_t)
        df = 1 / (1 + ke) ** t
        stages.append(StageDividend(
            year=t, stage="transition", growth_rate=g_t,
            dividend=d_t, discount_factor=df,
            present_value=d_t * df,
        ))
        prev_d = d_t

    # Terminal value at end of N1+N2
    total_explicit_years = n1 + n2
    next_dividend = prev_d * (1 + g_term)
    if ke <= g_term:
        terminal_value = math.inf
        pv_terminal = math.inf
        warnings.append(
            "Cost of equity equals or is below terminal growth; "
            "terminal value diverges. Schema should have rejected this -- "
            "review the inputs."
        )
    else:
        terminal_value = next_dividend / (ke - g_term)
        pv_terminal = terminal_value / (1 + ke) ** total_explicit_years

    intrinsic = sum(s.present_value for s in stages) + pv_terminal

    upside = None
    if inp.current_market_price > 0 and math.isfinite(intrinsic):
        upside = (intrinsic - inp.current_market_price) / inp.current_market_price

    payout_implied = None
    if inp.eps_current > 0:
        payout_implied = d0 / inp.eps_current
        if payout_implied > 1.0:
            warnings.append(
                f"Implied payout ratio of {payout_implied*100:.0f}% "
                "exceeds 100%; the company is paying out more than "
                "earnings, which is unsustainable without re-leveraging.")
        elif payout_implied < 0.10:
            warnings.append(
                f"Implied payout ratio of {payout_implied*100:.0f}% "
                "is very low; check whether DDM is the right framework "
                "(retained earnings dominate value creation here).")

    history_cagr = _history_cagr(inp.history)
    if history_cagr is not None and g1 > history_cagr + 0.05:
        warnings.append(
            f"High-growth assumption {g1*100:.1f}% is more than 5pp "
            f"above the historical dividend CAGR of {history_cagr*100:.1f}%. "
            "Aggressive; require justification.")
    if g_term > 0.05:
        warnings.append(
            f"Terminal growth of {g_term*100:.1f}% is above the typical "
            "2-4% range (long-run real GDP). High terminal growth makes "
            "the valuation very sensitive to the assumption.")

    return DdmResult(
        company_name=inp.company_name, ticker=inp.ticker,
        base_currency=inp.base_currency,
        d0=d0, cost_of_equity=ke,
        high_growth_rate=g1, high_growth_years=n1,
        transition_years=n2, terminal_growth_rate=g_term,
        stages=stages,
        terminal_value=terminal_value, pv_terminal_value=pv_terminal,
        intrinsic_value_per_share=intrinsic,
        current_market_price=inp.current_market_price,
        upside_pct=upside,
        payout_ratio_implied=payout_implied,
        implied_history_cagr=history_cagr,
        warnings=warnings,
    )


def _intrinsic_for(d0: float, g1: float, n1: int, n2: int,
                     ke: float, gt: float) -> float:
    """Lightweight intrinsic-value computation for sensitivity grids."""
    if ke <= gt:
        return math.inf
    prev = d0
    pv_total = 0.0
    # Stage 1
    for t in range(1, n1 + 1):
        d_t = d0 * (1 + g1) ** t
        pv_total += d_t / (1 + ke) ** t
        prev = d_t
    # Stage 2
    for t in range(n1 + 1, n1 + n2 + 1):
        if n2 > 0:
            g_t = g1 - (g1 - gt) * ((t - n1) / n2)
        else:
            g_t = gt
        d_t = prev * (1 + g_t)
        pv_total += d_t / (1 + ke) ** t
        prev = d_t
    # Terminal
    next_div = prev * (1 + gt)
    tv = next_div / (ke - gt)
    pv_total += tv / (1 + ke) ** (n1 + n2)
    return pv_total


def sensitivity_table(inp: DdmInput, *, ke_steps: int = 5,
                       gt_steps: int = 5) -> dict:
    """Sensitivity of intrinsic value over Ke x g_terminal grid.
    Centre is the supplied values; spans +/- 1pp on each axis."""
    base_ke = inp.cost_of_equity
    base_gt = inp.terminal_growth_rate
    kes = [base_ke + (i - ke_steps // 2) * 0.005
           for i in range(ke_steps)]
    gts = [base_gt + (i - gt_steps // 2) * 0.005
           for i in range(gt_steps)]
    grid: list[list[float]] = []
    for gt in gts:
        row = []
        for ke in kes:
            row.append(_intrinsic_for(
                inp.current_dividend_per_share,
                inp.high_growth_rate, inp.high_growth_years,
                inp.transition_years, ke, gt,
            ))
        grid.append(row)
    return {"kes": kes, "gts": gts, "intrinsic": grid}
