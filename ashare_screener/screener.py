"""Build the screener snapshot table: latest volatility/volume readings per symbol."""

from __future__ import annotations

import math

import pandas as pd

from .data import fetch_bars
from .indicators import compute_indicators


def snapshot_row(code: str, name: str, df: pd.DataFrame, national_team: bool = False) -> dict:
    last = df.iloc[-1]
    prev = df.iloc[-2] if len(df) > 1 else last
    bb_pos = None
    if not (math.isnan(last["bbUpper"]) or last["bbUpper"] == last["bbLower"]):
        bb_pos = (last["close"] - last["bbLower"]) / (last["bbUpper"] - last["bbLower"])
    obv_5d = None
    if len(df) >= 6 and not math.isnan(df.iloc[-1]["obv"]) and not math.isnan(df.iloc[-6]["obv"]):
        obv_5d = df.iloc[-1]["obv"] - df.iloc[-6]["obv"]
    vs_vwap = None
    if not math.isnan(last["vwap"]) and last["vwap"]:
        vs_vwap = last["close"] / last["vwap"] - 1
    return {
        "code": code,
        "name": name,
        "national_team": "★" if national_team else "",
        "close": round(float(last["close"]), 3),
        "chg_pct": round(float(last["pct_change"]), 2) if "pct_change" in df and not math.isnan(last["pct_change"]) else None,
        "atr_pct": round(float(last["atr"]) / float(last["close"]) * 100, 2) if not math.isnan(last["atr"]) else None,
        "bb_pos": round(float(bb_pos), 3) if bb_pos is not None else None,
        "bbw": round(float(last["bbw"]), 4) if not math.isnan(last["bbw"]) else None,
        "mfi": round(float(last["mfi"]), 1) if not math.isnan(last["mfi"]) else None,
        "cmf": round(float(last["cmf"]), 3) if not math.isnan(last["cmf"]) else None,
        "obv_5d": round(float(obv_5d), 0) if obv_5d is not None else None,
        "vs_vwap_pct": round(float(vs_vwap) * 100, 2) if vs_vwap is not None else None,
        "prev_close": round(float(prev["close"]), 3),
    }


def build_screener(universe: pd.DataFrame, start: str, end: str, adjust: str = "qfq", demo: bool = False) -> tuple[pd.DataFrame, list[str]]:
    """Compute the snapshot for every symbol in the universe.

    Returns (table, errors). In demo mode, bars are synthetic. `errors` holds one
    short message per symbol that failed to load (e.g. network / rate limit)."""
    rows = []
    errors: list[str] = []
    for _, row in universe.iterrows():
        code, name = str(row["code"]), str(row["name"])
        try:
            if demo:
                df = _synthetic_bars(code, name)
            else:
                df = fetch_bars(code, start, end, adjust)
            if df.empty:
                errors.append(f"{code}: 无数据")
                continue
            df = compute_indicators(df)
            rows.append(snapshot_row(code, name, df, bool(row.get("national_team", False))))
        except Exception as exc:
            errors.append(f"{code}: {type(exc).__name__}")
    return pd.DataFrame(rows), errors


def _synthetic_bars(code: str, name: str, n: int = 250) -> pd.DataFrame:
    """Deterministic synthetic daily bars so the dashboard runs fully offline."""
    import numpy as np

    rng = np.random.default_rng(abs(hash(code)) % (2**32))
    dates = pd.bdate_range(end=pd.Timestamp.today().normalize(), periods=n)
    drift = rng.normal(0.0004, 0.012, n)
    close = 20 * float(rng.uniform(0.5, 5)) * np.exp(np.cumsum(drift))
    open_ = close * (1 + rng.normal(0, 0.003, n))
    high = np.maximum(open_, close) * (1 + np.abs(rng.normal(0, 0.006, n)))
    low = np.minimum(open_, close) * (1 - np.abs(rng.normal(0, 0.006, n)))
    volume = (rng.uniform(5e5, 5e7, n)).round(0)
    pct = (close / np.roll(close, 1) - 1) * 100
    pct[0] = 0.0
    return pd.DataFrame(
        {
            "date": dates,
            "open": open_.round(3),
            "high": high.round(3),
            "low": low.round(3),
            "close": close.round(3),
            "volume": volume,
            "pct_change": pct.round(3),
        }
    )
