"""Day 24 DDM maths tests."""
from __future__ import annotations

import math

import pytest

from ddm_maths import _intrinsic_for, compute, sensitivity_table
from ddm_schema import DividendHistory, parse_inputs


def _good() -> dict:
    return {
        "company_name": "Test Co plc",
        "ticker": "TST",
        "base_currency": "GBP",
        "shares_in_issue_millions": 100,
        "current_dividend_per_share": 0.50,
        "current_market_price": 12.00,
        "eps_current": 1.10,
        "payout_ratio_history_avg": 0.45,
        "high_growth_rate": 0.08,
        "high_growth_years": 5,
        "transition_years": 5,
        "terminal_growth_rate": 0.025,
        "cost_of_equity": 0.09,
        "history": [
            {"year": 2020, "dividend_per_share": 0.40},
            {"year": 2021, "dividend_per_share": 0.42},
            {"year": 2022, "dividend_per_share": 0.45},
            {"year": 2023, "dividend_per_share": 0.47},
            {"year": 2024, "dividend_per_share": 0.50},
        ],
    }


def test_compute_runs_and_returns_intrinsic():
    res = compute(parse_inputs(_good()))
    assert res.intrinsic_value_per_share > 0
    assert math.isfinite(res.intrinsic_value_per_share)


def test_stage_count_matches_n1_plus_n2():
    res = compute(parse_inputs(_good()))
    assert len(res.stages) == 5 + 5


def test_first_high_growth_year_correct():
    inp = parse_inputs(_good())
    res = compute(inp)
    expected = inp.current_dividend_per_share * (1 + inp.high_growth_rate)
    assert abs(res.stages[0].dividend - expected) < 1e-9
    assert res.stages[0].stage == "high"


def test_transition_first_year_taper():
    inp = parse_inputs(_good())
    res = compute(inp)
    # First transition year is t = N1+1 = 6
    transition_rows = [s for s in res.stages if s.stage == "transition"]
    assert len(transition_rows) == 5
    # First transition rate should be partway between g1 and g_term
    first_rate = transition_rows[0].growth_rate
    assert inp.terminal_growth_rate < first_rate < inp.high_growth_rate


def test_terminal_value_uses_gordon_formula():
    inp = parse_inputs(_good())
    res = compute(inp)
    # Manual Gordon check
    last_d = res.stages[-1].dividend
    next_d = last_d * (1 + inp.terminal_growth_rate)
    expected_tv = next_d / (inp.cost_of_equity - inp.terminal_growth_rate)
    assert abs(res.terminal_value - expected_tv) < 1e-6


def test_pv_terminal_lower_than_terminal_value():
    res = compute(parse_inputs(_good()))
    assert res.pv_terminal_value < res.terminal_value


def test_intrinsic_equals_pv_sum_plus_pv_terminal():
    res = compute(parse_inputs(_good()))
    pv_explicit = sum(s.present_value for s in res.stages)
    assert abs(res.intrinsic_value_per_share - (pv_explicit + res.pv_terminal_value)) < 1e-9


def test_upside_pct_correct_when_market_set():
    res = compute(parse_inputs(_good()))
    market = 12.00
    expected = (res.intrinsic_value_per_share - market) / market
    assert abs(res.upside_pct - expected) < 1e-9


def test_upside_none_when_no_market_price():
    payload = _good()
    payload["current_market_price"] = 0
    res = compute(parse_inputs(payload))
    assert res.upside_pct is None


def test_payout_ratio_implied_set_when_eps():
    res = compute(parse_inputs(_good()))
    expected = 0.50 / 1.10
    assert abs(res.payout_ratio_implied - expected) < 1e-9


def test_payout_ratio_none_when_eps_missing():
    payload = _good()
    payload["eps_current"] = 0
    res = compute(parse_inputs(payload))
    assert res.payout_ratio_implied is None


def test_historic_cagr_close_to_expected():
    res = compute(parse_inputs(_good()))
    # 0.40 -> 0.50 over 4 years => roughly 5.74 percent
    assert res.implied_history_cagr is not None
    assert 0.04 < res.implied_history_cagr < 0.08


def test_aggressive_growth_triggers_warning():
    payload = _good()
    payload["high_growth_rate"] = 0.20  # well above 5.7 percent CAGR
    res = compute(parse_inputs(payload))
    assert any("aggressive" in w.lower() or "above" in w.lower()
               for w in res.warnings)


def test_high_terminal_growth_triggers_warning():
    payload = _good()
    payload["terminal_growth_rate"] = 0.07
    payload["cost_of_equity"] = 0.12
    res = compute(parse_inputs(payload))
    assert any("terminal growth" in w.lower() for w in res.warnings)


def test_excessive_payout_triggers_warning():
    payload = _good()
    payload["current_dividend_per_share"] = 1.20
    payload["eps_current"] = 1.00
    res = compute(parse_inputs(payload))
    assert any("payout" in w.lower() for w in res.warnings)


def test_intrinsic_for_helper_diverges_when_ke_le_gt():
    val = _intrinsic_for(d0=1.0, g1=0.05, n1=3, n2=2, ke=0.02, gt=0.025)
    assert math.isinf(val)


def test_intrinsic_for_helper_matches_compute():
    inp = parse_inputs(_good())
    res = compute(inp)
    helper_val = _intrinsic_for(
        d0=inp.current_dividend_per_share,
        g1=inp.high_growth_rate,
        n1=inp.high_growth_years,
        n2=inp.transition_years,
        ke=inp.cost_of_equity, gt=inp.terminal_growth_rate,
    )
    assert abs(helper_val - res.intrinsic_value_per_share) < 1e-6


def test_sensitivity_table_dimensions():
    inp = parse_inputs(_good())
    table = sensitivity_table(inp, ke_steps=5, gt_steps=5)
    assert len(table["kes"]) == 5
    assert len(table["gts"]) == 5
    assert len(table["intrinsic"]) == 5
    assert all(len(row) == 5 for row in table["intrinsic"])


def test_sensitivity_centred_on_base():
    inp = parse_inputs(_good())
    table = sensitivity_table(inp, ke_steps=5, gt_steps=5)
    centre_ke = table["kes"][2]
    centre_gt = table["gts"][2]
    assert abs(centre_ke - inp.cost_of_equity) < 1e-9
    assert abs(centre_gt - inp.terminal_growth_rate) < 1e-9


def test_sensitivity_returns_inf_at_corner_when_ke_le_gt():
    """Corner where Ke decreases by 1pp and g_term increases by 1pp can diverge."""
    payload = _good()
    payload["cost_of_equity"] = 0.04
    payload["terminal_growth_rate"] = 0.03
    inp = parse_inputs(payload)
    table = sensitivity_table(inp, ke_steps=5, gt_steps=5)
    # Top-right corner: lowest ke, highest gt
    val = table["intrinsic"][-1][0]
    assert math.isinf(val) or val > 1e6
