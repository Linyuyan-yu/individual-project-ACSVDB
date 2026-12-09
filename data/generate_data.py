"""生成 A 股消费行业财务分析演示数据（模拟数据，仅用于 Streamlit app 演示）。"""
import csv
import os
import random

random.seed(2026)

YEARS = list(range(2021, 2026))

# 各细分行业的指标基准区间：(min, max)
INDUSTRY_PROFILE = {
    "白酒": {
        "roe": (18, 33), "gross": (65, 92), "net": (25, 48),
        "rev": (2, 28), "profit": (0, 35), "debt": (12, 38),
        "current": (1.4, 4.0), "cfp": (0.85, 1.35),
    },
    "食品饮料": {
        "roe": (8, 22), "gross": (28, 60), "net": (6, 20),
        "rev": (-5, 22), "profit": (-10, 30), "debt": (25, 60),
        "current": (1.0, 2.6), "cfp": (0.7, 1.4),
    },
    "家用电器": {
        "roe": (10, 26), "gross": (18, 38), "net": (5, 14),
        "rev": (-8, 20), "profit": (-12, 28), "debt": (35, 68),
        "current": (1.0, 2.0), "cfp": (0.7, 1.4),
    },
    "美容护理": {
        "roe": (6, 25), "gross": (50, 82), "net": (8, 25),
        "rev": (-10, 40), "profit": (-15, 50), "debt": (18, 55),
        "current": (1.2, 3.0), "cfp": (0.6, 1.4),
    },
    "商贸零售": {
        "roe": (2, 14), "gross": (12, 32), "net": (1, 8),
        "rev": (-15, 18), "profit": (-25, 25), "debt": (45, 78),
        "current": (0.8, 1.6), "cfp": (0.4, 1.3),
    },
}

COMPANIES = {
    "白酒": ["贵州茅台", "五粮液", "泸州老窖", "山西汾酒", "洋河股份", "今世缘", "古井贡酒"],
    "食品饮料": ["伊利股份", "海天味业", "双汇发展", "中炬高新", "涪陵榨菜", "绝味食品", "三只松鼠", "洽洽食品", "安井食品"],
    "家用电器": ["美的集团", "格力电器", "海尔智家", "海信家电", "苏泊尔", "老板电器", "飞科电器", "小熊电器", "石头科技", "科沃斯"],
    "美容护理": ["珀莱雅", "贝泰妮", "上海家化", "丸美股份", "水羊股份", "华熙生物", "爱美客", "拉芳家化"],
    "商贸零售": ["永辉超市", "家家悦", "红旗连锁", "天虹股份", "重庆百货", "南极电商", "小商品城", "步步高"],
}

# 人为设置的风险公司：制造"应收账款异常"或"现金流连续为负"信号
RISK_COMPANIES = {
    "步步高": "ar",       # 应收账款增速远高于营收增速
    "南极电商": "cash",   # 经营现金流连续为负
    "三只松鼠": "ar",
}

FIELDS = [
    "code", "name", "industry", "year",
    "roe", "gross_margin", "net_margin", "revenue_growth", "profit_growth",
    "debt_ratio", "current_ratio", "operating_cashflow", "cashflow_to_profit",
    "ar_growth_gap", "inventory_growth_gap",
]


def rnd(lo, hi):
    return round(random.uniform(lo, hi), 2)


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    out = os.path.join(here, "financial_data.csv")
    rows = []
    code = 600000

    for industry, names in COMPANIES.items():
        p = INDUSTRY_PROFILE[industry]
        for name in names:
            code += random.randint(3, 40)
            risk = RISK_COMPANIES.get(name)
            # 每家公司有自己的"体质"系数，使不同公司之间有稳定差异
            quality = random.uniform(0.75, 1.25)
            for year in YEARS:
                trend = (year - 2021) * 0.35
                roe = rnd(p["roe"][0], p["roe"][1]) * quality + trend * 0.2
                gross = rnd(p["gross"][0], p["gross"][1]) * (0.95 + 0.1 * quality)
                net = rnd(p["net"][0], p["net"][1]) * quality
                rev = rnd(p["rev"][0], p["rev"][1]) + trend
                profit = rnd(p["profit"][0], p["profit"][1]) + trend * 1.3
                debt = rnd(p["debt"][0], p["debt"][1]) / max(quality, 0.6)
                current = rnd(p["current"][0], p["current"][1]) * quality
                cfp = rnd(p["cfp"][0], p["cfp"][1]) * quality

                ar_gap = rnd(-8, 8)
                inv_gap = rnd(-8, 8)
                cashflow = round(rev * (0.3 + random.random() * 0.4) + 2, 2)

                if risk == "ar":
                    ar_gap = rnd(18, 40)
                    inv_gap = rnd(10, 25)
                elif risk == "cash":
                    if year >= 2021:
                        cashflow = -abs(rnd(1, 12))
                        cfp = -abs(rnd(0.1, 0.8))

                rows.append({
                    "code": f"{code:06d}",
                    "name": name,
                    "industry": industry,
                    "year": year,
                    "roe": round(roe, 2),
                    "gross_margin": round(gross, 2),
                    "net_margin": round(net, 2),
                    "revenue_growth": round(rev, 2),
                    "profit_growth": round(profit, 2),
                    "debt_ratio": round(debt, 2),
                    "current_ratio": round(current, 2),
                    "operating_cashflow": cashflow,
                    "cashflow_to_profit": round(cfp, 2),
                    "ar_growth_gap": round(ar_gap, 2),
                    "inventory_growth_gap": round(inv_gap, 2),
                })

    with open(out, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)

    print(f"WROTE {len(rows)} rows -> {out}")
    print(f"COMPANIES: {len(COMPANIES)} groups / {sum(len(v) for v in COMPANIES.values())} companies")


if __name__ == "__main__":
    main()
