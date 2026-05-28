"""Day 24. Dividend discount model inputs.

Three-stage DDM:
    Stage 1: high-growth phase with growth rate g1 for N1 years
    Stage 2: transition phase: linear taper from g1 to g_terminal
       over N2 years
    Stage 3: terminal phase: stable growth g_terminal forever
       (Gordon-growth)

Plus dividend history for context + market price for compare.
"""
from __future__ import annotations

import datetime as dt
from dataclasses import dataclass, field


class DdmInputError(ValueError):
    pass


@dataclass
class DividendHistory:
    """One historical or projected dividend year."""
    year: int
    dividend_per_share: float

    def to_dict(self) -> dict:
        return {"year": self.year,
                "dividend_per_share": self.dividend_per_share}


@dataclass
class DdmInput:
    company_name: str = "Untitled Company plc"
    ticker: str = ""
    base_currency: str = "GBP"

    current_dividend_per_share: float = 0.0    # D0
    shares_in_issue_millions: float = 0.0
    current_market_price: float = 0.0           # to compare against intrinsic

    # Stage 1
    high_growth_rate: float = 0.08              # g1
    high_growth_years: int = 5                  # N1

    # Stage 2
    transition_years: int = 5                   # N2 (0 = no transition)

    # Stage 3
    terminal_growth_rate: float = 0.025         # g_terminal (Gordon)

    # Discount rate (cost of equity)
    cost_of_equity: float = 0.09

    # Optional payout sanity inputs
    eps_current: float = 0.0
    payout_ratio_history_avg: float | None = None

    # Dividend history for context
    history: list[DividendHistory] = field(default_factory=list)

    notes: str = ""

    def to_dict(self) -> dict:
        return {
            "company_name": self.company_name,
            "ticker": self.ticker,
            "base_currency": self.base_currency,
            "current_dividend_per_share": self.current_dividend_per_share,
            "shares_in_issue_millions": self.shares_in_issue_millions,
            "current_market_price": self.current_market_price,
            "high_growth_rate": self.high_growth_rate,
            "high_growth_years": self.high_growth_years,
            "transition_years": self.transition_years,
            "terminal_growth_rate": self.terminal_growth_rate,
            "cost_of_equity": self.cost_of_equity,
            "eps_current": self.eps_current,
            "payout_ratio_history_avg": self.payout_ratio_history_avg,
            "history": [h.to_dict() for h in self.history],
            "notes": self.notes,
        }


def _f(d: dict, key: str, default: float = 0.0) -> float:
    v = d.get(key, default)
    if v is None or v == "":
        return float(default)
    try:
        return float(v)
    except (TypeError, ValueError) as e:
        raise DdmInputError(f"{key} not a number: {v!r}") from e


def _i(d: dict, key: str, default: int = 0) -> int:
    v = d.get(key, default)
    if v is None or v == "":
        return int(default)
    try:
        return int(v)
    except (TypeError, ValueError) as e:
        raise DdmInputError(f"{key} not an integer: {v!r}") from e


def parse_inputs(d: dict) -> DdmInput:
    if not isinstance(d, dict):
        raise DdmInputError(f"expected dict, got {type(d).__name__}")

    base = str(d.get("base_currency", "GBP")).upper().strip()
    if base not in {"GBP", "USD", "EUR"}:
        raise DdmInputError(
            f"base_currency must be GBP / USD / EUR; got {base!r}")

    d0 = _f(d, "current_dividend_per_share", 0.0)
    if d0 <= 0:
        raise DdmInputError(
            f"current_dividend_per_share must be > 0; got {d0}")

    g1 = _f(d, "high_growth_rate", 0.08)
    if not (-0.20 <= g1 <= 0.40):
        raise DdmInputError(
            f"high_growth_rate {g1!r} outside reasonable range [-0.20, 0.40]")

    n1 = _i(d, "high_growth_years", 5)
    if not (0 <= n1 <= 30):
        raise DdmInputError(
            f"high_growth_years outside [0, 30]; got {n1}")

    n2 = _i(d, "transition_years", 5)
    if not (0 <= n2 <= 30):
        raise DdmInputError(
            f"transition_years outside [0, 30]; got {n2}")

    g_term = _f(d, "terminal_growth_rate", 0.025)
    if not (-0.05 <= g_term <= 0.10):
        raise DdmInputError(
            f"terminal_growth_rate {g_term!r} outside reasonable range [-0.05, 0.10]")

    ke = _f(d, "cost_of_equity", 0.09)
    if not (0.01 <= ke <= 0.30):
        raise DdmInputError(
            f"cost_of_equity {ke!r} outside reasonable range [0.01, 0.30]")
    if ke <= g_term:
        raise DdmInputError(
            f"cost_of_equity ({ke}) must exceed terminal_growth_rate "
            f"({g_term}) for the Gordon-growth terminal to converge.")

    shares = _f(d, "shares_in_issue_millions", 0.0)
    if shares < 0:
        raise DdmInputError("shares_in_issue_millions must be >= 0")
    market_price = _f(d, "current_market_price", 0.0)
    if market_price < 0:
        raise DdmInputError("current_market_price must be >= 0")

    eps_current = _f(d, "eps_current", 0.0)
    if eps_current < 0:
        raise DdmInputError("eps_current must be >= 0")

    payout_history_raw = d.get("payout_ratio_history_avg")
    if payout_history_raw is None or payout_history_raw == "":
        payout_history = None
    else:
        payout_history = _f(d, "payout_ratio_history_avg", 0.0)
        if not (0.0 <= payout_history <= 1.5):
            raise DdmInputError(
                f"payout_ratio_history_avg outside [0, 1.5]; got {payout_history}")

    history_raw = d.get("history") or []
    if not isinstance(history_raw, list):
        raise DdmInputError("history must be a list if supplied")
    history: list[DividendHistory] = []
    seen_years: set[int] = set()
    for i, h in enumerate(history_raw, start=1):
        if not isinstance(h, dict):
            raise DdmInputError(f"history[{i}] must be a dict")
        year = _i(h, "year", 0)
        if not (1990 <= year <= 2100):
            raise DdmInputError(
                f"history[{i}].year outside [1990, 2100]; got {year}")
        if year in seen_years:
            raise DdmInputError(
                f"history[{i}].year {year} duplicated")
        seen_years.add(year)
        dps = _f(h, "dividend_per_share", 0.0)
        if dps < 0:
            raise DdmInputError(
                f"history[{i}].dividend_per_share must be >= 0; got {dps}")
        history.append(DividendHistory(year=year, dividend_per_share=dps))
    history.sort(key=lambda x: x.year)

    return DdmInput(
        company_name=str(d.get("company_name") or "Untitled Company plc").strip()[:120],
        ticker=str(d.get("ticker") or "").upper().strip()[:10],
        base_currency=base,
        current_dividend_per_share=d0,
        shares_in_issue_millions=shares,
        current_market_price=market_price,
        high_growth_rate=g1,
        high_growth_years=n1,
        transition_years=n2,
        terminal_growth_rate=g_term,
        cost_of_equity=ke,
        eps_current=eps_current,
        payout_ratio_history_avg=payout_history,
        history=history,
        notes=str(d.get("notes") or "").strip()[:500],
    )
