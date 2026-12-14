"""Daily OHLCV bars for A-share symbols via akshare, with disk cache.

Source chain: Eastmoney (stock_zh_a_hist_em) -> Tencent (stock_zh_a_hist_tx),
each with a retry. Tencent lacks pct_change, so it is derived from close."""

from __future__ import annotations

import hashlib
import time
from datetime import date, timedelta

import pandas as pd

from .universe import CACHE_DIR

_COLUMN_MAP_EM = {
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


def _normalize(raw: pd.DataFrame, source: str) -> pd.DataFrame:
    if source == "em":
        df = raw.rename(columns=_COLUMN_MAP_EM)
    else:
        df = raw.rename(columns={c: c.lower() for c in raw.columns})
    keep = ["date", "open", "high", "low", "close", "volume"] + (["pct_change"] if "pct_change" in df.columns else [])
    df = df[keep].copy()
    if "pct_change" not in df.columns or df["pct_change"].isna().all():
        df["pct_change"] = df["close"].pct_change() * 100
    df["date"] = pd.to_datetime(df["date"])
    return df.sort_values("date").reset_index(drop=True)


def _fetch_em(symbol: str, start: str, end: str, adjust: str) -> pd.DataFrame:
    import akshare as ak

    return _normalize(ak.stock_zh_a_hist_em(symbol=symbol, period="daily", start_date=start, end_date=end, adjust=adjust), "em")


def _fetch_tx(symbol: str, start: str, end: str, adjust: str) -> pd.DataFrame:
    import akshare as ak

    prefix = "sh" if symbol.startswith("6") else "sz"
    return _normalize(ak.stock_zh_a_hist_tx(symbol=f"{prefix}{symbol}", start_date=start, end_date=end, adjust=adjust), "tx")


def fetch_bars(symbol: str, start: str, end: str, adjust: str = "qfq", use_cache: bool = True) -> pd.DataFrame:
    """Return a DataFrame with date/open/high/low/close/volume/pct_change, oldest first."""
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    cache_file = _cache_file(symbol, start, end, adjust)
    if use_cache and cache_file.exists():
        df = pd.read_csv(cache_file)
        df["date"] = pd.to_datetime(df["date"])
        return df

    last_err: Exception | None = None
    for source, fetcher in (("em", _fetch_em), ("tx", _fetch_tx)):
        for attempt in range(2):
            try:
                df = fetcher(symbol, start, end, adjust)
                if not df.empty:
                    cache_file.parent.mkdir(parents=True, exist_ok=True)
                    df.to_csv(cache_file, index=False)
                    return df
                last_err = ValueError(f"{source}: empty")
            except Exception as exc:
                last_err = exc
            time.sleep(1.5)
    raise RuntimeError(f"all data sources failed for {symbol}: {last_err}")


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
