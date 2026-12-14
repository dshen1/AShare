"""Python conversion of a TongDaXin "副图指标" (sub-chart indicator) formula set.

Modules: 控盘度 (control degree), 主力资金流向 (main-force capital flow), and the
resonance signal where the two agree. Works on the repo's normalized bars
(date/open/high/low/close/volume); `fetch_bars_yf` provides the same schema
straight from yfinance.

TongDaXin-specific functions are approximated: WINNER(price) is the share of
historical closes at or below `price`, COST(q) is the q-th percentile of close
(window=None uses all history so far, like the original cost distribution).
"""

from __future__ import annotations

import numpy as np
import pandas as pd

SUBCHART_COLUMNS = [
    "kongpan", "kongpan_none", "kongpan_start", "kongpan_up", "kongpan_high",
    "main_exit", "main_capital", "capital_trend", "resonance",
]


def ema(series: pd.Series, span: int) -> pd.Series:
    """TongDaXin EMA(X,N): exponential mean with alpha = 2/(N+1)."""
    return series.ewm(span=span, adjust=False).mean()


def ref(series: pd.Series, n: int) -> pd.Series:
    """TongDaXin REF(X,n): value n bars ago."""
    return series.shift(n)


def cross(a: pd.Series, b: pd.Series) -> pd.Series:
    """TongDaXin CROSS(a,b): a crosses above b."""
    return (ref(a, 1) < ref(b, 1)) & (a > b)


def winner(close: pd.Series, price: pd.Series, window: int | None = None) -> pd.Series:
    """TongDaXin WINNER(price): share of closes at or below `price`."""
    below = close <= price
    if window is None:
        return below.expanding().mean()
    return below.rolling(window).mean()


def cost(close: pd.Series, q: float, window: int | None = None) -> pd.Series:
    """TongDaXin COST(q): q-th percentile of close as a cost-distribution proxy."""
    if window is None:
        return close.expanding().quantile(q / 100.0)
    return close.rolling(window).quantile(q / 100.0)


def compute_subchart(df: pd.DataFrame, window: int | None = None) -> pd.DataFrame:
    """Return `df` with one column per entry in SUBCHART_COLUMNS appended."""
    if df.empty:
        raise ValueError("empty bars dataframe")
    close, high, low, open_, vol = (df[c] for c in ("close", "high", "low", "open", "volume"))

    var1 = ema(ema(close, 9), 9)
    kongpan = (var1 - ref(var1, 1)) / ref(var1, 1) * 1000
    a10 = cross(kongpan, pd.Series(0.0, index=df.index))

    var2 = 100 * winner(close, close * 0.95, window)
    cost85 = cost(close, 85, window)

    up = close > open_
    down = close < open_
    denom = ((high - low) * 2 - (close - open_).abs()).replace(0, np.nan)
    aa = vol / denom
    buy = pd.Series(
        np.where(up, aa * (high - low),
                 np.where(down, aa * ((high - open_) + (close - low)), vol / 2.0)),
        index=df.index)
    sell = pd.Series(
        np.where(up, -aa * ((high - close) + (open_ - low)),
                 np.where(down, -aa * (high - low), -vol / 2.0)),
        index=df.index)
    net_inflow = (buy + sell) / 100
    main_capital = ema(net_inflow, 5)
    capital_trend = ema(main_capital, 10)

    rising_pos = (kongpan > ref(kongpan, 1)) & (kongpan > 0)
    falling_pos = (kongpan < ref(kongpan, 1)) & (kongpan > 0)
    high_control = (var2 > 50) & (cost85 < close) & (kongpan > 0)

    out = df.copy()
    out["kongpan"] = kongpan
    out["kongpan_none"] = kongpan.where(kongpan < 0)
    out["kongpan_start"] = pd.Series(np.where(a10, 5.0, 0.0), index=df.index)
    out["kongpan_up"] = kongpan.where(rising_pos)
    out["kongpan_high"] = kongpan.where(high_control)
    out["main_exit"] = kongpan.where(falling_pos)
    out["main_capital"] = main_capital
    out["capital_trend"] = capital_trend
    out["resonance"] = cross(main_capital, capital_trend) & (kongpan > 0)
    return out


def fetch_bars_yf(symbol: str, period: str = "1y", interval: str = "1d") -> pd.DataFrame:
    """yfinance OHLCV normalized to the repo schema: date/open/high/low/close/volume.

    A-share symbols use the Yahoo suffix, e.g. "600519.SS" (Shanghai) or "000001.SZ".
    """
    import yfinance as yf

    raw = yf.download(symbol, period=period, interval=interval,
                      auto_adjust=False, progress=False)
    if isinstance(raw.columns, pd.MultiIndex):
        raw.columns = raw.columns.get_level_values(0)
    df = raw.rename(columns=str.lower).reset_index()
    df["date"] = pd.to_datetime(df["date"])
    keep = ["date", "open", "high", "low", "close", "volume"]
    return df[keep].dropna().sort_values("date").reset_index(drop=True)
