"""
A 股消费行业财务分析可视化看板
基于开题报告设计：行业对比概览 / 条件筛选选股 / 公司详情分析 / 风险预警提示
数据为演示用模拟数据，正式使用时替换为 Tushare Pro 拉取的真实数据即可。
"""
import os
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

st.set_page_config(
    page_title="消费行业财务分析看板",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown("""
<style>
    .block-container { padding-top: 1.6rem; }
    .stTabs [data-baseweb="tab"] { font-size: 15px; font-weight: 600; }
    h1 { font-size: 30px !important; }
    .caption-note {
        background: #FFF7E6; border-left: 4px solid #FA8C16;
        padding: 10px 14px; border-radius: 4px; margin: 10px 0 18px 0;
        color: #613400; font-size: 13px;
    }
</style>
""", unsafe_allow_html=True)

DATA_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "financial_data.csv")

METRICS = {
    "净资产收益率 ROE (%)": "roe",
    "销售毛利率 (%)": "gross_margin",
    "销售净利率 (%)": "net_margin",
    "营业收入增速 (%)": "revenue_growth",
    "净利润增速 (%)": "profit_growth",
    "资产负债率 (%)": "debt_ratio",
    "流动比率": "current_ratio",
    "经营现金流/净利润": "cashflow_to_profit",
}

POSITIVE_COLS = ["roe", "gross_margin", "net_margin", "revenue_growth", "profit_growth", "cashflow_to_profit"]
NEGATIVE_COLS = ["debt_ratio"]

INDUSTRY_COLORS = {
    "白酒": "#C0392B", "食品饮料": "#2E86DE", "家用电器": "#27AE60",
    "美容护理": "#9B59B6", "商贸零售": "#E67E22",
}


@st.cache_data(show_spinner=False)
def load_data(path, mtime):
    if not os.path.exists(path):
        return None
    df = pd.read_csv(path)
    df["year"] = df["year"].astype(int)
    return df


def calc_score(df):
    """各指标 min-max 标准化后加权求综合得分（0-100）。"""
    out = df.copy()
    score = pd.Series(0.0, index=out.index)
    for col in POSITIVE_COLS + NEGATIVE_COLS:
        lo, hi = out[col].min(), out[col].max()
        if pd.isna(lo) or hi == lo:
            continue
        norm = (out[col] - lo) / (hi - lo)
        if col in NEGATIVE_COLS:
            norm = 1 - norm
        score = score + norm
    out["综合得分"] = (score / (len(POSITIVE_COLS) + len(NEGATIVE_COLS)) * 100).round(1)
    return out


def style_bar_colors(values):
    """中国习惯：正值为红，负值为绿。"""
    return ["#C0392B" if v >= 0 else "#27AE60" for v in values]


df_all = load_data(
    DATA_PATH,
    os.path.getmtime(DATA_PATH) if os.path.exists(DATA_PATH) else 0,
)
if df_all is None:
    st.error(f"未找到数据文件：{DATA_PATH}，请先运行 data/generate_data.py 或放入真实数据。")
    st.stop()

years = sorted(df_all["year"].unique())
industries = sorted(df_all["industry"].unique())

with st.sidebar:
    st.header("筛选设置")
    sel_industries = st.multiselect("细分行业", industries, default=industries)
    sel_year = st.selectbox("数据年份", years[::-1], index=0)
    st.divider()
    st.caption("说明：本看板为课程项目演示，当前使用模拟数据。请按开题报告方案替换为 Tushare Pro 真实财务数据。")
    st.caption(f"数据规模：{df_all['name'].nunique()} 家公司 × {len(years)} 年")

if not sel_industries:
    st.warning("请在左侧至少选择一个细分行业。")
    st.stop()

df = df_all[(df_all["industry"].isin(sel_industries)) & (df_all["year"] == sel_year)].copy()
latest_year = int(df_all["year"].max())

st.title("📊 A 股消费行业财务分析看板")
st.markdown('<div class="caption-note">⚠️ 当前为演示数据（非真实财务数据），仅用于展示看板功能与交互效果。投资有风险，本工具不构成任何投资建议。</div>', unsafe_allow_html=True)

c1, c2, c3, c4 = st.columns(4)
c1.metric("覆盖公司", f"{df['name'].nunique()} 家")
c2.metric("细分行业", f"{len(sel_industries)} 个")
c3.metric("数据年份", f"{sel_year} 年")
avg_roe = df["roe"].mean()
c4.metric("平均 ROE", f"{avg_roe:.1f}%", delta=f"{avg_roe - 10:.1f}pp", delta_color="normal")

tab1, tab2, tab3, tab4 = st.tabs(["📈 行业对比概览", "🔍 条件筛选选股", "🏢 公司详情分析", "⚠️ 风险预警提示"])

