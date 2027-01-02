# -*- coding: utf-8 -*-
"""
因子分析与多因子策略计算引擎（无 Streamlit 依赖，便于单独验证）

设计口径：
- 因子池：9 个基本面因子，方向明确，先做年度 winsorize(1%,99%) → 年度 z-score
  → 可选行业内中性化 → 方向调整。
- 双轨目标：
  1) 基本面代理：次年 ROE 变化（ΔROE, pp）或次年 ROE 水平（%）
  2) 真实行情收益：t 年年报披露后（t+1 年 4 月末）买入，持有至 t+2 年 4 月末的后复权收益
- 所有检验均为「t 年因子 → t+1 年结果」，严格无未来函数。
"""
import numpy as np
import pandas as pd

# 因子名 -> (数据列, 方向 1=越大越好 / -1=越小越好, 中文标签, 简短解释)
FACTOR_SPECS = {
    "roe": ("roe", 1, "ROE", "股东回报率，盈利效率核心"),
    "gross_margin": ("gross_margin", 1, "毛利率", "产品定价权与成本转嫁能力"),
    "net_margin": ("net_margin", 1, "净利率", "最终盈利转化水平"),
    "revenue_growth": ("revenue_growth", 1, "营收增速", "规模扩张速度"),
    "profit_growth": ("profit_growth", 1, "利润增速", "盈利成长速度"),
    "cashflow_to_profit": ("cashflow_to_profit", 1, "现金含量", "经营现金流/净利润，利润含金量"),
    "debt_ratio": ("debt_ratio", -1, "低杠杆", "资产负债率取反，财务稳健度"),
    "ar_growth_gap": ("ar_growth_gap", -1, "应收克制", "应收增速−营收增速取反，回款质量"),
    "inventory_growth_gap": ("inventory_growth_gap", -1, "存货克制", "存货增速−营收增速取反，去库存压力"),
}

TARGETS = {
    "fund_delta": "次年 ROE 变化（pp）",
    "fund_level": "次年 ROE 水平（%）",
    "ret": "披露后持有期收益（%）",
}

RISK_FREE = 0.02  # 夏普比率无风险利率假设 2%


def build_factor_panel(df_all, price_df=None):
    """构造 t 年因子与 t+1 年目标的配对面板。"""
    d = df_all.sort_values(["code", "year"]).reset_index(drop=True).copy()
    d["code"] = d["code"].astype(str).str.zfill(6)
    base_cols = ["code", "name", "industry", "year"] + [v[0] for v in FACTOR_SPECS.values()]
    base = d[[c for c in base_cols if c in d.columns]].copy()

    # 极端现金含量与 >100pp 的增速差置空，避免异常值主导
    if "cashflow_to_profit" in base:
        base["cashflow_to_profit"] = base["cashflow_to_profit"].clip(-5, 5)
    for c in ("ar_growth_gap", "inventory_growth_gap"):
        if c in base:
            base[c] = base[c].mask(base[c].abs() > 100)

    nxt = d[["code", "year", "roe", "revenue_growth"]].copy()
    nxt["year"] = nxt["year"] - 1
    nxt = nxt.rename(columns={"roe": "roe_next", "revenue_growth": "rev_growth_next"})
    p = base.merge(nxt, on=["code", "year"], how="inner")
    p["fund_delta"] = p["roe_next"] - p["roe"]
    p["fund_level"] = p["roe_next"]
    p["ret"] = np.nan

    if price_df is not None and not price_df.empty:
        pv = price_df.copy()
        pv["code"] = pv["code"].astype(str).str.zfill(6)
        ret_cols = [f"ret_{y}" for y in range(2021, 2025) if f"ret_{y}" in pv.columns]
        long = pv[["code"] + ret_cols].melt(id_vars="code", var_name="year", value_name="ret")
        long["year"] = long["year"].str.replace("ret_", "", regex=False).astype(int)
        p = p.drop(columns=["ret"]).merge(long[["code", "year", "ret"]], on=["code", "year"], how="left")

    # 百分数形式用于展示，目标内部统一保留原单位（ret 为小数，展示时 ×100）
    p["ret_pct"] = p["ret"] * 100.0
    return p


