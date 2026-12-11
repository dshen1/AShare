"""Dash dashboard: A-share heavy-weight screener with indicatorts volatility/volume indicators.

Run:  python -m ashare_screener.app [--demo] [--port 8050]
"""

from __future__ import annotations

import argparse

import dash
from dash import dcc, html, dash_table, Input, Output, State
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from .data import default_start, fetch_bars
from .indicators import compute_indicators
from .screener import build_screener, _synthetic_bars
from .universe import get_universe

OVERLAYS = {
    "bb": "Bollinger Bands (20,2)", "kc": "Keltner Channel (20)", "dc": "Donchian Channel (20)",
    "psar": "Parabolic SAR", "ichimoku": "Ichimoku Cloud", "vwap": "VWAP",
}
SUBPLOTS = {
    "atr": "ATR(14)", "bbw": "BB Width", "obv": "OBV", "mfi": "MFI(14)", "cmf": "CMF(20)",
    "bop": "BOP", "ao": "AO", "co": "Chaikin Osc", "nvi": "NVI", "ad": "A/D Line",
}

TABLE_COLUMNS = [
    ("national_team", "国家队"), ("code", "代码"), ("name", "名称"), ("close", "收盘价"), ("chg_pct", "涨跌%"),
    ("atr_pct", "ATR%"), ("bb_pos", "BB位置"), ("bbw", "BBW"), ("mfi", "MFI"),
    ("cmf", "CMF"), ("obv_5d", "OBV5日"), ("vs_vwap_pct", "vs VWAP%"),
]

app = dash.Dash(__name__)
app.title = "A股重仓股筛选器 · 国家队青睐 Top100"

app.layout = html.Div(
    [
        html.H2("A股重仓股筛选器 — 国家队青睐 Top 100 Heavy Weights"),
        html.Div("数据: akshare (东方财富) · 指标: indicatorts (BB/BBW, ATR, Keltner, Donchian, VWAP, PSAR, Ichimoku, OBV, MFI, CMF, BOP, AO, Chaikin Osc, NVI, A/D)",
                 style={"color": "#666", "marginBottom": "12px"}),
        html.Div(
            [
                html.Label("Universe 大小"),
                dcc.Dropdown(id="universe-size", options=[30, 60, 86, 100], value=100, clearable=False, style={"width": "120px"}),
                html.Label("股票", style={"marginLeft": "16px"}),
                dcc.Dropdown(id="symbol", clearable=False, style={"width": "220px"}),
                html.Label("回看天数", style={"marginLeft": "16px"}),
                dcc.Slider(id="lookback", min=60, max=250, step=10, value=250, marks={60: "60", 150: "150", 250: "250"}),
                html.Button("刷新数据", id="refresh", n_clicks=0, style={"marginLeft": "16px"}),
                dcc.Interval(id="auto-load", interval=800, max_intervals=1),
                dcc.Checklist(id="demo", options=[{"label": "离线演示数据", "value": "demo"}], value=[], style={"marginLeft": "16px"}),
            ],
            style={"display": "flex", "alignItems": "center", "gap": "4px", "flexWrap": "wrap"},
        ),
        html.Div(
            [
                html.Div([html.Label("主图叠加"), dcc.Checklist(id="overlays", options=[{"label": v, "value": k} for k, v in OVERLAYS.items()], value=["bb", "kc", "dc"], inline=True)]),
                html.Div([html.Label("副图指标"), dcc.Checklist(id="subplots", options=[{"label": v, "value": k} for k, v in SUBPLOTS.items()], value=["atr", "ao", "obv", "mfi", "cmf"], inline=True)]),
            ],
            style={"margin": "8px 0"},
        ),
        dcc.Store(id="screener-store"),
        html.H4("Screener 排名表"),
        dash_table.DataTable(
            id="screener-table",
            columns=[{"name": label, "id": key} for key, label in TABLE_COLUMNS],
            sort_action="native",
            filter_action="native",
            page_size=25,
            sort_by=[{"column_id": "national_team", "direction": "desc"}],
            style_table={"overflowX": "auto"},
            style_cell={"textAlign": "left", "padding": "4px 8px", "fontSize": 13},
            style_header={"fontWeight": "bold"},
            style_data_conditional=[
                {
                    "if": {"filter_query": '{national_team} = "★"'},
                    "backgroundColor": "rgba(255, 215, 0, 0.18)",
                    "fontWeight": "bold",
                }
            ],
        ),
        html.H4("K线与指标", style={"marginTop": "16px"}),
        dcc.Loading(dcc.Graph(id="chart", style={"height": "900px"})),
        html.Div(id="status", style={"color": "#888", "marginTop": "8px"}),
    ],
    style={"fontFamily": "sans-serif", "padding": "16px"},
)