# ---------------- 模块一：行业对比概览 ----------------
with tab1:
    st.subheader("行业对比概览")
    st.caption(f"{sel_year} 年 · 按所选指标对各公司进行排序对比")
    default_metrics = ["roe", "gross_margin", "revenue_growth"]
    chosen = st.multiselect(
        "选择对比指标",
        list(METRICS.keys()),
        default=[k for k, v in METRICS.items() if v in default_metrics],
        key="overview_metrics",
    )
    if chosen:
        cols = [METRICS[k] for k in chosen]
        plot_df = df.sort_values(cols[0], ascending=False).head(20)
        fig = go.Figure()
        metric_colors = ["#C0392B", "#2E86DE", "#27AE60", "#9B59B6", "#E67E22", "#16A085", "#8E44AD", "#D35400"]
        for idx, col in enumerate(cols):
            label = [k for k, v in METRICS.items() if v == col][0]
            fig.add_trace(go.Bar(
                y=plot_df["name"], x=plot_df[col], name=label, orientation="h",
                marker_color=metric_colors[idx % len(metric_colors)],
                hovertemplate="%{y}<br>" + label + ": %{x:.2f}<extra></extra>",
            ))
        fig.update_layout(
            barmode="group", height=max(420, len(plot_df) * 26),
            xaxis_title="指标值", yaxis=dict(autorange="reversed"),
            legend=dict(orientation="h", y=1.08), margin=dict(l=10, r=20, t=50, b=10),
            plot_bgcolor="white",
        )
        st.plotly_chart(fig, width="stretch")
    with st.expander("查看完整数据表"):
        show_cols = ["name", "industry"] + [c for c in METRICS.values() if c in df.columns]
        st.dataframe(df[show_cols].sort_values("roe", ascending=False).round(2), width="stretch", hide_index=True)

# ---------------- 模块二：条件筛选选股 ----------------
with tab2:
    st.subheader("条件筛选选股")
    st.caption("拖动滑块设置筛选条件，系统自动筛选并计算综合得分（各指标标准化后加权）")
    f1, f2, f3 = st.columns(3)
    min_roe = f1.slider("ROE 不低于 (%)", -20, 40, 10, key="f_roe")
    min_gross = f2.slider("销售毛利率不低于 (%)", 0, 95, 20, key="f_gross")
    max_debt = f3.slider("资产负债率不高于 (%)", 10, 90, 60, key="f_debt")
    f4, f5, f6 = st.columns(3)
    min_rev = f4.slider("营收增速不低于 (%)", -30, 50, -10, key="f_rev")
    min_cfp = f5.slider("经营现金流/净利润不低于", -2.0, 2.0, 0.0, 0.1, key="f_cfp")
    only_cash = f6.checkbox("仅显示经营现金流为正", value=False, key="f_cash")

    mask = (
        (df["roe"] >= min_roe) & (df["gross_margin"] >= min_gross) &
        (df["debt_ratio"] <= max_debt) & (df["revenue_growth"] >= min_rev) &
        (df["cashflow_to_profit"] >= min_cfp)
    )
    if only_cash:
        mask &= df["operating_cashflow"] > 0
    result = calc_score(df[mask]).sort_values("综合得分", ascending=False)

    st.metric("符合条件公司数", f"{len(result)} 家")
    if not result.empty:
        fig = go.Figure(go.Bar(
            x=result["综合得分"], y=result["name"], orientation="h",
            marker_color="#C0392B", text=result["综合得分"], textposition="outside",
            hovertemplate="%{y}<br>综合得分: %{x:.1f}<extra></extra>",
        ))
        fig.update_layout(
            height=max(320, len(result) * 28),
            yaxis=dict(autorange="reversed"), xaxis=dict(range=[0, 105], title="综合得分"),
            margin=dict(l=10, r=40, t=20, b=10), plot_bgcolor="white",
        )
        st.plotly_chart(fig, width="stretch")
        with st.expander("查看筛选结果明细", expanded=True):
            cols = ["name", "industry", "roe", "gross_margin", "net_margin", "revenue_growth", "debt_ratio", "cashflow_to_profit", "综合得分"]
            st.dataframe(result[cols].round(2), width="stretch", hide_index=True)
    else:
        st.info("当前条件下没有符合条件的公司，请适当放宽筛选条件。")

