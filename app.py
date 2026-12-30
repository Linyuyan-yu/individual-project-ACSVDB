"""
A 股消费行业财务分析可视化看板
基于开题报告设计：行业对比概览 / 条件筛选选股 / 公司详情分析 / 风险预警提示
数据来自 AkShare（东方财富公开财务数据），大消费行业公司 2021-2025 年报真实数据。
含四个展示模块 + 一个深度分析模块（问题驱动，自动生成结论）。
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
    "经营现金流/净利润": "cashflow_to_profit",
}

POSITIVE_COLS = ["roe", "gross_margin", "net_margin", "revenue_growth", "profit_growth", "cashflow_to_profit"]
NEGATIVE_COLS = ["debt_ratio"]

INDUSTRY_COLORS = {
    "食品饮料": "#C0392B", "家用电器": "#2E86DE", "美容护理": "#9B59B6",
    "商贸零售": "#E67E22", "纺织服饰": "#16A085", "农林牧渔": "#27AE60",
    "社会服务": "#8E44AD", "文化传媒": "#D35400", "轻工家居": "#2980B9",
    "医药生物": "#1ABC9C", "汽车消费": "#7F8C8D", "消费电子": "#F39C12",
}
FALLBACK_COLORS = ["#3498DB", "#E74C3C", "#2ECC71", "#F1C40F", "#9B59B6", "#1ABC9C"]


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
    st.caption("说明：本看板为课程项目，财务数据来自 AkShare 公开接口，覆盖大消费行业公司 2021–2025 年报。")
    st.caption(f"数据规模：{df_all['name'].nunique()} 家公司 × {len(years)} 年")

if not sel_industries:
    st.warning("请在左侧至少选择一个细分行业。")
    st.stop()

df = df_all[(df_all["industry"].isin(sel_industries)) & (df_all["year"] == sel_year)].copy()
latest_year = int(df_all["year"].max())

st.title("📊 A 股消费行业财务分析看板")
st.markdown(f'<div class="caption-note">📡 数据来源：AkShare（东方财富公开财务数据），{df_all["name"].nunique()} 家大消费行业上市公司 2021–2025 年报真实数据。投资有风险，本工具仅供分析演示，不构成投资建议。</div>', unsafe_allow_html=True)

c1, c2, c3, c4 = st.columns(4)
c1.metric("覆盖公司", f"{df['name'].nunique()} 家")
c2.metric("细分行业", f"{len(sel_industries)} 个")
c3.metric("数据年份", f"{sel_year} 年")
avg_roe = df["roe"].mean()
c4.metric("平均 ROE", f"{avg_roe:.1f}%", delta=f"{avg_roe - 10:.1f}pp", delta_color="normal")

tab1, tab2, tab3, tab4, tab5 = st.tabs([
    "📈 行业对比概览", "🔍 条件筛选选股", "🏢 公司详情分析",
    "⚠️ 风险预警提示", "🔬 深度分析",
])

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
        chart_df = result.head(50)
        fig = go.Figure(go.Bar(
            x=chart_df["综合得分"], y=chart_df["name"], orientation="h",
            marker_color="#C0392B", text=chart_df["综合得分"], textposition="outside",
            hovertemplate="%{y}<br>综合得分: %{x:.1f}<extra></extra>",
        ))
        fig.update_layout(
            height=max(320, len(chart_df) * 26),
            yaxis=dict(autorange="reversed"), xaxis=dict(range=[0, 105], title="综合得分"),
            margin=dict(l=10, r=40, t=20, b=10), plot_bgcolor="white",
        )
        st.caption("下图展示综合得分前 50 名，完整名单见下方明细表。")
        st.plotly_chart(fig, width="stretch")
        with st.expander("查看筛选结果明细", expanded=True):
            cols = ["name", "industry", "roe", "gross_margin", "net_margin", "revenue_growth", "debt_ratio", "cashflow_to_profit", "综合得分"]
            st.dataframe(result[cols].round(2), width="stretch", hide_index=True)
    else:
        st.info("当前条件下没有符合条件的公司，请适当放宽筛选条件。")

# ---------------- 模块三：公司详情分析 ----------------
with tab3:
    st.subheader("公司详情分析")
    company_options = sorted(df_all["name"].unique())
    default_company = "贵州茅台" if "贵州茅台" in company_options else company_options[0]
    if st.session_state.get("detail_company") not in company_options:
        st.session_state["detail_company"] = default_company
    company = st.selectbox("选择公司", company_options, key="detail_company")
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
        latest_year = frame["year"].max()
        latest = frame[frame["year"] == latest_year].copy()
        # 向量化判断「最近两年经营现金流连续为负」，避免逐公司全表扫描
        cash = frame.pivot_table(index="name", columns="year", values="operating_cashflow")
        yrs = sorted(cash.columns)
        neg_streak = set()
        if len(yrs) >= 2:
            neg_streak = set(cash.index[(cash[yrs[-1]] < 0) & (cash[yrs[-2]] < 0)])
        alerts = []
        for _, row in latest.iterrows():
            flags = []
            if pd.notna(row["ar_growth_gap"]) and row["ar_growth_gap"] > 15:
                flags.append("应收账款异常")
            if pd.notna(row["inventory_growth_gap"]) and row["inventory_growth_gap"] > 15:
                flags.append("存货异常增加")
            if pd.notna(row["debt_ratio"]) and row["debt_ratio"] > 70:
                flags.append("资产负债率偏高")
            if row["name"] in neg_streak:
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

# ---------------- 模块五：深度分析（问题驱动） ----------------
with tab5:
    st.header("🔬 深度分析：用数据回答消费行业的四个问题")
    st.markdown(
        "本模块不只是展示数据，而是**提出具体问题 → 用财务数据严谨分析 → 自动给出结论**。"
        "所有结论均由当前数据实时计算，非人工预设。"
    )

    da_year = st.selectbox(
        "分析年份", years[::-1], index=0, key="da_year",
        help="选择要分析的会计年度；问题四需多年数据，固定使用全部年份。",
    )
    da = df_all[df_all["year"] == da_year].copy()

    q1, q2, q3, q4 = st.tabs([
        "Q1 盈利质量", "Q2 增长含金量", "Q3 行业结构", "Q4 风险信号",
    ])

    # ===== Q1：盈利质量 —— 高 ROE 就一定赚钱吗？ =====
    with q1:
        st.subheader("Q1｜高 ROE 的公司，真的把钱赚到手了吗？")
        st.markdown(
            "**问题**：账面 ROE 高不代表利润质量高。如果利润没有转化为经营现金流，"
            "可能是「纸面富贵」。**方法**：以 ROE 为横轴、经营现金流/净利润为纵轴画四象限图，"
            "两轴中位数为分界，右上=双高（优质），左上=高 ROE 低现金（需警惕）。"
        )
        q1d = da.dropna(subset=["roe", "cashflow_to_profit"]).copy()
        if not q1d.empty:
            roe_med = q1d["roe"].median()
            cfp_med = q1d["cashflow_to_profit"].median()
            fig = go.Figure()
            for idx, ind in enumerate(sorted(q1d["industry"].unique())):
                sub = q1d[q1d["industry"] == ind]
                color = INDUSTRY_COLORS.get(ind, FALLBACK_COLORS[idx % len(FALLBACK_COLORS)])
                fig.add_trace(go.Scatter(
                    x=sub["roe"], y=sub["cashflow_to_profit"], mode="markers",
                    name=ind, marker=dict(size=8, color=color, opacity=0.65,
                                          line=dict(width=0.6, color="white")),
                    text=sub["name"], hovertemplate="%{text}<br>ROE: %{x:.1f}%<br>现金含量: %{y:.2f}<extra></extra>",
                ))
            fig.add_vline(x=roe_med, line_dash="dash", line_color="#999")
            fig.add_hline(y=cfp_med, line_dash="dash", line_color="#999")
            fig.add_annotation(x=roe_med, y=q1d["cashflow_to_profit"].max(),
                               text=f"ROE 中位数 {roe_med:.1f}%", showarrow=False, yshift=12,
                               font=dict(size=11, color="#666"))
            fig.add_annotation(x=q1d["roe"].max(), y=cfp_med,
                               text=f"现金含量中位数 {cfp_med:.2f}", showarrow=False, xshift=-10,
                               font=dict(size=11, color="#666"))
            fig.update_layout(
                height=480, xaxis_title="净资产收益率 ROE (%)",
                yaxis_title="经营现金流 / 净利润",
                legend=dict(orientation="h", y=1.1), plot_bgcolor="white",
                hovermode="closest",
            )
            st.plotly_chart(fig, width="stretch")

            # 自动生成结论：高 ROE 但现金含量<1（经营现金流覆盖不了净利润，才是真正"纸面富贵"）
            paper = q1d[(q1d["roe"] > roe_med) & (q1d["cashflow_to_profit"] < 1.0)]
            paper = paper.sort_values("cashflow_to_profit")
            st.markdown("##### 📌 自动结论")
            st.caption("判定标准：ROE 高于行业中位数，且经营现金流/净利润 < 1（利润未完全转化为现金）。")
            if len(paper) == 0:
                st.success(
                    f"在 {da_year} 年的 {len(q1d)} 家公司中，未发现明显的高 ROE 低现金含量背离现象——"
                    "高盈利公司的利润基本都转化为经营现金流，整体盈利质量较好。"
                )
            else:
                names = "、".join(paper.head(8)["name"].tolist())
                low_cfp = paper["cashflow_to_profit"].mean()
                high_roe = paper["roe"].mean()
                st.warning(
                    f"在 {da_year} 年的 {len(q1d)} 家公司中，有 **{len(paper)} 家（{len(paper)/len(q1d)*100:.0f}%）**"
                    f"出现「高 ROE、低现金含量」背离：平均 ROE 达 {high_roe:.1f}%，但经营现金流/净利润仅 {low_cfp:.2f}（<1，"
                    f"即经营现金流不足以覆盖账面净利润）。主要集中在：{names}。"
                    "这些公司账面盈利能力强，但利润的现金含量偏低，需结合年报进一步核实收入确认与回款情况。"
                )
            with st.expander("查看背离公司明细"):
                if len(paper):
                    st.dataframe(
                        paper[["name", "industry", "roe", "cashflow_to_profit", "operating_cashflow"]]
                        .round(2).sort_values("cashflow_to_profit"),
                        width="stretch", hide_index=True,
                    )
                else:
                    st.caption("无背离公司。")
        else:
            st.info("当前年份缺少 ROE 或现金流数据。")

    # ===== Q2：增长含金量 —— 高增长是真增长吗？ =====
    with q2:
        st.subheader("Q2｜营收高增长，是真实需求还是「赊账堆出来」的？")
        st.markdown(
            "**问题**：如果营收增长主要靠放宽信用政策（应收账款激增）或渠道压货（存货激增），"
            "增长质量就存疑。**方法**：计算「应收增速差 = 应收账款同比 − 营收同比」、"
            "存货增速差同理；差值越大，说明增长越依赖赊账/压货。"
        )
        q2d = da.dropna(subset=["revenue_growth", "ar_growth_gap"]).copy()
        if not q2d.empty:
            # 样本较大时仅绘制风险最高的前 40 家，结论仍基于全部样本
            plot_q2 = q2d.sort_values("ar_growth_gap", ascending=False).head(40)
            fig = go.Figure()
            colors = ["#C0392B" if v > 15 else "#27AE60" if v < -15 else "#95A5A6"
                      for v in plot_q2["ar_growth_gap"]]
            fig.add_trace(go.Bar(
                x=plot_q2["name"], y=plot_q2["ar_growth_gap"], marker_color=colors,
                text=plot_q2["ar_growth_gap"].round(1), textposition="outside",
                hovertemplate="%{x}<br>应收增速差: %{y:.1f}pp<extra></extra>",
            ))
            fig.add_hline(y=15, line_dash="dash", line_color="#C0392B",
                          annotation_text="预警线 +15pp")
            fig.add_hline(y=-15, line_dash="dash", line_color="#27AE60",
                          annotation_text="健康线 −15pp")
            fig.update_layout(
                height=440, xaxis_title="", yaxis_title="应收增速 − 营收增速 (pp)",
                xaxis_tickangle=-45, plot_bgcolor="white",
            )
            st.caption("图示为应收增速差最高的前 40 家公司，结论统计覆盖全部样本。")
            st.plotly_chart(fig, width="stretch")

            suspect = q2d[q2d["ar_growth_gap"] > 15].sort_values("ar_growth_gap", ascending=False)
            st.markdown("##### 📌 自动结论")
            if len(suspect) == 0:
                st.success(
                    f"{da_year} 年所选样本中，没有公司出现「应收增速显著超过营收增速」的情况，"
                    "收入增长的整体回款质量较好。"
                )
            else:
                names = "、".join(suspect.head(8)["name"].tolist())
                avg_gap = suspect["ar_growth_gap"].mean()
                st.warning(
                    f"{da_year} 年有 **{len(suspect)} 家**公司应收增速差超过 +15pp（平均 +{avg_gap:.1f}pp），"
                    f"增长可能依赖赊账：{names}。这些公司营收增长的同时应收账款增长更快，"
                    "建议关注其信用政策变化与期后回款。"
                )
            with st.expander("查看明细（含存货增速差）"):
                show = q2d[["name", "industry", "revenue_growth", "ar_growth_gap", "inventory_growth_gap"]]
                st.dataframe(show.round(2).sort_values("ar_growth_gap", ascending=False),
                             width="stretch", hide_index=True)
        else:
            st.info("当前年份缺少营收增速或应收账款数据。")

    # ===== Q3：行业结构 —— 哪个赛道赚钱质量最高？ =====
    with q3:
        st.subheader("Q3｜各大消费赛道，谁的赚钱质量最高？")
        st.markdown(
            "**问题**：不同消费赛道的财务特征差异有多大？**方法**：对每个行业计算"
            "盈利质量（ROE、毛利率、净利率）、成长性（营收/净利润增速）、稳健性（资产负债率、现金流质量）"
            "三组指标均值，标准化后加权成综合得分并排序。"
        )
        def build_industry_table(frame):
            rows = []
            for ind, sub in frame.groupby("industry"):
                rec = {"行业": ind, "公司数": sub["name"].nunique()}
                for col in ["roe", "gross_margin", "net_margin", "revenue_growth",
                            "profit_growth", "debt_ratio", "cashflow_to_profit"]:
                    rec[col] = sub[col].mean()
                rows.append(rec)
            t = pd.DataFrame(rows).set_index("行业")
            # 三维得分
            def zscore(s, invert=False):
                if s.max() == s.min():
                    return pd.Series(50.0, index=s.index)
                z = (s - s.min()) / (s.max() - s.min()) * 100
                return 100 - z if invert else z
            t["盈利质量"] = (zscore(t["roe"]) + zscore(t["gross_margin"]) + zscore(t["net_margin"])) / 3
            t["成长性"] = (zscore(t["revenue_growth"]) + zscore(t["profit_growth"])) / 2
            t["稳健性"] = (zscore(t["debt_ratio"], invert=True) + zscore(t["cashflow_to_profit"])) / 2
            t["综合得分"] = (t["盈利质量"] + t["成长性"] + t["稳健性"]) / 3
            return t.sort_values("综合得分", ascending=False)

        ind_tbl = build_industry_table(da)
        # 雷达图对比综合得分前 8 个赛道，避免多板块重叠
        fig = go.Figure()
        dims = ["盈利质量", "成长性", "稳健性"]
        for ind in ind_tbl.head(8).index:
            vals = [ind_tbl.loc[ind, d] for d in dims]
            fig.add_trace(go.Scatterpolar(
                r=vals + [vals[0]], theta=dims + [dims[0]],
                fill="toself", name=ind,
                line=dict(color=INDUSTRY_COLORS.get(ind, "#888"), width=2),
                opacity=0.4,
            ))
        fig.update_layout(
            polar=dict(radialaxis=dict(visible=True, range=[0, 100])),
            height=460, legend=dict(orientation="h", y=-0.05),
        )
        st.plotly_chart(fig, width="stretch")

        st.markdown("##### 📌 自动结论")
        top = ind_tbl.index[0]
        best_profit = ind_tbl["盈利质量"].idxmax()
        best_growth = ind_tbl["成长性"].idxmax()
        best_stable = ind_tbl["稳健性"].idxmax()
        st.info(
            f"**{da_year} 年行业结构分析结论**：综合排名第一的是 **{top}**"
            f"（综合得分 {ind_tbl.loc[top, '综合得分']:.1f}）。分维度看——"
            f"盈利质量最高的是 **{best_profit}**，成长性最强的是 **{best_growth}**，"
            f"财务最稳健的是 **{best_stable}**。"
            f"各行业综合得分：{' > '.join(f'{i} {v:.0f}' for i, v in ind_tbl['综合得分'].items())}。"
        )
        with st.expander("查看行业指标明细表"):
            st.dataframe(
                ind_tbl[["公司数", "roe", "gross_margin", "net_margin", "revenue_growth",
                         "debt_ratio", "cashflow_to_profit", "盈利质量", "成长性", "稳健性", "综合得分"]]
                .round(1), width="stretch",
            )

    # ===== Q4：风险信号 —— 异常信号能提前预警吗？ =====
    with q4:
        st.subheader("Q4｜财务异常信号，能提前识别「后续变差」的公司吗？")
        st.markdown(
            "**问题**：风险预警模块标记的信号到底有没有预测力？**方法**：用 2021–2024 年数据"
            "给每家公司打风险分（应收异常、存货异常、现金流为负、高负债各计 1 分），"
            "再回看这些公司在次年（2022–2025）的 ROE 变化，比较「高风险分组」与「低风险组」的下滑比例。"
        )
        work = df_all.copy()
        # 给每年每家公司打风险分
        def risk_score(row):
            s = 0
            if pd.notna(row["ar_growth_gap"]) and row["ar_growth_gap"] > 15:
                s += 1
            if pd.notna(row["inventory_growth_gap"]) and row["inventory_growth_gap"] > 15:
                s += 1
            if pd.notna(row["debt_ratio"]) and row["debt_ratio"] > 70:
                s += 1
            if pd.notna(row["operating_cashflow"]) and row["operating_cashflow"] < 0:
                s += 1
            return s

        work["风险分"] = work.apply(risk_score, axis=1)
        # 构造 (公司, 本年) -> 次年ROE变化
        pivot = work.pivot_table(index="name", columns="year", values="roe")
        risk_pivot = work.pivot_table(index="name", columns="year", values="风险分")
        records = []
        all_years = sorted(work["year"].unique())
        for i in range(len(all_years) - 1):
            y0, y1 = all_years[i], all_years[i + 1]
            for name in pivot.index:
                if name not in risk_pivot.index:
                    continue
                r0 = risk_pivot.loc[name, y0]
                roe0, roe1 = pivot.loc[name, y0], pivot.loc[name, y1]
                if pd.isna(r0) or pd.isna(roe0) or pd.isna(roe1):
                    continue
                records.append({
                    "name": name, "base_year": y0, "next_year": y1,
                    "风险分": r0, "roe变化": roe1 - roe0, "下滑": roe1 < roe0,
                })
        ev = pd.DataFrame(records)
        if not ev.empty:
            ev["风险组"] = ev["风险分"].apply(lambda x: "高风险(≥2)" if x >= 2 else "低风险(0-1)")
            summary = ev.groupby("风险组").agg(
                样本数=("name", "size"),
                下滑比例=("下滑", lambda s: round(s.mean() * 100, 1)),
                ROE平均变化=("roe变化", lambda s: round(s.mean(), 2)),
            )
            # 分组对比柱状图
            fig = go.Figure()
            fig.add_trace(go.Bar(
                x=summary.index, y=summary["下滑比例"],
                text=[f"{v}%" for v in summary["下滑比例"]], textposition="outside",
                marker_color=["#C0392B" if "高" in str(i) else "#27AE60" for i in summary.index],
                hovertemplate="%{x}<br>次年ROE下滑比例: %{y}%<extra></extra>",
            ))
            fig.update_layout(
                height=380, yaxis_title="次年 ROE 下滑比例 (%)",
                yaxis=dict(range=[0, 100]), plot_bgcolor="white",
            )
            st.plotly_chart(fig, width="stretch")

            st.markdown("##### 📌 自动结论")
            hi = summary.loc["高风险(≥2)"] if "高风险(≥2)" in summary.index else None
            lo = summary.loc["低风险(0-1)"] if "低风险(0-1)" in summary.index else None
            if hi is not None and lo is not None and len(ev) >= 10:
                diff = hi["下滑比例"] - lo["下滑比例"]
                if diff > 0:
                    verdict = (f"高风险组次年 ROE 下滑比例比低风险组**高 {diff:.1f} 个百分点**，"
                               "说明这些财务信号**具有一定预警价值**——被标记的公司后续盈利确实更容易变差。")
                else:
                    verdict = (f"高风险组次年 ROE 下滑比例仅比低风险组高 {diff:.1f} 个百分点，"
                               "样本内信号区分度有限，可能与观察期较短或行业周期有关，需更长时间序列验证。")
                st.info(
                    f"**信号有效性检验结论**（基于 {len(ev)} 个「公司-年度」样本）："
                    f"高风险组（≥2 个信号，{int(hi['样本数'])} 个样本）次年 ROE 下滑比例为 **{hi['下滑比例']:.1f}%**，"
                    f"低风险组为 **{lo['下滑比例']:.1f}%**。{verdict}"
                )
            else:
                st.info(f"当前样本（{len(ev)} 个）不足以做稳健的分组检验，建议保留更多年份数据。")
            with st.expander("查看分组统计与样本明细"):
                st.dataframe(summary, width="stretch")
                st.dataframe(ev.sort_values("风险分", ascending=False).round(2),
                             width="stretch", hide_index=True)
        else:
            st.info("多年数据不足，无法进行信号有效性检验。")

st.divider()
st.caption("Streamlit 看板 · 课程项目 · 财务数据来自 AkShare（新浪财经/东方财富公开数据），仅供分析演示，不构成投资建议")