def preprocess(panel, factor_keys, neutral=True, winsor=True):
    """按年度去极值、标准化、行业中性化与方向调整，返回 (面板副本, 处理后列名字典, 有效样本行索引)。"""
    out = panel.copy()
    z_cols = {}
    valid = pd.Series(True, index=out.index)
    for key in factor_keys:
        if key not in FACTOR_SPECS:
            continue
        col, direction, _, _ = FACTOR_SPECS[key]
        if col not in out.columns:
            continue
        zc = f"z_{key}"
        s = pd.to_numeric(out[col], errors="coerce")
        if winsor:
            def _w(g):
                lo, hi = g.quantile(0.01), g.quantile(0.99)
                return g.clip(lo, hi)
            s = s.groupby(out["year"]).transform(_w)

        def _z(g):
            std = g.std(ddof=0)
            return (g - g.mean()) / std if std and std > 1e-9 else pd.Series(np.nan, index=g.index)

        s = s.groupby(out["year"]).transform(_z)
        if neutral and "industry" in out.columns:
            s = s - s.groupby([out["year"], out["industry"]]).transform("mean")
        out[zc] = s * direction
        z_cols[key] = zc
        valid &= out[zc].notna()
    return out, z_cols, valid


def _spearman(x, y):
    """用秩相关的 Pearson 实现 Spearman，避免额外依赖 scipy。"""
    if len(x) < 10:
        return np.nan
    rx = pd.Series(x).rank()
    ry = pd.Series(y).rank()
    if rx.std() < 1e-9 or ry.std() < 1e-9:
        return np.nan
    return float(rx.corr(ry))


def ic_table(panel, z_cols, target, years=None):
    """计算逐因子 Rank IC、年度 IC、ICIR 与 Top-Bottom 分层差。"""
    sub = panel.copy()
    if years:
        sub = sub[sub["year"].isin(years)]
    sub = sub.dropna(subset=[target])
    rows = []
    yearly = {}
    for key, zc in z_cols.items():
        d = sub.dropna(subset=[zc, target])
        if d.empty:
            continue
        ic = _spearman(d[zc], d[target])
        by_year = {}
        for y, g in d.groupby("year"):
            by_year[y] = _spearman(g[zc], g[target])
        yearly[key] = by_year
        ic_s = pd.Series(by_year, dtype=float).dropna()
        icir = float(ic_s.mean() / ic_s.std(ddof=1)) if len(ic_s) >= 2 and ic_s.std(ddof=1) > 1e-9 else np.nan
        # 五分层 Top-Bottom 目标差
        try:
            q = pd.qcut(d[zc], 5, labels=False, duplicates="drop")
            top = d.loc[q == q.max(), target].mean()
            bot = d.loc[q == q.min(), target].mean()
            spread = float(top - bot)
        except Exception:
            spread = np.nan
        rows.append({
            "因子": FACTOR_SPECS[key][2],
            "方向": "正向" if FACTOR_SPECS[key][1] > 0 else "反向",
            "Rank IC": round(ic, 4) if pd.notna(ic) else np.nan,
            "ICIR": round(icir, 2) if pd.notna(icir) else np.nan,
            "IC>0年数": f"{int((ic_s > 0).sum())}/{len(ic_s)}",
            "Top-Bottom差": round(spread, 3) if pd.notna(spread) else np.nan,
            "有效样本": int(len(d)),
        })
    res = pd.DataFrame(rows)
    if not res.empty:
        res = res.sort_values("Rank IC", ascending=False, na_position="last").reset_index(drop=True)
    return res, pd.DataFrame(yearly).T if yearly else pd.DataFrame()


def layer_profile(panel, zc, target, n_layers=5):
    """单因子分层：按处理后因子值分为 n 层，统计各层目标均值与样本数。"""
    d = panel.dropna(subset=[zc, target]).copy()
    if d.empty:
        return pd.DataFrame()
    try:
        d["分层"] = pd.qcut(d[zc], n_layers, labels=False, duplicates="drop")
    except Exception:
        return pd.DataFrame()
    g = d.groupby("分层").agg(
        样本数=(target, "size"),
        目标均值=(target, "mean"),
        目标中位数=(target, "median"),
    ).reset_index()
    g["分层"] = g["分层"].apply(lambda i: f"第 {int(i)+1} 层" + ("（最高）" if i == g["分层"].max() else "（最低）" if i == 0 else ""))
    return g


def factor_corr(panel, z_cols):
    """处理后因子相关性矩阵（秩相关，无 scipy 依赖）。"""
    cols = list(z_cols.values())
    if not cols:
        return pd.DataFrame()
    c = panel[cols].rank().corr()
    c.index = [FACTOR_SPECS[k][2] for k in z_cols]
    c.columns = c.index
    return c


def build_composite(out, z_cols, weights=None):
    """按权重合成因子得分（z 分数加权平均，越高越优）。"""
    keys = list(z_cols.keys())
    if weights is None:
        w = {k: 1.0 / len(keys) for k in keys}
    else:
        w = {k: float(weights.get(k, 0.0)) for k in keys}
    total = sum(w.values())
    if total <= 0:
        return pd.Series(np.nan, index=out.index)
    comp = pd.Series(0.0, index=out.index)
    used = 0.0
    for k, zc in z_cols.items():
        wk = w[k]
        if wk <= 0:
            continue
        comp = comp + out[zc].fillna(0.0) * wk
        used += wk
    return comp / used if used > 0 else pd.Series(np.nan, index=out.index)


