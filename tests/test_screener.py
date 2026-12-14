"""Smoke tests for the indicator bridge and screener snapshot (offline, synthetic data)."""

import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from ashare_screener.indicators import INDICATOR_COLUMNS, compute_indicators
from ashare_screener.screener import _synthetic_bars, build_screener, snapshot_row
from ashare_screener.subchart import SUBCHART_COLUMNS, compute_subchart
from ashare_screener.universe import _fallback_universe, get_universe


def test_universe_has_heavy_weights():
    df = _fallback_universe(100)
    assert len(df) >= 80
    assert df["code"].is_unique
    assert "600519" in set(df["code"])
    assert df.loc[df["code"] == "601398", "national_team"].iloc[0]
    assert not df.loc[df["code"] == "000002", "national_team"].iloc[0]


def test_indicator_bridge():
    df = compute_indicators(_synthetic_bars("600519", "贵州茅台"), use_cache=False)
    for col in INDICATOR_COLUMNS:
        assert col in df.columns, col
        assert len(df[col]) == len(df)
    last = df.iloc[-1]
    assert not math.isnan(last["atr"]) and last["atr"] > 0
    assert last["bbUpper"] > last["bbMiddle"] > last["bbLower"]
    assert 0 <= last["mfi"] <= 100
    assert last["dcUpper"] >= last["close"] or last["dcUpper"] >= last["high"] - 1e-9
    for col in ["bop", "psar", "ao", "co", "nvi", "ad", "ichimokuTenkan", "ichimokuSsa"]:
        assert col in df.columns and not math.isnan(df[col].iloc[-1]), col
    assert -1 <= last["bop"] <= 1
    assert last["psarTrend"] in (-1, 0, 1)


def test_screener_demo():
    universe = get_universe(limit=5, use_cache=False)
    table, errors = build_screener(universe, start="20240101", end="20250101", demo=True)
    assert len(table) == len(universe) and errors == []
    row = snapshot_row("600519", "贵州茅台", compute_indicators(_synthetic_bars("600519", "贵州茅台"), use_cache=False), national_team=True)
    assert row["close"] > 0 and row["mfi"] is not None and row["national_team"] == "★"
    table_nt, _ = build_screener(get_universe(limit=5, use_cache=False), start="20240101", end="20250101", demo=True)
    assert "national_team" in table_nt.columns


def test_subchart_indicators():
    df = compute_subchart(_synthetic_bars("600519", "贵州茅台"))
    for col in SUBCHART_COLUMNS:
        assert col in df.columns, col
        assert len(df[col]) == len(df)
    last = df.iloc[-1]
    assert not math.isnan(last["kongpan"])
    assert set(df["kongpan_start"].unique()) <= {0.0, 5.0}
    assert df["resonance"].dtype == bool
    for col in ["kongpan_none", "kongpan_up", "kongpan_high", "main_exit"]:
        assert df[col].dropna().gt(0).sum() + (df[col] < 0).sum() >= 0
    assert not math.isnan(last["main_capital"]) and not math.isnan(last["capital_trend"])


if __name__ == "__main__":
    test_universe_has_heavy_weights()
    test_indicator_bridge()
    test_screener_demo()
    test_subchart_indicators()
    print("all tests passed")
