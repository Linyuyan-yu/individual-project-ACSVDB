# -*- coding: utf-8 -*-
"""
大消费行业批量拉数脚本（AkShare 东财数据中心批量报表）

相比逐公司拉取（42 家 × 3 接口 = 126 次调用），本脚本按报告期一次性
拉取全市场报表，5 年 × 3 表 = 15 次调用即可覆盖 1000 家公司。

口径：大消费 12 大类（申万/东财二级行业映射），按 2025 年营业总收入
降序取前 1000 家。数据为 2021-2025 年报真实财务数据。
"""
import os
import time
import pandas as pd
import akshare as ak

YEARS = [2021, 2022, 2023, 2024, 2025]
TOP_N = 1000
OUT_PATH = os.path.join(os.path.dirname(__file__), "financial_data.csv")

# 东财/申万二级行业 -> 大消费一级板块映射
INDUSTRY_MAP = {
    # 食品饮料
    "白酒Ⅱ": "食品饮料", "非白酒": "食品饮料", "饮料乳品": "食品饮料",
    "食品加工": "食品饮料", "休闲食品": "食品饮料", "调味发酵品Ⅱ": "食品饮料",
    # 家用电器
    "白色家电": "家用电器", "黑色家电": "家用电器", "小家电": "家用电器",
    "厨卫电器": "家用电器", "照明设备Ⅱ": "家用电器", "家电零部件Ⅱ": "家用电器",
    "其他家电Ⅱ": "家用电器",
    # 美容护理
    "化妆品": "美容护理", "个护用品": "美容护理", "医疗美容": "美容护理",
    # 商贸零售
    "一般零售": "商贸零售", "专业连锁Ⅱ": "商贸零售", "互联网电商": "商贸零售",
    "贸易Ⅱ": "商贸零售", "旅游零售Ⅱ": "商贸零售",
    # 纺织服饰
    "服装家纺": "纺织服饰", "纺织制造": "纺织服饰", "饰品": "纺织服饰",
    # 农林牧渔
    "农产品加工": "农林牧渔", "养殖业": "农林牧渔", "种植业": "农林牧渔",
    "饲料": "农林牧渔", "渔业": "农林牧渔", "动物保健Ⅱ": "农林牧渔",
    "林业Ⅱ": "农林牧渔", "农业综合Ⅱ": "农林牧渔",
    # 社会服务
    "旅游及景区": "社会服务", "酒店餐饮": "社会服务", "教育": "社会服务", "体育Ⅱ": "社会服务",
    # 文化传媒
    "影视院线": "文化传媒", "出版": "文化传媒", "游戏Ⅱ": "文化传媒",
    "数字媒体": "文化传媒", "广告营销": "文化传媒", "电视广播Ⅱ": "文化传媒",
    # 轻工家居
    "家居用品": "轻工家居", "造纸": "轻工家居", "包装印刷": "轻工家居", "文娱用品": "轻工家居",
    # 医药生物
    "化学制药": "医药生物", "中药Ⅱ": "医药生物", "生物制品": "医药生物",
    "医疗器械": "医药生物", "医疗服务": "医药生物", "医药商业": "医药生物",
    # 汽车消费
    "乘用车": "汽车消费", "商用车": "汽车消费", "摩托车及其他": "汽车消费",
    "汽车服务": "汽车消费", "汽车零部件": "汽车消费",
    # 消费电子
    "消费电子": "消费电子",
}


def fetch_with_retry(func, **kwargs):
    """批量接口偶发网络抖动，最多重试 3 次。"""
    for i in range(3):
        try:
            df = func(**kwargs)
            if isinstance(df, pd.DataFrame) and not df.empty:
                return df
        except Exception as e:
            print(f"  retry {i+1}: {type(e).__name__}: {str(e)[:100]}", flush=True)
            time.sleep(2)
    raise RuntimeError(f"接口调用失败: {func.__name__} {kwargs}")


def norm_code(s):
    return str(s).strip().zfill(6)


def pick(frame, cols, prefix=""):
    """挑选并重命名列，缺失列补 NaN。"""
    out = pd.DataFrame(index=frame.index)
    for src, dst in cols.items():
        col = f"{prefix}{src}"
        out[dst] = frame[col] if col in frame.columns else float("nan")
    return out