# ---------------- 模块三：公司详情分析 ----------------
with tab3:
    st.subheader("公司详情分析")
    company = st.selectbox("选择公司", sorted(df_all["name"].unique()), key="detail_company")
    sub = df_all[df_all["name"] == company].sort_values("year")
    if sub.empty:
        st.warning("未找到该公司数据。")
    else:
        k1, k2, k3, k4 = st.columns(4)
        last = sub.iloc[-1]
        k1.metric("最新 ROE", f"{last['roe']:.1f}%")
        k2.metric("销售毛利率", f"{last['gross_margin']:.1f}%")
        k3.metric("营收增速", f"{last['revenue_growth']:.1f}%")
        k4.metric("资产负债率", f"{last['debt_ratio']:.1f}%")

        left, right = st.columns([3, 2])
        with left:
            st.markdown(f"**近 {len(sub)} 年财务指标趋势**")
            fig = go.Figure()
            for col, color in [("roe", "#C0392B"), ("revenue_growth", "#2E86DE"), ("profit_growth", "#E67E22")]:
                label = [k for k, v in METRICS.items() if v == col][0]
                fig.add_trace(go.Scatter(
                    x=sub["year"], y=sub[col], mode="lines+markers", name=label,
                    line=dict(color=color, width=2.5), marker=dict(size=7),
                ))
            fig.add_hline(y=0, line_dash="dash", line_color="#999", line_width=1)
            fig.update_layout(
                height=360, xaxis_title="年份", yaxis_title="百分比 (%)",
                legend=dict(orientation="h", y=1.12), plot_bgcolor="white",
                xaxis=dict(tickmode="linear", dtick=1),
            )
            st.plotly_chart(fig, width="stretch")
        with right:
            st.markdown("**与行业平均对比（最新年份）**")
            industry = last["industry"]
            peer = df_all[(df_all["industry"] == industry) & (df_all["year"] == latest_year)]
            radar_cols = ["roe", "gross_margin", "net_margin", "revenue_growth", "cashflow_to_profit"]
            labels = ["ROE", "毛利率", "净利率", "营收增速", "现金流质量"]

            def normalize(series, peer_series):
                lo = min(series.min(), peer_series.min())
                hi = max(series.max(), peer_series.max())
                if hi == lo:
                    return 50.0
                return (series - lo) / (hi - lo) * 100

            comp_vals = [normalize(pd.Series([last[c]]), peer[c]).iloc[0] for c in radar_cols]
            peer_vals = [normalize(pd.Series([peer[c].mean()]), peer[c]).iloc[0] for c in radar_cols]
            fig = go.Figure()
            fig.add_trace(go.Scatterpolar(r=peer_vals + [peer_vals[0]], theta=labels + [labels[0]],
                                          fill="toself", name="行业平均", line=dict(color="#95A5A6")))
            fig.add_trace(go.Scatterpolar(r=comp_vals + [comp_vals[0]], theta=labels + [labels[0]],
                                          fill="toself", name=company, line=dict(color="#C0392B")))
            fig.update_layout(
                polar=dict(radialaxis=dict(visible=True, range=[0, 100])),
                showlegend=True, height=360, margin=dict(l=40, r=40, t=30, b=30),
            )
            st.plotly_chart(fig, width="stretch")
        with st.expander("查看历年原始数据"):
            st.dataframe(sub.round(2), width="stretch", hide_index=True)

# ---------------- 模块四：风险预警提示 ----------------
with tab4:
    st.subheader("风险预警提示")
    st.caption("自动扫描以下信号：应收账款增速远超营收增速、存货异常增加、经营现金流连续两年为负、资产负债率偏高")

    def scan_risks(frame):
        latest = frame[frame["year"] == frame["year"].max()]
        alerts = []
        for _, row in latest.iterrows():
            flags = []
            if row["ar_growth_gap"] > 15:
                flags.append("应收账款异常")
            if row["inventory_growth_gap"] > 15:
                flags.append("存货异常增加")
            if row["debt_ratio"] > 70:
                flags.append("资产负债率偏高")
            hist = frame[frame["name"] == row["name"]].sort_values("year")
            if len(hist) >= 2 and (hist.tail(2)["operating_cashflow"] < 0).all():
                flags.append("经营现金流连续为负")
            if flags:
                alerts.append({
                    "公司名称": row["name"], "行业": row["industry"],
                    "风险信号": "、".join(flags),
                    "应收增速差": row["ar_growth_gap"],
                    "经营现金流": row["operating_cashflow"],
                    "资产负债率": row["debt_ratio"],
                })
        return pd.DataFrame(alerts)

    risks = scan_risks(df_all[df_all["industry"].isin(sel_industries)])
    if risks.empty:
        st.success("✅ 当前所选行业中未发现明显财务异常信号。")
    else:
        st.warning(f"⚠️ 发现 {len(risks)} 家公司存在财务异常信号，请重点关注：")
        st.dataframe(risks.round(2), width="stretch", hide_index=True)
        st.info("提示：风险信号仅为基于公开财务指标的自动标记，不代表公司一定存在问题，请结合年报与公告综合判断。")

st.divider()
st.caption("Streamlit 看板 · 课程项目演示 · 数据为模拟生成，非真实财务数据")
