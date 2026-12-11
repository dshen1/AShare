"""Universe of the top heavy weights favored by the national team.

Primary source: CSI 300 constituent weights from CSI Index (via akshare).
Fallback: an embedded list of the largest CSI 300 heavy weights, used when the
CSI index endpoints are unreachable.
"""

from __future__ import annotations

import os
from pathlib import Path

import pandas as pd

CACHE_DIR = Path(os.environ.get("ASHARE_CACHE_DIR", ".cache"))

NATIONAL_TEAM_CODES: set[str] = {
    "601398", "601288", "601988", "600028", "601857", "601088", "600900",
    "601628", "601318", "601319", "601601", "601336",
    "600036", "601166", "600000", "600016", "601818", "000001",
    "600030", "601211", "601066", "600519", "601668",
}

FALLBACK_TOP100: list[tuple[str, str]] = [
    ("600519", "贵州茅台"), ("601318", "中国平安"), ("300750", "宁德时代"),
    ("601398", "工商银行"), ("600036", "招商银行"), ("601857", "中国石油"),
    ("601288", "农业银行"), ("601988", "中国银行"), ("600028", "中国石化"),
    ("601628", "中国人寿"), ("000858", "五粮液"), ("601166", "兴业银行"),
    ("600030", "中信证券"), ("601012", "隆基绿能"), ("600000", "浦发银行"),
    ("601601", "中国太保"), ("600887", "伊利股份"), ("601668", "中国建筑"),
    ("601319", "中国人保"), ("601818", "光大银行"), ("600016", "民生银行"),
    ("000001", "平安银行"), ("000002", "万科A"), ("601211", "国泰君安"),
    ("600104", "上汽集团"), ("601088", "中国神华"), ("600050", "中国联通"),
    ("601899", "紫金矿业"), ("600031", "三一重工"), ("601919", "中远海控"),
    ("600905", "中芯国际"), ("601138", "工业富联"), ("600276", "恒瑞医药"),
    ("601360", "三六零"), ("000333", "美的集团"), ("601888", "中国中免"),
    ("600690", "青岛啤酒"), ("600309", "万华化学"), ("601669", "中国电建"),
    ("600585", "海螺水泥"), ("601766", "中国中车"), ("601989", "中国重工"),
    ("601800", "中国交建"), ("600029", "南方航空"), ("601111", "中国国航"),
    ("600011", "华能国际"), ("600900", "长江电力"), ("601985", "中国核电"),
    ("601898", "中煤能源"), ("600547", "山东黄金"), ("600048", "保利发展"),
    ("601390", "中国中铁"), ("601186", "中国铁建"), ("600019", "宝钢股份"),
    ("601006", "大秦铁路"), ("601618", "中国中冶"), ("600271", "航天信息"),
    ("000063", "中兴通讯"), ("002415", "海康威视"), ("000725", "京东方A"),
    ("002594", "比亚迪"), ("300059", "东方财富"), ("000776", "广发证券"),
    ("601066", "中信建投"), ("601728", "中国电信"), ("601336", "新华保险"),
    ("600038", "海天味业"), ("603259", "药明康德"), ("300014", "亿纬锂能"),
    ("002714", "牧原股份"), ("601231", "环旭电子"), ("600893", "航发动力"),
    ("600741", "华域汽车"), ("601688", "华泰证券"), ("600703", "三安光电"),
    ("600115", "东方航空"), ("600009", "上海机场"), ("600795", "国电电力"),
    ("601991", "大唐发电"), ("600886", "国投电力"), ("600188", "兖矿能源"),
    ("600111", "北方稀土"), ("600170", "申能股份"), ("600010", "包钢股份"),
    ("601992", "金隅集团"), ("601155", "东航物流"),
]


def _fallback_universe(limit: int) -> pd.DataFrame:
    seen: set[str] = set()
    rows = []
    for code, name in FALLBACK_TOP100:
        if code in seen:
            continue
        seen.add(code)
        rows.append({"code": code, "name": name, "weight": None, "national_team": code in NATIONAL_TEAM_CODES})
    return pd.DataFrame(rows).head(limit)


def get_universe(limit: int = 100, use_cache: bool = True) -> pd.DataFrame:
    """Return the top-`limit` heavy weights as a DataFrame with columns code/name/weight."""
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    cache_file = CACHE_DIR / f"universe_top{limit}.csv"
    if use_cache and cache_file.exists():
        df = pd.read_csv(cache_file, dtype={"code": str})
        if "national_team" not in df.columns:
            df["national_team"] = df["code"].isin(NATIONAL_TEAM_CODES)
        return df

    try:
        import akshare as ak

        cons = ak.index_stock_cons_weight_csindex(symbol="000300.SH")
        cons = cons.rename(columns={"成分券代码": "code", "成分券名称": "name"})
        weight_col = next((c for c in cons.columns if "权重" in c), None)
        cons["code"] = cons["code"].astype(str).str.split(".").str[0]
        if weight_col:
            cons["weight"] = pd.to_numeric(cons[weight_col], errors="coerce")
            cons = cons.sort_values("weight", ascending=False)
        else:
            cons["weight"] = None
        df = cons[["code", "name", "weight"]].drop_duplicates("code").head(limit)
        df["national_team"] = df["code"].isin(NATIONAL_TEAM_CODES)
        df.to_csv(cache_file, index=False)
        return df
    except Exception:
        df = _fallback_universe(limit)
        df.to_csv(cache_file, index=False)
        return df