def strategy_eval(panel, z_cols, weights, target, top_n=20, years=None):
    """年度调仓多因子组合评估：Top-N / Bottom-N / 全样本等权基准。"""
    d = panel.copy()
    d["comp"] = build_composite(d, z_cols, weights)
    # 至少一半因子有值才纳入排序，缺失因子按中性 0 分处理
    min_k = max(1, int(np.ceil(len(z_cols) / 2)))
    cnt = d[list(z_cols.values())].notna().sum(axis=1)
    d = d.loc[cnt >= min_k].dropna(subset=["comp", target])
    if years:
        d = d[d["year"].isin(years)]
    if d.empty:
        return {"yearly": pd.DataFrame(), "holdings": pd.DataFrame(), "metrics": {}}

    rows = []
    for y, g in d.groupby("year"):
        g = g.sort_values("comp", ascending=False)
        top = g.head(top_n)
        bot = g.tail(top_n)
        base = g
        rows.append({
            "年份": int(y),
            "有效样本": int(len(g)),
            "Top组合": float(top[target].mean()),
            "基准(全样本)": float(base[target].mean()),
            "Bottom组合": float(bot[target].mean()),
            "超额": float(top[target].mean() - base[target].mean()),
            "Top胜率(%)": float((top[target] > base[target].mean()).mean() * 100) if target != "ret" else float((top[target] > 0).mean() * 100),
            "Top中位": float(top[target].median()),
            "Top股票数": int(len(top)),
        })
    yearly = pd.DataFrame(rows).sort_values("年份").reset_index(drop=True)

    # 最新一年持仓明细
    last_y = int(d["year"].max())
    hold = d[d["year"] == last_y].sort_values("comp", ascending=False).head(top_n)[
        ["code", "name", "industry", "comp", target, "roe", "gross_margin", "cashflow_to_profit", "debt_ratio"]
    ].copy()
    hold = hold.rename(columns={"comp": "因子综合分", target: "目标值"})
    hold["因子综合分"] = hold["因子综合分"].round(3)
    for c in ["目标值", "roe", "gross_margin", "cashflow_to_profit", "debt_ratio"]:
        if c in hold:
            hold[c] = hold[c].round(2)

    metrics = {}
    if not yearly.empty:
        if target == "ret":
            seq = yearly["Top组合"].values
            bseq = yearly["基准(全样本)"].values
            n = len(seq)
            nav = np.cumprod(1 + seq)
            bnav = np.cumprod(1 + bseq)
            cagr = nav[-1] ** (1 / n) - 1 if nav[-1] > 0 else np.nan
            bcagr = bnav[-1] ** (1 / n) - 1 if bnav[-1] > 0 else np.nan
            vol = float(np.std(seq, ddof=1)) if n >= 2 else np.nan
            sharpe = (float(np.mean(seq)) - RISK_FREE) / vol if vol and vol > 1e-9 else np.nan
            peak = np.maximum.accumulate(np.r_[1.0, nav])[1:]
            mdd = float(np.min(nav / peak - 1.0))
            ex = yearly["超额"].values
            ir = float(np.mean(ex) / np.std(ex, ddof=1)) if n >= 2 and np.std(ex, ddof=1) > 1e-9 else np.nan
            metrics = {
                "年化收益(%)": round(cagr * 100, 2),
                "基准年化(%)": round(bcagr * 100, 2),
                "年化超额(%)": round((cagr - bcagr) * 100, 2),
                "夏普比率": round(sharpe, 2) if pd.notna(sharpe) else np.nan,
                "最大回撤(%)": round(mdd * 100, 2),
                "信息比率": round(ir, 2) if pd.notna(ir) else np.nan,
                "年度胜率(%)": round(float(np.mean(ex > 0) * 100), 1),
                "有效年数": n,
            }
        else:
            ex = yearly["超额"].values
            metrics = {
                "Top平均次年ΔROE(pp)": round(float(yearly["Top组合"].mean()), 2),
                "基准平均ΔROE(pp)": round(float(yearly["基准(全样本)"].mean()), 2),
                "平均超额ΔROE(pp)": round(float(np.mean(ex)), 2),
                "跑赢基准年数": f"{int((ex > 0).sum())}/{len(ex)}",
                "Top次年ROE中位(%)": round(float(yearly["Top中位"].median()), 2),
                "有效年数": len(yearly),
            }
    return {"yearly": yearly, "holdings": hold, "metrics": metrics}
