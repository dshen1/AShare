# AShare — 国家队青睐重仓股筛选器 (Top 100 Heavy Weights Screener)

A-share screener for the top 100 CSI 300 heavy weights (the names the national team
favors: big banks, insurers, energy, liquor, telecom), with a volatility + volume
technical-indicator stack computed by [indicatorts](https://github.com/dshen1/indicatorts)
and a [Dash](https://dash.plotly.com/) (Plotly) dashboard.

## Indicators (via `indicatorts`)

| Category | Indicators |
| --- | --- |
| Volatility | Bollinger Bands (20,2), Bollinger Band Width (90), ATR(14), Keltner Channel (20), Donchian Channel (20) |
| Volume | OBV, MFI(14), CMF(20), VWAP, NVI, Accumulation/Distribution |
| Trend | Balance of Power (BOP), Parabolic SAR, Ichimoku Cloud |
| Momentum | Awesome Oscillator (AO), Chaikin Oscillator (CO) |

The TypeScript engine (`src/indicators/engine.ts`) reads OHLCV JSON on stdin and
writes all indicator series as JSON; the Python side calls it through
`node dist/indicators/engine.js` (`ashare_screener/indicators.py`).

## TongDaXin sub-chart indicators (pure Python)

`ashare_screener/subchart.py` converts a TongDaXin "副图指标" formula set (控盘度 control
degree, 主力资金流向 main-force capital flow, 资金/控盘共振信号) to pandas via
`compute_subchart(df)`. It runs on the normalized bars from `data.fetch_bars`, or straight
from yfinance with `fetch_bars_yf("600519.SS")` (needs `pip install yfinance`).

## Data

- Universe: CSI 300 constituent weights via akshare (`index_stock_cons_weight_csindex`), top 100 by weight.
- Fallback: embedded list of the largest CSI 300 heavy weights (`ashare_screener/universe.py`).
- Daily bars: akshare Eastmoney (`stock_zh_a_hist_em`, forward-adjusted). Results are cached under `.cache/`.

## Run

```bash
npm install && npm run build          # build the indicatorts engine
pip install -r requirements.txt
python -m ashare_screener.app          # http://127.0.0.1:8050
python -m ashare_screener.app --demo   # fully offline, synthetic bars
```

Dashboard: sortable/filterable screener table (close, chg%, ATR%, BB position, BBW,
MFI, CMF, OBV 5-day, vs VWAP%) plus a candlestick chart with BB/KC/DC overlays and
ATR/BBW/OBV/MFI/CMF/VWAP subplots.

## Tests

```bash
python tests/test_screener.py
```

## Notes

- Educational/research tool only; not investment advice.
- Eastmoney rate-limits aggressive polling; cached data under `.cache/` avoids refetching.
