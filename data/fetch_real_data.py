"""
用 AkShare 拉取 A 股消费行业公司真实财务数据（2021-2025 年报）。
输出 data/financial_data.csv，字段与 app.py 完全对齐。

数据源：
- 新浪财务指标 stock_financial_analysis_indicator（比率类指标）
- 新浪资产负债表 stock_financial_report_sina（应收/存货绝对值，用于算增速差）

说明：免费、无需 token、无积分门槛。首次运行需联网，约 2-4 分钟。
"""
import os
import time
import csv
import random

import akshare as ak
import pandas as pd

# 真实 A 股代码映射（消费行业 42 家公司）
COMPANIES = {
    "白酒": [
        ("贵州茅台", "600519"), ("五粮液", "000858"), ("泸州老窖", "000568"),
        ("山西汾酒", "600809"), ("洋河股份", "002304"), ("今世缘", "603369"),
        ("古井贡酒", "000596"),
    ],
    "食品饮料": [
        ("伊利股份", "600887"), ("海天味业", "603288"), ("双汇发展", "000895"),
        ("中炬高新", "600872"), ("涪陵榨菜", "002507"), ("绝味食品", "603517"),
        ("三只松鼠", "300783"), ("洽洽食品", "002557"), ("安井食品", "603345"),
    ],
    "家用电器": [
        ("美的集团", "000333"), ("格力电器", "000651"), ("海尔智家", "600690"),
        ("海信家电", "000921"), ("苏泊尔", "002032"), ("老板电器", "002508"),
        ("飞科电器", "603868"), ("小熊电器", "002959"), ("石头科技", "688169"),
        ("科沃斯", "603486"),
    ],
    "美容护理": [
        ("珀莱雅", "603605"), ("贝泰妮", "300957"), ("上海家化", "600315"),
        ("丸美股份", "603983"), ("水羊股份", "300740"), ("华熙生物", "688363"),
        ("爱美客", "300896"), ("拉芳家化", "603630"),
    ],
    "商贸零售": [
        ("永辉超市", "601933"), ("家家悦", "603708"), ("红旗连锁", "002697"),
        ("天虹股份", "002419"), ("重庆百货", "600729"), ("南极电商", "002127"),
        ("小商品城", "600415"), ("步步高", "002251"),
    ],
}

YEARS = [2021, 2022, 2023, 2024, 2025]

FIELDS = [
    "code", "name", "industry", "year",
    "roe", "gross_margin", "net_margin", "revenue_growth", "profit_growth",
    "debt_ratio", "current_ratio", "operating_cashflow", "cashflow_to_profit",
    "ar_growth_gap", "inventory_growth_gap",
]

# 新浪比率接口列 -> app 字段的映射
RATIO_MAP = {
    "roe": "加权净资产收益率(%)",
    "gross_margin": "主营业务利润率(%)",
    "net_margin": "销售净利率(%)",
    "revenue_growth": "主营业务收入增长率(%)",
    "profit_growth": "净利润增长率(%)",
    "debt_ratio": "资产负债率(%)",
    "current_ratio": "流动比率",
    "cashflow_to_profit": "经营现金净流量与净利润的比率(%)",
}


def safe_float(v):
    try:
        if v is None or (isinstance(v, float) and pd.isna(v)):
            return None
        return round(float(v), 2)
    except (ValueError, TypeError):
        return None


def retry(fn, tries=3, wait=1.5):
    for i in range(tries):
        try:
            return fn()
        except Exception as e:
            if i == tries - 1:
                raise e
            time.sleep(wait * (i + 1))


def fetch_ratios(code):
    """拉比率类财务指标，返回 {year: {...}}"""
    df = retry(lambda: ak.stock_financial_analysis_indicator(symbol=code, start_year="2021"))
    df["日期"] = df["日期"].astype(str)
    ann = df[df["日期"].str.endswith("12-31")].copy()
    ann["year"] = ann["日期"].str[:4].astype(int)
    out = {}
    for _, row in ann.iterrows():
        y = row["year"]
        if y not in YEARS:
            continue
        rec = {}
        for field, col in RATIO_MAP.items():
            rec[field] = safe_float(row.get(col)) if col in df.columns else None
        out[y] = rec
    return out


