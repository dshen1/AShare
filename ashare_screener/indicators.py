"""Bridge to the indicatorts (TypeScript) engine: computes all screener
indicators for one symbol's bars by piping JSON through `node dist/indicators/engine.js`."""

from __future__ import annotations

import hashlib
import json
import subprocess
from pathlib import Path

import pandas as pd

from .universe import CACHE_DIR

REPO_ROOT = Path(__file__).resolve().parent.parent
ENGINE_JS = REPO_ROOT / "dist" / "indicators" / "engine.js"

INDICATOR_COLUMNS = [
    "bbUpper", "bbMiddle", "bbLower", "bbw", "bbwEma", "atr", "tr",
    "kcUpper", "kcMiddle", "kcLower", "dcUpper", "dcMiddle", "dcLower",
    "obv", "mfi", "cmf", "vwap",
    "bop", "psar", "psarTrend", "ao", "co",
    "ichimokuTenkan", "ichimokuKijun", "ichimokuSsa", "ichimokuSsb", "ichimokuLagging",
    "nvi", "ad",
]


def ensure_engine_built() -> None:
    if not ENGINE_JS.exists():
        subprocess.run(["npm", "run", "build"], cwd=REPO_ROOT, check=True)


def compute_indicators(df: pd.DataFrame, use_cache: bool = True) -> pd.DataFrame:
    """Return `df` with one indicator column per entry in INDICATOR_COLUMNS."""
    if df.empty:
        raise ValueError("empty bars dataframe")
    key = hashlib.md5(
        json.dumps(
            {
                "dates": df["date"].astype(str).tolist(),
                "close": df["close"].round(6).tolist(),
                "volume": df["volume"].round(2).tolist(),
            }
        ).encode()
    ).hexdigest()[:12]
    cache_file = CACHE_DIR / "indicators" / f"{key}.csv"
    if use_cache and cache_file.exists():
        cached = pd.read_csv(cache_file)
        out = df.reset_index(drop=True).copy()
        for col in INDICATOR_COLUMNS:
            out[col] = cached[col].values
        return out

    ensure_engine_built()
    payload = json.dumps(
        {
            "symbol": "",
            "dates": [d.strftime("%Y-%m-%d") for d in df["date"]],
            "open": df["open"].tolist(),
            "high": df["high"].tolist(),
            "low": df["low"].tolist(),
            "close": df["close"].tolist(),
            "volume": df["volume"].tolist(),
        }
    )
    proc = subprocess.run(
        ["node", str(ENGINE_JS)],
        input=payload,
        capture_output=True,
        text=True,
        timeout=120,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"indicator engine failed: {proc.stderr[:500]}")
    result = json.loads(proc.stdout)

    out = df.reset_index(drop=True).copy()
    for col in INDICATOR_COLUMNS:
        out[col] = result[col]
    cache_file.parent.mkdir(parents=True, exist_ok=True)
    out[INDICATOR_COLUMNS].to_csv(cache_file, index=False)
    return out
