"""Day 24. DDM AI commentary."""
from __future__ import annotations

import logging
import os
from dataclasses import dataclass, field

log = logging.getLogger(__name__)


SYSTEM_PROMPT = """You are a senior equity-research analyst writing
the brief commentary that goes alongside a dividend discount model
valuation. Plain English, factual tone. Cite the specific figures.

You are given the DDM digest. You do NOT recompute. You interpret.

Return STRICT JSON only. Shape:

{
  "headline": "one sentence on intrinsic vs market price",
  "assumption_review": {
    "high_growth": "one or two sentences on the high-growth assumption vs the dividend history",
    "transition": "one or two sentences on the transition profile",
    "terminal_growth": "one or two sentences on the terminal growth choice",
    "cost_of_equity": "one or two sentences on Ke and the gap to g_terminal",
    "payout_sustainability": "one or two sentences on the implied payout ratio if EPS supplied"
  },
  "valuation_view": "one paragraph on the intrinsic-vs-market gap and what it implies",
  "risks_to_thesis": ["string", "string", "string"],
  "warnings": ["string"]
}
"""


@dataclass
class CallStats:
    input_tokens: int = 0
    output_tokens: int = 0
    cost_usd: float = 0.0
    model: str = ""
    cache_hit_tokens: int = 0
    latency_ms: int = 0


@dataclass
class DdmCommentary:
    headline: str = ""
    assumption_review: dict[str, str] = field(default_factory=dict)
    valuation_view: str = ""
    risks_to_thesis: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    stats: CallStats = field(default_factory=CallStats)
    provider: str = "fallback"

    def to_dict(self) -> dict:
        return {
            "headline": self.headline,
            "assumption_review": self.assumption_review,
            "valuation_view": self.valuation_view,
            "risks_to_thesis": self.risks_to_thesis,
            "warnings": self.warnings,
            "provider": self.provider,
            "stats": {
                "input_tokens": self.stats.input_tokens,
                "output_tokens": self.stats.output_tokens,
                "cost_usd": self.stats.cost_usd,
                "model": self.stats.model,
                "cache_hit_tokens": self.stats.cache_hit_tokens,
                "latency_ms": self.stats.latency_ms,
            },
        }


def _ccy(r, x: float) -> str:
    if x is None:
        return f"{r.base_currency} n/a"
    return f"{r.base_currency} {x:,.2f}"


def _digest(r) -> str:
    lines = [
        f"Company: {r.company_name} ({r.ticker or 'n/a'})",
        f"Base currency: {r.base_currency}",
        "",
        f"D0 (latest dividend per share): {_ccy(r, r.d0)}",
        f"High growth (g1): {r.high_growth_rate*100:.2f}% for {r.high_growth_years} years",
        f"Transition: {r.transition_years} years tapering to terminal",
        f"Terminal growth (g_term): {r.terminal_growth_rate*100:.2f}%",
        f"Cost of equity (Ke): {r.cost_of_equity*100:.2f}%",
        "",
        f"Intrinsic value per share: {_ccy(r, r.intrinsic_value_per_share)}",
        f"Current market price: {_ccy(r, r.current_market_price)}",
        f"Upside vs market: {r.upside_pct*100:.1f}% (intrinsic minus market over market)"
        if r.upside_pct is not None else "Upside: n/a (no market price)",
        f"Terminal value at end of explicit period: {_ccy(r, r.terminal_value)}",
        f"PV of terminal: {_ccy(r, r.pv_terminal_value)} (= "
        f"{r.pv_terminal_value/r.intrinsic_value_per_share*100:.0f}% of intrinsic)"
        if r.intrinsic_value_per_share else "",
        "",
        "Per-year projection:",
        "year|stage|growth|dividend|present_value",
    ]
    for s in r.stages:
        lines.append(f"{s.year}|{s.stage}|{s.growth_rate*100:.2f}%|"
                       f"{s.dividend:.2f}|{s.present_value:.2f}")
    if r.payout_ratio_implied is not None:
        lines.append("")
        lines.append(f"Payout ratio implied (D0/EPS): {r.payout_ratio_implied*100:.0f}%")
    if r.implied_history_cagr is not None:
        lines.append(f"Historic dividend CAGR: {r.implied_history_cagr*100:.2f}%")
    return "\n".join(lines)