@app.callback(
    Output("screener-store", "data"),
    Output("symbol", "options"),
    Output("symbol", "value"),
    Output("status", "children"),
    Input("refresh", "n_clicks"),
    Input("auto-load", "n_intervals"),
    State("universe-size", "value"),
    State("demo", "value"),
)
def refresh_screener(n_clicks, _auto, size, demo):
    is_demo = bool(demo and "demo" in demo)
    universe = get_universe(limit=int(size))
    df, errors = build_screener(
        universe,
        start=default_start(400),
        end=pd.Timestamp.today().strftime("%Y%m%d"),
        demo=is_demo,
    )
    options = [{"label": f"{r.code} {r.name}", "value": r.code} for r in df.itertuples()]
    value = options[0]["value"] if options else None
    source = "离线演示数据" if is_demo else "akshare 实时数据"
    status = f"已加载 {len(df)}/{len(universe)} 只股票 · {source} · 更新于 {pd.Timestamp.now():%Y-%m-%d %H:%M}"
    if errors:
        hint = "演示模式: --demo" if not is_demo else ""
        status += f" · {len(errors)} 只失败(如 {errors[0]})" + (f" · 网络受限时可试 {hint}" if hint else "")
    return df.to_dict("records"), options, value, status


@app.callback(
    Output("chart", "figure"),
    Input("symbol", "value"),
    Input("lookback", "value"),
    Input("overlays", "value"),
    Input("subplots", "value"),
    Input("demo", "value"),
)
def update_chart(symbol, lookback, overlays, subplots, demo):
    if not symbol:
        return go.Figure()
    demo = bool(demo and "demo" in demo)
    if demo:
        df = _synthetic_bars(symbol, symbol)
    else:
        universe = get_universe(limit=100)
        name = universe.loc[universe["code"] == symbol, "name"]
        df = fetch_bars(symbol, default_start(int(lookback) + 60), pd.Timestamp.today().strftime("%Y%m%d"))
    df = compute_indicators(df).tail(int(lookback))
    x = df["date"]

    n_sub = 1 + len(subplots)
    fig = make_subplots(
        rows=n_sub, cols=1, shared_xaxes=True, vertical_spacing=0.03,
        row_heights=[0.55] + [0.45 / max(len(subplots), 1)] * len(subplots),
        subplot_titles=[f"{symbol} 价格" + (f" {name.iloc[0]}" if not demo and len(name) else "")] + [SUBPLOTS[s] for s in subplots],
    )

    fig.add_trace(go.Candlestick(x=x, open=df["open"], high=df["high"], low=df["low"], close=df["close"], name="K线"), row=1, col=1)
    fig.add_trace(go.Bar(x=x, y=df["volume"], name="成交量", marker_color="rgba(120,120,120,0.4)", yaxis="y2"), row=1, col=1)

    overlay_traces = {
        "bb": [("bbUpper", "BB上轨", "rgba(255,165,0,0.8)"), ("bbMiddle", "BB中轨", "rgba(255,165,0,0.5)"), ("bbLower", "BB下轨", "rgba(255,165,0,0.8)")],
        "kc": [("kcUpper", "KC上轨", "rgba(0,176,240,0.8)"), ("kcMiddle", "KC中轨", "rgba(0,176,240,0.5)"), ("kcLower", "KC下轨", "rgba(0,176,240,0.8)")],
        "dc": [("dcUpper", "DC上轨", "rgba(146,208,80,0.8)"), ("dcMiddle", "DC中轨", "rgba(146,208,80,0.5)"), ("dcLower", "DC下轨", "rgba(146,208,80,0.8)")],
        "vwap": [("vwap", "VWAP", "rgba(255,99,71,0.9)")],
    }
    for key in overlays or []:
        if key == "psar":
            colors = df["psarTrend"].map({1: "rgba(0,176,80,0.9)", -1: "rgba(220,60,60,0.9)", 0: "rgba(150,150,150,0.9)"})
            fig.add_trace(go.Scatter(x=x, y=df["psar"], name="PSAR", mode="markers",
                                     marker=dict(color=colors, size=5, symbol="circle")), row=1, col=1)
            continue
        if key == "ichimoku":
            shift = 26
            fig.add_trace(go.Scatter(x=x, y=df["ichimokuTenkan"], name="Ichimoku Tenkan", line=dict(color="rgba(255,105,180,0.9)", width=1)), row=1, col=1)
            fig.add_trace(go.Scatter(x=x, y=df["ichimokuKijun"], name="Ichimoku Kijun", line=dict(color="rgba(65,105,225,0.9)", width=1)), row=1, col=1)
            cloud_x = list(x)[shift:]
            ssa = list(df["ichimokuSsa"])[: len(cloud_x)]
            ssb = list(df["ichimokuSsb"])[: len(cloud_x)]
            fig.add_trace(go.Scatter(x=cloud_x, y=ssa, name="Senkou A", line=dict(width=0), fillcolor="rgba(0,200,120,0.15)", fill="tonexty"), row=1, col=1)
            fig.add_trace(go.Scatter(x=cloud_x, y=ssb, name="Senkou B", line=dict(width=0), fillcolor="rgba(200,60,60,0.12)", showlegend=True), row=1, col=1)
            continue
        for col, label, color in overlay_traces[key]:
            fig.add_trace(go.Scatter(x=x, y=df[col], name=label, line=dict(color=color, width=1), mode="lines"), row=1, col=1)

    subplot_traces = {
        "atr": ("atr", "ATR", "rgba(255,99,132,0.9)", None),
        "bbw": ("bbw", "BBW", "rgba(153,102,255,0.9)", None),
        "obv": ("obv", "OBV", "rgba(60,186,186,0.9)", None),
        "mfi": ("mfi", "MFI", "rgba(255,159,64,0.9)", (20, 80)),
        "cmf": ("cmf", "CMF", "rgba(99,255,132,0.9)", (-0.2, 0.2)),
        "bop": ("bop", "BOP", "rgba(255,105,180,0.9)", (-1, 1)),
        "ao": ("ao", "AO", "rgba(80,160,255,0.9)", (0,)),
        "co": ("co", "Chaikin Osc", "rgba(255,200,60,0.9)", (0,)),
        "nvi": ("nvi", "NVI", "rgba(160,120,255,0.9)", None),
        "ad": ("ad", "A/D Line", "rgba(0,200,200,0.9)", None),
    }
    for i, key in enumerate(subplots or []):
        row = i + 2
        col, label, color, band = subplot_traces[key]
        fig.add_trace(go.Scatter(x=x, y=df[col], name=label, line=dict(color=color, width=1.2), mode="lines"), row=row, col=1)
        if band:
            for level in band:
                fig.add_hline(y=level, line_dash="dot", line_color="gray", row=row, col=1)

    fig.update_layout(
        yaxis2=dict(overlaying="y", side="right", showgrid=False, range=[0, df["volume"].max() * 4]),
        showlegend=True, xaxis_rangeslider_visible=False, height=900,
        margin=dict(l=40, r=40, t=40, b=30),
    )
    return fig


def main() -> None:
    parser = argparse.ArgumentParser(description="A-share heavy-weight screener dashboard")
    parser.add_argument("--demo", action="store_true", help="use synthetic data (offline)")
    parser.add_argument("--port", type=int, default=8050)
    parser.add_argument("--host", default="127.0.0.1")
    args = parser.parse_args()
    if args.demo:
        def _set_demo(component):
            if getattr(component, "id", None) == "demo":
                component.value = ["demo"]
                return
            for child in getattr(component, "children", []) or []:
                if hasattr(child, "id"):
                    _set_demo(child)

        _set_demo(app.layout)
    app.run(host=args.host, port=args.port, debug=False)


if __name__ == "__main__":
    main()