def main():
    print("=== 步骤 1：确定大消费 1000 家名单（按 2025 年报营业总收入）===", flush=True)
    yjbb_2025 = fetch_with_retry(ak.stock_yjbb_em, date="20251231")
    yjbb_2025["code"] = yjbb_2025["股票代码"].map(norm_code)
    yjbb_2025["细分行业"] = yjbb_2025["所处行业"]
    yjbb_2025["板块"] = yjbb_2025["细分行业"].map(INDUSTRY_MAP)
    yjbb_2025 = yjbb_2025.drop_duplicates(subset=["code"])

    pool = yjbb_2025[yjbb_2025["板块"].notna()].copy()
    pool["营收规模"] = pd.to_numeric(pool["营业总收入-营业总收入"], errors="coerce")
    pool = pool.sort_values("营收规模", ascending=False)
    target = pool.head(TOP_N)[["code", "股票简称", "板块", "细分行业"]].copy()
    target = target.rename(columns={"股票简称": "name", "板块": "industry"})
    code_to_name = dict(zip(target["code"], target["name"]))
    code_to_ind = dict(zip(target["code"], target["industry"]))
    print(f"大消费候选 {len(pool)} 家，取营收前 {len(target)} 家", flush=True)
    print("板块分布：", target["industry"].value_counts().to_dict(), flush=True)

    print("\n=== 步骤 2：按年批量拉取三张报表 ===", flush=True)
    by_year = {}
    for y in YEARS:
        d = f"{y}1231"
        print(f"--- {y} 年报 ---", flush=True)
        yj = fetch_with_retry(ak.stock_yjbb_em, date=d)
        zc = fetch_with_retry(ak.stock_zcfz_em, date=d)
        xj = fetch_with_retry(ak.stock_xjll_em, date=d)
        for f in (yj, zc, xj):
            f["code"] = f["股票代码"].map(norm_code)
        yj = yj.drop_duplicates(subset=["code"]).set_index("code")
        zc = zc.drop_duplicates(subset=["code"]).set_index("code")
        xj = xj.drop_duplicates(subset=["code"]).set_index("code")

        codes = [c for c in target["code"] if c in yj.index]
        print(f"  命中 {len(codes)}/{len(target)} 家", flush=True)

        part = pd.DataFrame(index=codes)
        part["code"] = codes
        part["name"] = [code_to_name.get(c, yj.loc[c, "股票简称"]) for c in codes]
        part["industry"] = [code_to_ind.get(c, "其他消费") for c in codes]
        part["year"] = y

        # 业绩报表指标
        part["roe"] = pd.to_numeric(yj.loc[codes, "净资产收益率"], errors="coerce")
        part["gross_margin"] = pd.to_numeric(yj.loc[codes, "销售毛利率"], errors="coerce")
        part["revenue_growth"] = pd.to_numeric(yj.loc[codes, "营业总收入-同比增长"], errors="coerce")
        part["profit_growth"] = pd.to_numeric(yj.loc[codes, "净利润-同比增长"], errors="coerce")
        rev = pd.to_numeric(yj.loc[codes, "营业总收入-营业总收入"], errors="coerce")
        net = pd.to_numeric(yj.loc[codes, "净利润-净利润"], errors="coerce")

        # 净利率 = 净利润 / 营业总收入 * 100
        part["net_margin"] = (net / rev * 100).where(rev > 0)

        # 资产负债表指标
        part["debt_ratio"] = pd.to_numeric(zc.loc[zc.index.intersection(codes), "资产负债率"], errors="coerce").reindex(codes)
        ar = pd.to_numeric(zc.loc[zc.index.intersection(codes), "资产-应收账款"], errors="coerce").reindex(codes)
        inv = pd.to_numeric(zc.loc[zc.index.intersection(codes), "资产-存货"], errors="coerce").reindex(codes)

        # 现金流量表指标
        ocf = pd.to_numeric(xj.loc[xj.index.intersection(codes), "经营性现金流-现金流量净额"], errors="coerce").reindex(codes)
        part["operating_cashflow"] = ocf
        # 现金含量 = 经营现金流 / 净利润（仅净利润为正时有意义）
        part["cashflow_to_profit"] = (ocf / net).where(net > 0)

        part["_ar"] = ar
        part["_inv"] = inv
        by_year[y] = part.reset_index(drop=True)

    print("\n=== 步骤 3：计算应收/存货增速差并输出 ===", flush=True)
    frames = []
    for idx, y in enumerate(YEARS):
        cur = by_year[y].copy()
        for col, gap in [("_ar", "ar_growth_gap"), ("_inv", "inventory_growth_gap")]:
            if idx == 0:
                cur[gap] = float("nan")
            else:
                prev = by_year[YEARS[idx - 1]].set_index("code")[col]
                prev_val = cur["code"].map(prev)
                yoy = (cur[col] / prev_val - 1) * 100
                gap_val = yoy - cur["revenue_growth"]
                # 基数过小导致的极端值置空
                gap_val = gap_val.where(gap_val.abs() <= 100)
                cur[gap] = gap_val
        frames.append(cur.drop(columns=["_ar", "_inv"]))

    out = pd.concat(frames, ignore_index=True)
    cols = ["code", "name", "industry", "year", "roe", "gross_margin", "net_margin",
            "revenue_growth", "profit_growth", "debt_ratio", "current_ratio",
            "operating_cashflow", "cashflow_to_profit", "ar_growth_gap", "inventory_growth_gap"]
    out["current_ratio"] = float("nan")
    out = out[cols].round(2)

    out.to_csv(OUT_PATH, index=False, encoding="utf-8-sig")
    print(f"\n完成：{OUT_PATH}", flush=True)
    print(f"行数 {len(out)} | 公司 {out['name'].nunique()} 家 | 行业 {out['industry'].nunique()} 个 | 年份 {sorted(out['year'].unique())}", flush=True)
    print("\n各字段非空率：", flush=True)
    for c in cols[4:]:
        print(f"  {c}: {out[c].notna().mean()*100:.1f}%", flush=True)
    print("\n2025年板块公司数：", flush=True)
    print(out[out.year == 2025].groupby("industry")["name"].nunique().sort_values(ascending=False).to_string(), flush=True)


if __name__ == "__main__":
    main()
