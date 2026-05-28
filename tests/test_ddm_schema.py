"""Day 24 DDM schema validation tests."""
from __future__ import annotations

import pytest

from ddm_schema import DdmInputError, parse_inputs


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


def test_valid_round_trip():
    parsed = parse_inputs(_good())
    assert parsed.company_name == "Test Co plc"
    assert parsed.ticker == "TST"
    assert parsed.high_growth_years == 5
    assert parsed.transition_years == 5
    assert len(parsed.history) == 5


def test_history_sorted_ascending():
    payload = _good()
    # Provide out of order
    payload["history"] = [
        {"year": 2024, "dividend_per_share": 0.50},
        {"year": 2020, "dividend_per_share": 0.40},
        {"year": 2022, "dividend_per_share": 0.45},
    ]
    parsed = parse_inputs(payload)
    years = [h.year for h in parsed.history]
    assert years == sorted(years)


def test_rejects_non_dict():
    with pytest.raises(DdmInputError):
        parse_inputs([1, 2, 3])  # type: ignore[arg-type]


def test_rejects_bad_currency():
    bad = _good()
    bad["base_currency"] = "JPY"
    with pytest.raises(DdmInputError):
        parse_inputs(bad)


def test_rejects_non_positive_d0():
    bad = _good()
    bad["current_dividend_per_share"] = 0
    with pytest.raises(DdmInputError):
        parse_inputs(bad)


def test_rejects_extreme_g1():
    bad = _good()
    bad["high_growth_rate"] = 0.60
    with pytest.raises(DdmInputError):
        parse_inputs(bad)


def test_rejects_extreme_terminal():
    bad = _good()
    bad["terminal_growth_rate"] = 0.20
    with pytest.raises(DdmInputError):
        parse_inputs(bad)


def test_rejects_ke_below_terminal():
    """Gordon-growth requires ke > g_term for convergence."""
    bad = _good()
    bad["cost_of_equity"] = 0.025
    bad["terminal_growth_rate"] = 0.025
    with pytest.raises(DdmInputError):
        parse_inputs(bad)


def test_rejects_too_many_high_growth_years():
    bad = _good()
    bad["high_growth_years"] = 50
    with pytest.raises(DdmInputError):
        parse_inputs(bad)


def test_rejects_duplicate_history_year():
    bad = _good()
    bad["history"] = [
        {"year": 2024, "dividend_per_share": 0.50},
        {"year": 2024, "dividend_per_share": 0.51},
    ]
    with pytest.raises(DdmInputError):
        parse_inputs(bad)


def test_rejects_negative_dividend_history():
    bad = _good()
    bad["history"] = [
        {"year": 2024, "dividend_per_share": -0.50},
    ]
    with pytest.raises(DdmInputError):
        parse_inputs(bad)


def test_history_optional():
    """Schema should accept input with no history."""
    payload = _good()
    payload.pop("history", None)
    parsed = parse_inputs(payload)
    assert parsed.history == []


def test_payout_ratio_optional():
    """Payout ratio history average may be omitted."""
    payload = _good()
    payload.pop("payout_ratio_history_avg", None)
    parsed = parse_inputs(payload)
    assert parsed.payout_ratio_history_avg is None


def test_zero_transition_allowed():
    """Two-stage DDM (no transition) is a valid sub-case."""
    payload = _good()
    payload["transition_years"] = 0
    parsed = parse_inputs(payload)
    assert parsed.transition_years == 0


def test_ticker_uppercased():
    payload = _good()
    payload["ticker"] = "tst"
    parsed = parse_inputs(payload)
    assert parsed.ticker == "TST"


def test_round_trip_to_dict():
    parsed = parse_inputs(_good())
    d = parsed.to_dict()
    assert d["ticker"] == "TST"
    assert d["history"][0]["year"] == 2020