def fetch_balance(code):
    """拉资产负债表，算应收/存货增速差，返回 {year: {...}}"""
    prefix = "sh" if code.startswith("6") else "sz"
    df = retry(lambda: ak.stock_financial_report_sina(symbol=prefix + code, indicator="资产负债表"))
    df["报告日"] = df["报告日"].astype(str)
    ann = df[df["报告日"].str.endswith("1231")].copy()
    ann["year"] = ann["报告日"].str[:4].astype(int)
    ann = ann[ann["year"].isin(YEARS)].set_index("year")
    out = {}
    for y in YEARS:
        rec = {"ar": None, "inv": None}
        if y in ann.index:
            rec["ar"] = safe_float(ann.loc[y, "应收账款"])
            rec["inv"] = safe_float(ann.loc[y, "存货"])
        out[y] = rec
    # 算增速差：本年增速 - 营收增速（用应收/存货同比）
    for y in YEARS:
        prev = y - 1
        gap_ar, gap_inv = None, None
        if y in out and prev in out:
            cur, old = out[y], out[prev]
            if cur["ar"] and old["ar"] and old["ar"] != 0 and cur["ar"] > 0:
                ar_growth = (cur["ar"] / old["ar"] - 1) * 100
                gap_ar = round(ar_growth, 2)
            if cur["inv"] and old["inv"] and old["inv"] != 0 and cur["inv"] > 0:
                inv_growth = (cur["inv"] / old["inv"] - 1) * 100
                gap_inv = round(inv_growth, 2)
        out.setdefault(y, {})["ar_yoy"] = gap_ar
        out.setdefault(y, {})["inv_yoy"] = gap_inv
    return out


def fetch_cashflow(code):
    """拉利润表的营业总收入，用于估算现金流绝对值的量级（每股现金流×股本更复杂，这里用现金流比率反推净利润）"""
    # 经营现金流绝对值 = 现金流/净利润比率 × 净利润；但净利润绝对值需另取
    # 简化：用东财摘要的经营现金流量净额
    try:
        df = retry(lambda: ak.stock_financial_abstract(symbol=code))
        out = {}
        for _, row in df.iterrows():
            if str(row["指标"]) == "经营现金流量净额":
                for y in YEARS:
                    col = f"{y}1231"
                    if col in df.columns and pd.notna(row.get(col)):
                        out[y] = safe_float(row[col])
                break
        return out
    except Exception:
        return {}


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    out = os.path.join(here, "financial_data.csv")
    rows = []
    total = sum(len(v) for v in COMPANIES.values())
    done = 0
    failed = []

    for industry, comps in COMPANIES.items():
        for name, code in comps:
            done += 1
            print(f"[{done}/{total}] {name} ({code}) ...", flush=True)
            try:
                ratios = fetch_ratios(code)
                time.sleep(0.3)
                balance = fetch_balance(code)
                time.sleep(0.3)
                cashflow = fetch_cashflow(code)
            except Exception as e:
                print(f"   FAIL: {type(e).__name__} {str(e)[:80]}", flush=True)
                failed.append(f"{name}({code})")
                time.sleep(1.0)
                continue

            for y in YEARS:
                r = ratios.get(y, {})
                b = balance.get(y, {})
                # 增速差 = 应收同比 - 营收同比（营收增速来自比率接口）
                rev_g = r.get("revenue_growth")
                ar_gap = None
                inv_gap = None
                if b.get("ar_yoy") is not None and rev_g is not None:
                    gap = b["ar_yoy"] - rev_g
                    ar_gap = round(gap, 2) if abs(gap) <= 100 else None  # 基数过小的极端值跳过
                if b.get("inv_yoy") is not None and rev_g is not None:
                    gap = b["inv_yoy"] - rev_g
                    inv_gap = round(gap, 2) if abs(gap) <= 100 else None

                rows.append({
                    "code": code,
                    "name": name,
                    "industry": industry,
                    "year": y,
                    "roe": r.get("roe"),
                    "gross_margin": r.get("gross_margin"),
                    "net_margin": r.get("net_margin"),
                    "revenue_growth": r.get("revenue_growth"),
                    "profit_growth": r.get("profit_growth"),
                    "debt_ratio": r.get("debt_ratio"),
                    "current_ratio": r.get("current_ratio"),
                    "operating_cashflow": cashflow.get(y),
                    "cashflow_to_profit": r.get("cashflow_to_profit"),
                    "ar_growth_gap": ar_gap,
                    "inventory_growth_gap": inv_gap,
                })
            time.sleep(0.2)

    result = pd.DataFrame(rows, columns=FIELDS)
    result.to_csv(out, index=False, encoding="utf-8-sig")
    print(f"\nWROTE {len(result)} rows -> {out}")
    print(f"成功公司: {total - len(failed)}/{total}")
    if failed:
        print("失败公司:", ", ".join(failed))
    # 数据完整性检查
    print("\n=== 字段非空率 ===")
    for c in FIELDS[4:]:
        rate = result[c].notna().mean() * 100
        print(f"  {c}: {rate:.0f}%")


if __name__ == "__main__":
    main()
