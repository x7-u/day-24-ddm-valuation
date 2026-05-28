"""Day 24 pipeline integration tests."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from pipeline import analyse


HERE = Path(__file__).resolve().parent
SAMPLES_DIR = HERE.parent / "sample_data"


def _good() -> dict:
    return {
        "company_name": "Test Co plc",
        "ticker": "TST",
        "base_currency": "GBP",
        "shares_in_issue_millions": 100,
        "current_dividend_per_share": 0.50,
        "current_market_price": 12.00,
        "eps_current": 1.10,
        "high_growth_rate": 0.08,
        "high_growth_years": 5,
        "transition_years": 5,
        "terminal_growth_rate": 0.025,
        "cost_of_equity": 0.09,
        "history": [
            {"year": 2020, "dividend_per_share": 0.40},
            {"year": 2024, "dividend_per_share": 0.50},
        ],
    }


def test_analyse_returns_intrinsic():
    a = analyse(_good(), skip_ai=True)
    assert a.result.intrinsic_value_per_share > 0
    assert a.commentary is not None


def test_run_id_deterministic_same_input():
    a1 = analyse(_good(), skip_ai=True)
    a2 = analyse(_good(), skip_ai=True)
    assert a1.run_id == a2.run_id


def test_run_id_changes_when_inputs_change():
    a1 = analyse(_good(), skip_ai=True)
    payload = _good()
    payload["high_growth_rate"] = 0.10
    a2 = analyse(payload, skip_ai=True)
    assert a1.run_id != a2.run_id


def test_notes_do_not_affect_run_id():
    """Notes should be excluded from the run-id hash."""
    p1 = _good(); p1["notes"] = "hello"
    p2 = _good(); p2["notes"] = "world"
    a1 = analyse(p1, skip_ai=True)
    a2 = analyse(p2, skip_ai=True)
    assert a1.run_id == a2.run_id


def test_to_dict_json_serialisable():
    """The output payload must round-trip through json.dumps."""
    a = analyse(_good(), skip_ai=True)
    d = a.to_dict()
    blob = json.dumps(d)
    assert "intrinsic_value_per_share" in blob


def test_sensitivity_json_safe_replaces_inf():
    """Sensitivity grid cells that diverge must serialise as null."""
    payload = _good()
    payload["cost_of_equity"] = 0.04
    payload["terminal_growth_rate"] = 0.03
    a = analyse(payload, skip_ai=True)
    d = a.to_dict()
    blob = json.dumps(d)
    # inf would crash json.dumps. We replaced it with null.
    assert "Infinity" not in blob
    assert "NaN" not in blob


def test_skip_ai_uses_fallback_provider():
    a = analyse(_good(), skip_ai=True)
    assert a.commentary.provider == "fallback"
    assert a.commentary.headline


@pytest.mark.parametrize("sample", ["blue_chip", "growth", "utility", "stretched"])
def test_bundled_samples_run(sample):
    p = SAMPLES_DIR / f"sample_{sample}.json"
    if not p.is_file():
        pytest.skip(f"sample {sample} not on disk")
    payload = json.loads(p.read_text(encoding="utf-8"))
    a = analyse(payload, skip_ai=True)
    assert a.result.intrinsic_value_per_share > 0


def test_stretched_sample_triggers_warnings():
    p = SAMPLES_DIR / "sample_stretched.json"
    if not p.is_file():
        pytest.skip("stretched sample not on disk")
    payload = json.loads(p.read_text(encoding="utf-8"))
    a = analyse(payload, skip_ai=True)
    # Should trigger at least the terminal-growth warning
    assert len(a.warnings) >= 1


def test_samples_all_produce_finite_positive_intrinsic():
    """All four bundled samples must produce a finite positive intrinsic.

    The earlier intuition that growth > utility on intrinsic was wrong:
    the utility's low Ke (6.5 percent) compresses the discount and lifts
    intrinsic value despite the slower growth. The test now just asserts
    each profile produces a sensible, finite, positive number.
    """
    import math
    for sample in ("blue_chip", "growth", "utility", "stretched"):
        p = SAMPLES_DIR / f"sample_{sample}.json"
        if not p.is_file():
            continue
        a = analyse(json.loads(p.read_text("utf-8")), skip_ai=True)
        iv = a.result.intrinsic_value_per_share
        assert iv > 0 and math.isfinite(iv), f"{sample} intrinsic = {iv}"