def fallback_commentary(r) -> DdmCommentary:
    upside_str = ("n/a (no market price)"
                  if r.upside_pct is None
                  else f"{r.upside_pct*100:+.1f}%")
    headline = (
        f"Intrinsic value of {_ccy(r, r.intrinsic_value_per_share)} per "
        f"share against market {_ccy(r, r.current_market_price)}; upside "
        f"of {upside_str}."
    )
    review = {
        "high_growth": (
            f"High-growth assumption of {r.high_growth_rate*100:.1f}% for "
            f"{r.high_growth_years} years."
            + (f" Historical dividend CAGR was "
                f"{r.implied_history_cagr*100:.1f}%; this is "
                + ("aggressive vs history."
                    if (r.implied_history_cagr is not None
                        and r.high_growth_rate > r.implied_history_cagr + 0.05)
                    else "broadly in line.")
                if r.implied_history_cagr is not None else "")
        ),
        "transition": (
            f"Linear taper from {r.high_growth_rate*100:.1f}% to "
            f"{r.terminal_growth_rate*100:.1f}% over {r.transition_years} "
            "years smooths the transition; the steeper the taper, the "
            "more sensitive the intrinsic value is to the high-growth window."
        ),
        "terminal_growth": (
            f"Terminal growth of {r.terminal_growth_rate*100:.1f}% "
            + ("is at the high end of long-run nominal GDP; the terminal "
                "value dominates intrinsic value at this rate."
                if r.terminal_growth_rate > 0.04 else
                "is within the typical 2-4% long-run nominal GDP range.")
        ),
        "cost_of_equity": (
            f"Ke of {r.cost_of_equity*100:.1f}% sits "
            f"{(r.cost_of_equity - r.terminal_growth_rate)*100:.1f}pp above "
            f"terminal growth; sufficient gap for the Gordon-growth "
            "terminal to converge."
        ),
        "payout_sustainability": (
            f"Implied payout ratio is {r.payout_ratio_implied*100:.0f}% "
            "of EPS; "
            + ("sustainable" if r.payout_ratio_implied <= 0.80 else
                "near the upper limit; check earnings cover before extending out")
            if r.payout_ratio_implied is not None else
            "EPS not supplied; payout sustainability unverified."
        ),
    }
    val_view = (
        f"At {r.cost_of_equity*100:.1f}% Ke and "
        f"{r.terminal_growth_rate*100:.1f}% terminal growth, the DDM lands "
        f"on {_ccy(r, r.intrinsic_value_per_share)}. "
        + (f"Market at {_ccy(r, r.current_market_price)} implies the DDM "
            f"is {('above' if (r.upside_pct or 0) > 0 else 'below')} "
            f"the current price by {abs((r.upside_pct or 0))*100:.1f}%. "
            "Sensitivity to terminal growth is what to stress-test next."
            if r.current_market_price > 0 else
            "No market price supplied for comparison.")
    )
    risks = [
        "Terminal growth is the single most sensitive assumption; a 50bp "
        "increase typically lifts intrinsic by double-digit percentages.",
        "Payout ratio drift: if the company has to retain more to fund "
        "growth, the explicit dividend stream falls short.",
        "Cost of equity is treated as constant; in reality it moves with "
        "the equity risk premium and the company's beta.",
    ]
    return DdmCommentary(
        headline=headline, assumption_review=review,
        valuation_view=val_view, risks_to_thesis=risks,
        warnings=["Deterministic fallback. No DEEPSEEK_API_KEY set; "
                   "live AI would tailor the prose to the company."],
        provider="fallback",
    )


def commentary(result, *, api_key: str | None = None,
               model: str | None = None,
               timeout: float = 30.0) -> DdmCommentary:
    key = api_key or os.getenv("DEEPSEEK_API_KEY", "")
    if not key:
        return fallback_commentary(result)
    try:
        import sys
        from pathlib import Path
        root = Path(__file__).resolve().parent
        if str(root) not in sys.path:
            sys.path.insert(0, str(root))
        from shared.deepseek_client import ask_deepseek_json_with_stats
    except ImportError as e:
        log.warning("deepseek client unavailable: %s; falling back.", e)
        out = fallback_commentary(result)
        out.warnings.insert(0, f"deepseek client import failed: {e}")
        return out

    user_prompt = (
        f"DDM digest:\n\n{_digest(result)}\n\n"
        "Write the commentary per the system instructions."
    )

    try:
        data, stats = ask_deepseek_json_with_stats(
            user_prompt, system=SYSTEM_PROMPT, max_tokens=1400,
            model=model, api_key=key, timeout=timeout,
        )
    except Exception as e:  # noqa: BLE001
        log.warning("DeepSeek call failed: %s; falling back.", e)
        out = fallback_commentary(result)
        out.warnings.insert(0, f"AI call failed: {e}")
        return out

    call_stats = CallStats(
        input_tokens=getattr(stats, "input_tokens", 0),
        output_tokens=getattr(stats, "output_tokens", 0),
        cost_usd=getattr(stats, "cost_usd", 0.0),
        model=getattr(stats, "model", model or ""),
        cache_hit_tokens=getattr(stats, "cache_hit_tokens", 0),
        latency_ms=getattr(stats, "latency_ms", 0),
    )
    return DdmCommentary(
        headline=str(data.get("headline") or "").strip(),
        assumption_review=dict(data.get("assumption_review") or {}),
        valuation_view=str(data.get("valuation_view") or "").strip(),
        risks_to_thesis=list(data.get("risks_to_thesis") or []),
        warnings=list(data.get("warnings") or []),
        stats=call_stats,
        provider="deepseek",
    )
