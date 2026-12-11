"""Daily OHLCV bars for A-share symbols via akshare (Eastmoney), with disk cache."""

from __future__ import annotations

import hashlib
from datetime import date, timedelta

import pandas as pd

from .universe import CACHE_DIR

_COLUMN_MAP = {
    "日期": "date",
    "开盘": "open",
    "收盘": "close",
    "最高": "high",
    "最低": "low",
    "成交量": "volume",
    "成交额": "amount",
    "涨跌幅": "pct_change",
}


def default_start(days: int = 400) -> str:
    return (date.today() - timedelta(days=days)).strftime("%Y%m%d")


def _cache_file(symbol: str, start: str, end: str, adjust: str) -> "CACHE_DIR.__class__":
    key = hashlib.md5(f"{symbol}|{start}|{end}|{adjust}".encode()).hexdigest()[:12]
    return CACHE_DIR / "bars" / f"{symbol}_{key}.csv"


def fetch_bars(symbol: str, start: str, end: str, adjust: str = "qfq", use_cache: bool = True) -> pd.DataFrame:
    """Return a DataFrame with date/open/high/low/close/volume/pct_change, oldest first."""
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    cache_file = _cache_file(symbol, start, end, adjust)
    if use_cache and cache_file.exists():
        df = pd.read_csv(cache_file)
        df["date"] = pd.to_datetime(df["date"])
        return df

    import akshare as ak

    raw = ak.stock_zh_a_hist_em(symbol=symbol, period="daily", start_date=start, end_date=end, adjust=adjust)
    df = raw.rename(columns=_COLUMN_MAP)
    df = df[["date", "open", "high", "low", "close", "volume", "pct_change"]]
    df["date"] = pd.to_datetime(df["date"])
    df = df.sort_values("date").reset_index(drop=True)
    cache_file.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(cache_file, index=False)
    return df


def fetch_name(symbol: str) -> str:
    """Best-effort stock name lookup; falls back to the code itself."""
    try:
        import akshare as ak

        info = ak.stock_individual_info_em(symbol=symbol)
        value = info.loc[info["item"] == "股票简称", "value"]
        if len(value):
            return str(value.iloc[0])
    except Exception:
        pass
    return symbol
