# -*- coding: utf-8 -*-
"""
大消费 1000 家公司历史行情收益抓取（AkShare 腾讯后复权日线）

口径（严格无未来函数）：
  t 年年报最晚于 t+1 年 4 月 30 日披露，因此以 t+1 年 4 月最后一个交易日
  后复权收盘价买入，持有至 t+2 年 4 月最后一个交易日卖出：
      ret_t = apr_close_(t+2) / apr_close_(t+1) - 1
  t=2025 的持有期需到 2027 年 4 月才结束，故 ret_2025 留空；
  可评估因子年份为 2021–2024（4 个完整持有期）。

东财 push2 单股行情接口对批量并发有限流，本脚本使用腾讯源 stock_zh_a_hist_tx。
每 50 只增量落盘到 data/price_cache.csv，重跑时自动跳过已成功缓存的代码。
输出 data/price_returns.csv 与 data/fetch_price_log.txt。
"""
import os
import time
import warnings
from concurrent.futures import ThreadPoolExecutor, as_completed

import pandas as pd
import akshare as ak

warnings.filterwarnings("ignore")

HERE = os.path.dirname(os.path.abspath(__file__))
FIN_PATH = os.path.join(HERE, "financial_data.csv")
CACHE_PATH = os.path.join(HERE, "price_cache.csv")
OUT_PATH = os.path.join(HERE, "price_returns.csv")
LOG_PATH = os.path.join(HERE, "fetch_price_log.txt")
START = "20201231"
END = "20261231"
MAX_WORKERS = 8
APR_YEARS = list(range(2021, 2027))
RET_YEARS = list(range(2021, 2025))  # 2025 需 2027-04 卖出价，尚未发生


def norm_code(s):
    return str(s).strip().zfill(6)


def tx_symbol(code):
    return ("sh" if code.startswith("6") else "sz") + code


def fetch_one(code):
    """返回 (code, dict_of_apr_close, error_msg)。"""
    last_err = ""
    for attempt in range(3):
        try:
            df = ak.stock_zh_a_hist_tx(
                symbol=tx_symbol(code),
                start_date=START,
                end_date=END,
                adjust="hfq",
            )
            if not isinstance(df, pd.DataFrame) or df.empty:
                raise ValueError("empty frame")
            df["date"] = df["date"].astype(str)
            df["ym"] = df["date"].str[:7]
            df["close"] = pd.to_numeric(df["close"], errors="coerce")
            apr = df[df["ym"].str.endswith("-04")].dropna(subset=["close"])
            out = {}
            for year in APR_YEARS:
                part = apr[apr["ym"] == f"{year}-04"]
                if not part.empty:
                    out[f"apr_close_{year}"] = float(part["close"].iloc[-1])
            return code, out, ""
        except Exception as e:
            last_err = f"{type(e).__name__}: {str(e)[:100]}"
            time.sleep(0.8 + attempt)
    return code, {}, last_err


def load_cache():
    if os.path.exists(CACHE_PATH):
        c = pd.read_csv(CACHE_PATH, dtype={"code": str})
        if "code" in c.columns:
            c["code"] = c["code"].str.zfill(6)
            return {r["code"]: {k: v for k, v in r.items() if k != "code" and pd.notna(v)}
                    for _, r in c.iterrows()}
    return {}


def save_cache(rows):
    frame = pd.DataFrame.from_dict(rows, orient="index")
    frame.index.name = "code"
    for y in APR_YEARS:
        col = f"apr_close_{y}"
        if col not in frame.columns:
            frame[col] = float("nan")
    frame = frame.reset_index()
    frame["code"] = frame["code"].astype(str).str.zfill(6)
    frame.to_csv(CACHE_PATH, index=False, encoding="utf-8-sig")


def main():
    fin = pd.read_csv(FIN_PATH, dtype={"code": str})
    codes = sorted({norm_code(c) for c in fin["code"]})
    rows = load_cache()
    todo = [c for c in codes if c not in rows]
    print(f"目标股票数: {len(codes)}  已有缓存: {len(rows)}  待抓取: {len(todo)}", flush=True)

    errors = []
    t0 = time.time()
    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as ex:
        futs = {ex.submit(fetch_one, c): c for c in todo}
        done = 0
        for fut in as_completed(futs):
            code, apr, err = fut.result()
            done += 1
            if apr:
                rows[code] = apr
            if err:
                errors.append((code, err))
            if done % 50 == 0:
                save_cache(rows)
                print(f"  进度 {done}/{len(todo)}  耗时 {time.time()-t0:.1f}s  失败 {len(errors)}", flush=True)
    save_cache(rows)

    frame = pd.DataFrame.from_dict(rows, orient="index")
    frame.index.name = "code"
    for y in APR_YEARS:
        col = f"apr_close_{y}"
        if col not in frame.columns:
            frame[col] = float("nan")

    for year in RET_YEARS:
        buy = f"apr_close_{year + 1}"
        sell = f"apr_close_{year + 2}"
        frame[f"ret_{year}"] = frame[sell] / frame[buy] - 1.0
    frame["ret_2025"] = float("nan")  # 未来持有期，明确留空

    frame = frame.reset_index()
    frame["code"] = frame["code"].astype(str).str.zfill(6)
    frame.to_csv(OUT_PATH, index=False, encoding="utf-8-sig")

    lines = [
        f"抓取完成: {time.strftime('%Y-%m-%d %H:%M:%S')}",
        f"目标股票数: {len(codes)}",
        f"有价格记录: {int(frame[[f'apr_close_{y}' for y in APR_YEARS]].notna().any(axis=1).sum())}",
        f"失败股票数: {len(errors)}",
        f"总耗时: {time.time()-t0:.1f}s",
        "年度持有期收益覆盖率:",
    ]
    for year in RET_YEARS:
        lines.append(f"  ret_{year}: {int(frame[f'ret_{year}'].notna().sum())} / {len(frame)}")
    if errors:
        lines.append("失败样例:")
        for c, e in errors[:10]:
            lines.append(f"  {c}: {e}")
    with open(LOG_PATH, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    print("\n".join(lines), flush=True)


if __name__ == "__main__":
    main()
