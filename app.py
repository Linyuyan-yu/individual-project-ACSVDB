"""
A 股消费行业财务分析可视化看板
基于开题报告设计：行业对比概览 / 条件筛选选股 / 公司详情分析 / 风险预警提示
数据来自 AkShare（东方财富公开财务数据、腾讯后复权行情），大消费行业公司 2021-2025 年报真实数据。
含四个展示模块、深度分析模块（问题驱动，自动生成结论）、规律总结、
因子分析与多因子策略评估（基本面代理 + 真实行情双轨），以及大模型辅助解读模块。
"""
import os
import re
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

import factor_modules as fm

st.set_page_config(
    page_title="消费行业财务分析看板",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown("""
<style>
:root {
  --brand: #1652B8;
  --brand-dark: #0D2F6E;
  --brand-light: #2B6BD6;
  --brand-soft: #EAF1FC;
  --ink: #12213A;
  --muted: #5C6B82;
  --line: #DFE7F2;
  --bg: #F2F6FC;
  --surface: #FFFFFF;
  --up: #C0392B;
  --down: #1E9E63;
}
html, body, [class*="css"] {
  font-family: "Microsoft YaHei", "PingFang SC", "Helvetica Neue", Arial, sans-serif;
  font-size: 14px;
  color: var(--ink);
}
.stApp { background: var(--bg); }
.block-container { padding-top: 1.1rem; padding-bottom: 2.4rem; max-width: 1480px; }

/* 顶部品牌横幅：流动光晕 + 数据驱动矢量插画 */
.hero-banner {
  background: linear-gradient(118deg, #0D2F6E 0%, #1652B8 52%, #2B6BD6 100%);
  background-size: 220% 220%;
  animation: heroFlow 16s ease-in-out infinite;
  border-radius: 16px; padding: 26px 32px 24px; color: #FFFFFF;
  margin-bottom: 18px; position: relative; overflow: hidden;
  box-shadow: 0 10px 26px rgba(13, 47, 110, 0.20);
}
@keyframes heroFlow {
  0%, 100% { background-position: 0% 50%; }
  50%      { background-position: 100% 50%; }
}
.hero-banner::before {
  content: ""; position: absolute; inset: 0;
  background: repeating-linear-gradient(115deg, rgba(255,255,255,.035) 0 2px, transparent 2px 16px);
  pointer-events: none;
}
.hero-banner::after {
  content: ""; position: absolute; right: -70px; top: -100px;
  width: 320px; height: 320px; border-radius: 50%;
  background: radial-gradient(circle, rgba(255,255,255,.16), rgba(255,255,255,0) 70%);
  pointer-events: none;
  animation: heroGlow 9s ease-in-out infinite;
}
@keyframes heroGlow {
  0%, 100% { transform: translate(0, 0) scale(1); opacity: .85; }
  50%      { transform: translate(-26px, 18px) scale(1.14); opacity: 1; }
}
.hero-content { position: relative; z-index: 2; max-width: 66%; }
.hero-chart {
  position: absolute; right: 26px; top: 50%; transform: translateY(-50%);
  width: 330px; z-index: 1; pointer-events: none;
}
.hero-kicker {
  font-size: 12px; letter-spacing: 1.8px; opacity: .86; margin-bottom: 8px;
  font-weight: 600; text-transform: uppercase;
}
.hero-live-dot {
  display: inline-block; width: 7px; height: 7px; border-radius: 50%;
  background: #7BE3B5; margin-right: 8px; vertical-align: 1px;
  box-shadow: 0 0 0 0 rgba(123, 227, 181, .65);
  animation: livePulse 2.4s ease-out infinite;
}
@keyframes livePulse {
  0%   { box-shadow: 0 0 0 0 rgba(123, 227, 181, .65); }
  70%  { box-shadow: 0 0 0 7px rgba(123, 227, 181, 0); }
  100% { box-shadow: 0 0 0 0 rgba(123, 227, 181, 0); }
}
.hero-title { font-size: 30px; font-weight: 700; letter-spacing: .8px; line-height: 1.25; }
.hero-sub { font-size: 14px; opacity: .92; margin-top: 9px; }
.hero-badges { display: flex; flex-wrap: wrap; gap: 9px; margin-top: 18px; }
.hero-badge {
  background: rgba(255, 255, 255, .16); border: 1px solid rgba(255, 255, 255, .30);
  border-radius: 999px; padding: 5px 14px; font-size: 12px; font-weight: 600;
  backdrop-filter: blur(2px); animation: badgeIn .42s ease both;
}
.hero-badge:nth-child(1) { animation-delay: .05s; }
.hero-badge:nth-child(2) { animation-delay: .11s; }
.hero-badge:nth-child(3) { animation-delay: .17s; }
.hero-badge:nth-child(4) { animation-delay: .23s; }
.hero-badge:nth-child(5) { animation-delay: .29s; }
@keyframes badgeIn {
  from { opacity: 0; transform: translateY(8px); }
  to   { opacity: 1; transform: translateY(0); }
}
/* 横幅 SVG 图形：静态矢量插画（避免 SVG 元素 CSS 动画在前端不绘制） */
.hero-grid { stroke: rgba(255,255,255,.16); stroke-width: 1; }
@media (max-width: 1120px) {
  .hero-chart { display: none; }
  .hero-content { max-width: 100%; }
}

/* 侧边栏 */
section[data-testid="stSidebar"] {
  background: var(--surface); border-right: 1px solid var(--line);
  box-shadow: inset 0 4px 0 var(--brand);
}
section[data-testid="stSidebar"] .block-container { padding: 1.7rem 1.15rem; }
section[data-testid="stSidebar"] h2 {
  font-size: 18px !important; color: var(--brand) !important; font-weight: 700 !important;
  border-bottom: 2px solid var(--brand-soft); padding-bottom: 9px; margin-bottom: 16px;
}
section[data-testid="stSidebar"] [data-testid="stCaptionContainer"] {
  font-size: 12.5px; color: var(--muted); line-height: 1.7;
}
section[data-testid="stSidebar"] [data-testid="stVerticalBlock"] > div { margin-bottom: 6px; }

/* 标签页：文件夹式卡片工作区 + 平滑切换动画（适配 Streamlit React Aria DOM） */
[data-testid="stTabs"] [role="tablist"] {
  display: flex; flex-wrap: wrap; align-items: center;
  gap: 4px; background: #E5EDF9; padding: 7px 9px 0;
  border-radius: 13px 13px 0 0; border: 1px solid var(--line);
  border-bottom: none; margin-bottom: 0;
}
[data-testid="stTabs"] [role="tab"] {
  display: inline-flex; align-items: center; white-space: nowrap; position: relative;
  height: 44px; padding: 0 18px; border-radius: 9px 9px 0 0;
  color: var(--muted); font-size: 15px; font-weight: 600;
  transition: color .18s ease, background .18s ease, box-shadow .18s ease;
}
[data-testid="stTabs"] [role="tab"]:hover { color: var(--brand); background: rgba(255, 255, 255, .6); }
[data-testid="stTabs"] [role="tab"][aria-selected="true"] {
  background: #FFFFFF !important; color: var(--brand) !important;
  box-shadow: 0 -2px 0 var(--brand) inset;
}
[data-testid="stTabs"] .react-aria-SelectionIndicator {
  background: var(--brand) !important; height: 3px !important;
  border-radius: 3px 3px 0 0; animation: tabUnderlineFade .26s ease both;
}
@keyframes tabUnderlineFade {
  from { opacity: .25; }
  to   { opacity: 1; }
}
@keyframes tabPanelIn {
  from { opacity: 0; transform: translateY(10px); }
  to   { opacity: 1; transform: translateY(0); }
}
@keyframes tabPanelInSoft {
  from { opacity: 0; transform: translateY(5px); }
  to   { opacity: 1; transform: translateY(0); }
}
[data-testid="stTabPanel"] {
  background: #FFFFFF; border: 1px solid var(--line); border-top: none;
  border-radius: 0 0 14px 14px; padding: 20px 24px 26px;
  box-shadow: 0 6px 20px rgba(18, 33, 58, .05);
  animation: tabPanelIn .30s cubic-bezier(.22, .8, .3, 1) both;
}
[data-testid="stTabPanel"] [role="tablist"] {
  background: #EFF4FB; border-radius: 10px 10px 0 0; padding: 5px 7px 0;
}
[data-testid="stTabPanel"] [role="tab"] { height: 38px; font-size: 14px; padding: 0 14px; }
[data-testid="stTabPanel"] [data-testid="stTabPanel"] {
  background: transparent; border: none; box-shadow: none; padding: 12px 0 0; border-radius: 0;
  animation: tabPanelInSoft .24s ease both;
}
@media (prefers-reduced-motion: reduce) {
  [data-testid="stTabPanel"], [data-testid="stTabs"] .react-aria-SelectionIndicator,
  .hero-banner, .hero-banner::after, .hero-live-dot, .hero-badge,
  .block-container div[data-testid="stMetric"],
  .block-container div[data-testid="stMetric"]::before {
    animation: none !important;
  }
}

/* 标题与说明文字 */
h1, h2, h3 { color: var(--ink); letter-spacing: .25px; }
h2 { font-size: 22px !important; font-weight: 700 !important; margin: 4px 0 6px !important; }
h3 {
  font-size: 18px !important; font-weight: 700 !important; color: var(--brand) !important;
  border-left: 4px solid var(--brand); padding-left: 11px;
  margin: 14px 0 8px !important; line-height: 1.4;
}
[data-testid="stCaptionContainer"] { color: #64748B; font-size: 13px; }
label[data-testid="stWidgetLabel"] p { font-weight: 600; color: #2C3A52; font-size: 14px; }

/* 指标卡 */
@keyframes metricIn {
  from { opacity: 0; transform: translateY(8px); }
  to   { opacity: 1; transform: translateY(0); }
}
@keyframes metricSheen {
  0%, 100% { background-position: 0% 50%; }
  50%      { background-position: 100% 50%; }
}
.block-container div[data-testid="stMetric"] {
  background: #FFFFFF; border: 1px solid var(--line); border-radius: 13px;
  padding: 16px 18px; box-shadow: 0 3px 12px rgba(18, 33, 58, .05);
  position: relative; overflow: hidden; transition: transform .18s ease, box-shadow .18s ease;
  animation: metricIn .38s cubic-bezier(.22, .8, .3, 1) both;
}
.block-container div[data-testid="stMetric"]::before {
  content: ""; position: absolute; left: 0; top: 0; right: 0; height: 3px;
  background: linear-gradient(90deg, var(--brand), #7FB4FF, var(--brand));
  background-size: 220% 100%;
  animation: metricSheen 7s ease-in-out infinite;
}
.block-container div[data-testid="stMetric"]:hover {
  transform: translateY(-2px); box-shadow: 0 8px 20px rgba(22, 82, 184, .10);
}
div[data-testid="stMetricLabel"] { color: var(--muted); font-size: 13.5px; font-weight: 600; }
div[data-testid="stMetricValue"] { color: var(--ink); font-size: 28px; font-weight: 700; }
div[data-testid="stMetricDelta"] { font-size: 13px; }

/* 提示框、折叠面板与按钮 */
div[data-testid="stAlert"] { border-radius: 11px; border-left-width: 4px !important; padding: 13px 16px; font-size: 14px; }
[data-testid="stExpander"] { border: 1px solid var(--line) !important; border-radius: 11px; background: #FAFCFF; overflow: hidden; }
[data-testid="stExpander"] summary { color: var(--brand); font-weight: 600; font-size: 14px; }
.stButton > button {
  border-radius: 10px; border: 1px solid #C7D3E3; font-weight: 600; font-size: 14px;
  padding: .5rem 1.2rem; transition: all .16s ease;
}
.stButton > button[kind="primary"] {
  background: linear-gradient(135deg, var(--brand), var(--brand-light));
  color: #FFFFFF; border: none; box-shadow: 0 4px 12px rgba(22, 82, 184, .24);
}
.stButton > button[kind="primary"]:hover {
  background: linear-gradient(135deg, var(--brand-dark), var(--brand));
  box-shadow: 0 6px 16px rgba(22, 82, 184, .32);
}
.stButton > button:disabled { opacity: .45; }

/* 输入控件与表格 */
[data-testid="stFileUploaderDropzone"] {
  border: 1.5px dashed #B4C6E0 !important; border-radius: 11px;
  background: #F7FAFF; padding: 12px;
}
[data-testid="stTextArea"] textarea, [data-testid="stTextInput"] input {
  border-radius: 9px; border-color: #CFD9E8; font-size: 14px;
}
[data-baseweb="select"] > div { border-radius: 9px; border-color: #CFD9E8; font-size: 14px; }
[data-testid="stDataFrame"] { border: 1px solid var(--line); border-radius: 11px; overflow: hidden; }
hr { border: none; border-top: 1px solid var(--line); margin: 1.8rem 0 1.2rem; }

/* 页脚 */
.footer-note {
  background: #FFFFFF; border: 1px solid var(--line); border-radius: 10px;
  padding: 12px 18px; margin-top: 20px; color: var(--muted); font-size: 12.5px;
  line-height: 1.6; display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 8px;
}
.footer-tag { color: var(--brand); font-weight: 600; }
.caption-note {
  background: #FFF7E6; border-left: 4px solid #FA8C16;
  padding: 10px 14px; border-radius: 6px; margin: 10px 0 18px 0;
  color: #613400; font-size: 13px;
}
/* 规律总结卡片 */
.rules-grid { display: grid; grid-template-columns: repeat(2, 1fr); gap: 14px; margin: 16px 0 20px; }
.rule-card {
  background: #FFFFFF; border: 1px solid var(--line); border-radius: 12px;
  padding: 16px 18px; border-top: 3px solid var(--brand);
  box-shadow: 0 3px 12px rgba(18, 33, 58, .05);
}
.rule-card.rule-warn { border-top-color: #C0392B; }
.rule-card.rule-good { border-top-color: #1E9E63; }
.rule-head { display: flex; align-items: center; gap: 9px; margin-bottom: 8px; }
.rule-no {
  background: var(--brand-soft); color: var(--brand); font-size: 12px; font-weight: 700;
  border-radius: 6px; padding: 2px 8px; white-space: nowrap;
}
.rule-warn .rule-no { background: #FDECEA; color: #C0392B; }
.rule-good .rule-no { background: #E7F7F0; color: #167A4B; }
.rule-title { font-size: 15px; font-weight: 700; color: var(--ink); line-height: 1.35; }
.rule-cond { font-size: 12px; color: var(--muted); margin-bottom: 9px; line-height: 1.5; }
.rule-stat { font-size: 13.5px; color: var(--ink); line-height: 1.75; }
.rule-stat b { color: var(--brand); font-size: 15px; }
.rule-warn .rule-stat b { color: #C0392B; }
.rule-good .rule-stat b { color: #167A4B; }
.rule-foot { font-size: 11.5px; color: #8B97A8; margin-top: 9px; border-top: 1px dashed var(--line); padding-top: 7px; }
.rule-boundary {
  background: #EDF4FF; border: 1px solid #C9DCF7; border-left: 4px solid var(--brand);
  border-radius: 10px; padding: 13px 16px; margin-top: 16px;
  font-size: 13px; color: #2C3A52; line-height: 1.7;
}
@media (max-width: 900px) { .rules-grid { grid-template-columns: 1fr; } }
/* 因子与策略模块 */
.factor-banner {
  background: linear-gradient(120deg, #EAF1FC 0%, #F6F9FF 60%, #E9F6F2 100%);
  border: 1px solid #C9DCF7; border-radius: 12px;
  padding: 14px 18px; margin: 8px 0 16px; color: #2C3A52; font-size: 13px; line-height: 1.7;
}
.factor-banner b { color: var(--brand); }
.factor-steps { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 9px; }
.factor-step {
  background: #FFFFFF; border: 1px solid #D6E4F7; border-radius: 7px;
  padding: 5px 10px; font-size: 12px; color: #3B4C66;
}
.factor-step em { font-style: normal; color: var(--brand); font-weight: 700; margin-right: 5px; }
.strategy-kpi-grid { display: grid; grid-template-columns: repeat(4, 1fr); gap: 12px; margin: 14px 0 18px; }
.strategy-kpi {
  background: #FFFFFF; border: 1px solid var(--line); border-radius: 12px;
  padding: 14px 16px; box-shadow: 0 3px 12px rgba(18, 33, 58, .05);
  border-top: 3px solid var(--brand);
}
.strategy-kpi.up { border-top-color: #C0392B; }
.strategy-kpi.down { border-top-color: #1E9E63; }
.strategy-kpi .k-label { font-size: 12px; color: var(--muted); }
.strategy-kpi .k-val { font-size: 23px; font-weight: 700; color: var(--ink); margin-top: 4px; line-height: 1.2; }
.strategy-kpi.up .k-val { color: #C0392B; }
.strategy-kpi.down .k-val { color: #167A4B; }
.strategy-kpi .k-sub { font-size: 11.5px; color: #8B97A8; margin-top: 5px; }
@media (max-width: 900px) { .strategy-kpi-grid { grid-template-columns: repeat(2, 1fr); } }
</style>
""", unsafe_allow_html=True)

import plotly.io as pio
pio.templates["consumer_theme"] = go.layout.Template(
    layout=dict(
        font=dict(family="Microsoft YaHei, PingFang SC, Arial, sans-serif", size=13, color="#12213A"),
        paper_bgcolor="white",
        plot_bgcolor="white",
        colorway=["#1652B8", "#C0392B", "#2B6BD6", "#1E9E63", "#E67E22", "#9B59B6", "#16A085", "#8E44AD"],
        hoverlabel=dict(bgcolor="#0D2F6E", bordercolor="#0D2F6E", font=dict(color="white", size=13)),
        xaxis=dict(gridcolor="#EDF2F9", zerolinecolor="#D5DFEC", linecolor="#D5DFEC", tickfont=dict(size=12, color="#5C6B82")),
        yaxis=dict(gridcolor="#EDF2F9", zerolinecolor="#D5DFEC", linecolor="#D5DFEC", tickfont=dict(size=12, color="#5C6B82")),
        title=dict(font=dict(size=16, color="#12213A")),
        legend=dict(font=dict(size=12, color="#5C6B82")),
    )
)
pio.templates.default = "consumer_theme"

DATA_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "financial_data.csv")
PRICE_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "price_returns.csv")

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


@st.cache_data(show_spinner=False)
def load_price_returns(path, mtime):
    if not os.path.exists(path):
        return None
    p = pd.read_csv(path)
    p["code"] = p["code"].astype(str).str.zfill(6)
    return p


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


def build_hero_svg(data, year_list):
    """用全样本逐年平均 ROE 生成横幅右侧的动态矢量缩略图（无外部图片依赖）。"""
    series = data.groupby("year")["roe"].mean().reindex(year_list).dropna()
    if len(series) < 2:
        return ""
    vals = [float(v) for v in series.values]
    yrs = [int(y) for y in series.index]
    lo, hi = min(vals) - 1.0, max(vals) + 1.0
    span = max(hi - lo, 1e-6)
    xs = [41 + 56 * i for i in range(len(vals))]
    heights = [6 + (v - lo) / span * 46 for v in vals]
    base_y = 98
    pts = [(x, base_y - h - 3) for x, h in zip(xs, heights)]
    bars = "".join(
        f'<rect class="hero-bar" x="{x - 14}" y="{base_y - h:.1f}" width="28" '
        f'height="{h:.1f}" rx="4" fill="#FFFFFF" fill-opacity=".42" />'
        for x, h in zip(xs, heights)
    )
    dot_parts = []
    for i, (x, y) in enumerate(pts):
        cls = ' class="hero-dot"' if i == len(pts) - 1 else ""
        dot_parts.append(
            f'<circle{cls} cx="{x}" cy="{y:.1f}" r="3.2" fill="#7BE3B5" '
            f'stroke="#FFFFFF" stroke-width="1.4" />'
        )
    dots = "".join(dot_parts)
    labels = "".join(
        f'<text x="{x}" y="116" text-anchor="middle" fill="#FFFFFF" fill-opacity=".78" '
        f'font-size="9.5" font-family="Microsoft YaHei, sans-serif">{y}</text>'
        for x, y in zip(xs, yrs)
    )
    polyline = " ".join(f"{x},{y:.1f}" for x, y in pts)
    aria = ", ".join("%d年%.1f%%" % (y, v) for y, v in zip(yrs, vals))
    return f"""<svg viewBox="0 0 330 126" xmlns="http://www.w3.org/2000/svg" role="img"
     aria-label="近五年全样本平均 ROE 走势：{aria}">
  <text x="8" y="14" fill="#FFFFFF" fill-opacity=".90" font-size="10.5" font-weight="600"
        font-family="Microsoft YaHei, sans-serif">近五年平均 ROE 走势 · {vals[-1]:.1f}%（{yrs[-1]}）</text>
  <line class="hero-grid" x1="8" y1="42" x2="322" y2="42" />
  <line class="hero-grid" x1="8" y1="70" x2="322" y2="70" />
  <line class="hero-grid" x1="8" y1="98" x2="322" y2="98" />
  {bars}
  <polyline class="hero-line" points="{polyline}" fill="none" stroke="#FFFFFF"
            stroke-width="2.2" stroke-linejoin="round" stroke-linecap="round" />
  {dots}
  {labels}
</svg>"""


@st.cache_data(show_spinner=False)
def compute_rules(data):
    """跨年度配对统计：t 年财务信号 → t+1 年基本面表现（中位数与主口径，防极端值）。"""
    d = data.sort_values(["code", "year"]).reset_index(drop=True)
    cols = ["code", "year", "roe", "net_margin", "revenue_growth", "debt_ratio", "cashflow_to_profit"]
    nxt = d[cols].copy()
    nxt["year"] = nxt["year"] - 1
    nxt = nxt.rename(columns={c: c + "_next" for c in cols if c not in ("code", "year")})
    p = d.merge(nxt, on=["code", "year"], how="inner")
    p["roe_delta"] = p["roe_next"] - p["roe"]
    p["roe_down"] = (p["roe_delta"] < 0).astype(int)
    p["cf"] = p["cashflow_to_profit"].clip(-5, 5)
    p["cf_next"] = p["cashflow_to_profit_next"].clip(-5, 5)
    p["roe_med"] = p.groupby("year")["roe"].transform("median")

    s_div = (p["roe"] > p["roe_med"]) & (p["cf"] < 1)
    s_ar = p["ar_growth_gap"] > 15
    s_inv = p["inventory_growth_gap"] > 15
    s_debt = p["debt_ratio"] > 70
    p["n_sig"] = s_div.astype(int) + s_ar.astype(int) + s_inv.astype(int) + s_debt.astype(int)

    def stat(mask):
        a, b = p[mask], p[~mask]
        return {
            "n": int(len(a)),
            "down": float(a["roe_down"].mean() * 100),
            "down_rest": float(b["roe_down"].mean() * 100),
            "roe_delta": float(a["roe_delta"].median()),
            "roe_delta_rest": float(b["roe_delta"].median()),
            "roe_next": float(a["roe_next"].median()),
            "roe_next_rest": float(b["roe_next"].median()),
            "roe": float(a["roe"].median()),
            "roe_rest": float(b["roe"].median()),
            "rev_next": float(a["revenue_growth_next"].median()),
            "rev_next_rest": float(b["revenue_growth_next"].median()),
            "nm_next": float(a["net_margin_next"].median()),
            "nm_next_rest": float(b["net_margin_next"].median()),
            "cf_next": float(a["cf_next"].median()),
            "cf_next_rest": float(b["cf_next"].median()),
        }

    sig = p.groupby("n_sig").agg(
        n=("code", "size"), roe_delta=("roe_delta", "median"),
        roe_down=("roe_down", "mean"), cf_next=("cf_next", "median"),
    ).reset_index()
    sig = sig[sig["n"] >= 30].copy()
    sig["roe_down"] = sig["roe_down"] * 100

    ind = d.pivot_table(index="industry", columns="year", values="roe", aggfunc="median")
    y0, y1 = int(ind.columns.min()), int(ind.columns.max())
    ind = pd.DataFrame({
        "板块": ind.index,
        f"{y0}中位数": ind[y0].round(1).values,
        f"{y1}中位数": ind[y1].round(1).values,
        "五年变化": (ind[y1] - ind[y0]).round(1).values,
    }).sort_values("五年变化", ascending=False).reset_index(drop=True)

    return {
        "pairs": len(p), "years": f"{int(p['year'].min())}–{int(p['year'].max())}",
        "div": stat(s_div), "ar": stat(s_ar), "inv": stat(s_inv),
        "debt": stat(s_debt), "cash": stat(p["cf"] >= 1),
        "sig": sig, "ind": ind, "y0": y0, "y1": y1,
    }


# ---------------- 大模型辅助解读：本地校验与 Prompt 组装 ----------------
MAX_UPLOAD_BYTES = 2 * 1024 * 1024
MAX_COMPANIES = 20
MAX_MATERIAL_CHARS = 6000


def get_llm_config():
    """从 Streamlit Cloud Secrets 或环境变量读取大模型配置，绝不在代码中硬编码密钥。"""
    cfg = {
        "key": "",
        "model": "deepseek-chat",
        "base_url": "https://api.deepseek.com",
    }
    try:
        cfg["key"] = str(st.secrets.get("LLM_API_KEY", "") or "")
        cfg["model"] = str(st.secrets.get("LLM_MODEL", cfg["model"]) or cfg["model"])
        cfg["base_url"] = str(st.secrets.get("LLM_BASE_URL", cfg["base_url"]) or cfg["base_url"])
    except Exception:
        pass
    if not cfg["key"]:
        cfg["key"] = os.environ.get("LLM_API_KEY", "")
    return cfg


def split_tokens(text):
    """把粘贴文本拆成公司简称或代码列表。"""
    return [p.strip() for p in re.split(r"[,，;；、\s\n\r]+", text.strip()) if p.strip()]


def extract_company_tokens(uploaded, manual_text):
    """从上传的 CSV/Excel/TXT 或粘贴框中提取公司简称或 6 位代码。"""
    raw = split_tokens(manual_text)
    if uploaded is not None:
        if uploaded.size > MAX_UPLOAD_BYTES:
            raise ValueError("公司清单文件超过 2MB，请精简后再上传。")
        fname = uploaded.name.lower()
        table = None
        try:
            if fname.endswith((".xlsx", ".xls")):
                table = pd.read_excel(uploaded)
            elif fname.endswith(".csv"):
                table = pd.read_csv(uploaded)
        except Exception as exc:
            raise ValueError(f"表格解析失败（Excel 需安装 openpyxl）：{exc}") from exc
        if table is not None and not table.empty:
            target = None
            for col in table.columns:
                c = str(col).lower()
                if any(k in c for k in ("name", "公司", "简称", "名称", "股票")):
                    target = col
                    break
            if target is None:
                for col in table.columns:
                    c = str(col).lower()
                    if any(k in c for k in ("code", "代码")):
                        target = col
                        break
            if target is None:
                target = table.columns[0]
            raw.extend([str(v).strip() for v in table[target].dropna().tolist() if str(v).strip()])
        else:
            uploaded.seek(0)
            raw.extend(split_tokens(uploaded.getvalue().decode("utf-8", errors="ignore")))
    return list(dict.fromkeys(raw))


def match_companies(tokens, universe_df):
    """将用户输入精确匹配到本地财务库，返回已收录与未收录两组。"""
    name_set = set(universe_df["name"].astype(str))
    code_map = dict(zip(universe_df["code"].astype(str).str.zfill(6), universe_df["name"].astype(str)))
    matched, unmatched = [], []
    for token in tokens:
        t = str(token).strip()
        clean = re.sub(r"\.(sh|sz|bj)$", "", t.lower())
        digits = re.sub(r"\D", "", clean)
        if len(digits) == 6 and digits in code_map:
            matched.append(code_map[digits])
            continue
        if t in name_set:
            matched.append(t)
            continue
        hits = [n for n in name_set if t in n]
        if len(hits) == 1:
            matched.append(hits[0])
        else:
            unmatched.append(t)
    return list(dict.fromkeys(matched)), unmatched


def build_fact_sheet(names, universe_df):
    """只输出本地库中已核实的指标，供展示与 Prompt 使用，杜绝模型自行编数。"""
    latest = int(universe_df["year"].max())
    sub = universe_df[universe_df["name"].isin(names)]
    rows = []
    for name in names:
        g = sub[sub["name"] == name].sort_values("year")
        if g.empty:
            continue
        cur = g[g["year"] == latest]
        if cur.empty:
            cur = g.tail(1)
        r = cur.iloc[0]
        risk = 0
        for _, rr in cur.iterrows():
            if pd.notna(rr["ar_growth_gap"]) and rr["ar_growth_gap"] > 15:
                risk += 1
            if pd.notna(rr["inventory_growth_gap"]) and rr["inventory_growth_gap"] > 15:
                risk += 1
            if pd.notna(rr["debt_ratio"]) and rr["debt_ratio"] > 70:
                risk += 1
            if pd.notna(rr["operating_cashflow"]) and rr["operating_cashflow"] < 0:
                risk += 1

        def fmt(v, unit=""):
            return "未披露" if pd.isna(v) else f"{v:.2f}{unit}"

        roe_series = ", ".join(
            f"{int(y)}:{v:.1f}%" for y, v in zip(g["year"], g["roe"]) if pd.notna(v)
        )
        rows.append({
            "公司": name, "行业": r["industry"], "年份": int(r["year"]),
            "ROE(%)": fmt(r["roe"]), "毛利率(%)": fmt(r["gross_margin"]),
            "营收增速(%)": fmt(r["revenue_growth"]), "净利增速(%)": fmt(r["profit_growth"]),
            "资产负债率(%)": fmt(r["debt_ratio"]), "现金含量": fmt(r["cashflow_to_profit"]),
            "应收增速差(pp)": fmt(r["ar_growth_gap"]), "风险信号数": risk,
            "历年ROE": roe_series,
        })
    return pd.DataFrame(rows)


def build_prompt(question, facts_df, unmatched, material_text=""):
    """结构化 Prompt：只传入已核实数值与明确口径约束。"""
    lines = [
        "你是消费行业财务分析助手。请仅依据下方【已核实数据】回答问题，不得编造未提供的数字、公司或结论。",
        "数据口径：AkShare 东方财富公开年报，2021–2025 年，大消费 12 板块 1000 家上市公司样本；"
        "现金含量=经营现金流/净利润，应收增速差=应收账款增速减营收增速（单位 pp），风险信号数≥2 视为高风险。",
        "输出要求：用中文分「核心发现」「风险提示」「数据口径」三段，不超过 450 字；"
        "每个关键数字须注明公司、年份；未收录公司只说明不在本地样本内，不推测其财务状况；结尾注明不构成投资建议。",
        f"【用户问题】{question}",
        "【已核实数据】",
    ]
    if not facts_df.empty:
        lines.append(facts_df.to_string(index=False))
    else:
        lines.append("无匹配到本地财务库的公司。")
    if unmatched:
        lines.append("【未收录对象】" + "、".join(unmatched[:20]) + "（不在本地 1000 家样本内，不作财务推断）")
    if material_text.strip():
        lines.append("【用户补充材料摘录】" + material_text.strip()[:MAX_MATERIAL_CHARS])
    return "\n".join(lines)


def stream_llm_answer(prompt, cfg):
    """调用 DeepSeek OpenAI 兼容接口，逐段返回模型输出。"""
    from openai import OpenAI

    client = OpenAI(api_key=cfg["key"], base_url=cfg["base_url"], timeout=60, max_retries=1)
    resp = client.chat.completions.create(
        model=cfg["model"],
        messages=[
            {"role": "system", "content": "你是严谨的财务数据解读助手，严格遵守给定数据与口径，不臆测、不荐股。"},
            {"role": "user", "content": prompt},
        ],
        stream=True,
        temperature=0.2,
    )
    for chunk in resp:
        if chunk.choices and chunk.choices[0].delta and chunk.choices[0].delta.content:
            yield chunk.choices[0].delta.content


df_all = load_data(
    DATA_PATH,
    os.path.getmtime(DATA_PATH) if os.path.exists(DATA_PATH) else 0,
)
if df_all is None:
    st.error(f"未找到数据文件：{DATA_PATH}，请先运行 data/generate_data.py 或放入真实数据。")
    st.stop()

price_df = load_price_returns(
    PRICE_PATH,
    os.path.getmtime(PRICE_PATH) if os.path.exists(PRICE_PATH) else 0,
)
panel = fm.build_factor_panel(df_all, price_df)

years = sorted(df_all["year"].unique())
industries = sorted(df_all["industry"].unique())

with st.sidebar:
    st.header("筛选设置")
    sel_industries = st.multiselect("细分行业", industries, default=industries)
    sel_year = st.selectbox("数据年份", years[::-1], index=0)
    st.divider()
    st.caption("说明：本看板为课程项目，财务数据来自 AkShare 公开接口，覆盖大消费行业公司 2021–2025 年报；"
               "因子与策略模块另接后复权行情做披露后持有期评估。")
    st.caption(f"数据规模：{df_all['name'].nunique()} 家公司 × {len(years)} 年")

if not sel_industries:
    st.warning("请在左侧至少选择一个细分行业。")
    st.stop()

df = df_all[(df_all["industry"].isin(sel_industries)) & (df_all["year"] == sel_year)].copy()
latest_year = int(df_all["year"].max())

hero_svg = build_hero_svg(df_all, years)

st.markdown(f"""
<div class="hero-banner">
  <div class="hero-content">
    <div class="hero-kicker"><span class="hero-live-dot"></span>SWUFE · 数据分析与可视化课程项目</div>
    <div class="hero-title">A 股消费行业财务分析看板</div>
    <div class="hero-sub">规则筛选 · 问题驱动深度分析 · 因子检验与多因子策略 · 大模型辅助解读，所有结论可回溯至原始数据</div>
    <div class="hero-badges">
      <span class="hero-badge">{df_all["name"].nunique()} 家上市公司</span>
      <span class="hero-badge">{len(df_all):,} 条年度记录</span>
      <span class="hero-badge">{len(industries)} 个大消费板块</span>
      <span class="hero-badge">{years[0]}–{years[-1]} 年报</span>
      <span class="hero-badge">AkShare 真实数据</span>
    </div>
  </div>
  <div class="hero-chart">{hero_svg}</div>
</div>
""", unsafe_allow_html=True)

c1, c2, c3, c4 = st.columns(4)
c1.metric("覆盖公司", f"{df['name'].nunique()} 家")
c2.metric("细分行业", f"{len(sel_industries)} 个")
c3.metric("数据年份", f"{sel_year} 年")
avg_roe = df["roe"].mean()
c4.metric("平均 ROE", f"{avg_roe:.1f}%", delta=f"相对 10% 参照线 {avg_roe - 10:+.1f}pp", delta_color="off")

tab1, tab2, tab3, tab4, tab5, tab7, tab8, tab9, tab6 = st.tabs([
    "📈 行业对比概览", "🔍 条件筛选选股", "🏢 公司详情分析",
    "⚠️ 风险预警提示", "🔬 深度分析", "📌 规律总结",
    "🧪 因子分析", "📊 多因子策略", "🤖 智能解读",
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
            st.caption("判定标准：ROE 高于当年全样本中位数，且经营现金流/净利润 < 1（利润未完全转化为现金）。")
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
                    verdict = (f"高风险组次年 ROE 下滑比例比低风险组**低 {abs(diff):.1f} 个百分点**，"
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

# ---------------- 模块六：跨年度规律总结 ----------------
with tab7:
    R = compute_rules(df_all)
    st.subheader("📌 规律总结：预警信号究竟改变了什么")
    st.caption(
        f"固定基于全样本 {df_all['name'].nunique()} 家公司、{R['pairs']:,} 个「{R['years']} 当年 → 次年」配对样本计算，"
        "不随侧边栏筛选变化，以保证统计口径稳定；统计采用中位数与比例，现金含量截断至 [-5, 5] 以消除净利润接近零时的分母效应。"
    )

    div, ar, inv, debt, cash = R["div"], R["ar"], R["inv"], R["debt"], R["cash"]
    sig = R["sig"]
    s0, s_top = sig.iloc[0], sig.iloc[-1]
    ind_all = R["ind"]
    col0, col1 = f"{R['y0']}中位数", f"{R['y1']}中位数"
    n_down = int((ind_all["五年变化"] < 0).sum())
    worst3 = "、".join(ind_all.nsmallest(3, "五年变化")["板块"].tolist())
    best_ind = ind_all.iloc[0]  # R['ind'] 按五年变化降序，首行即修复最强板块
    up_inds = ind_all[ind_all["五年变化"] > 0].sort_values("五年变化", ascending=False)
    extra_up = f"，{up_inds.iloc[1]['板块']} {up_inds.iloc[1]['五年变化']:+.1f}pp" if len(up_inds) >= 2 else ""
    cards = [
        ("warn", "规律 01", "盈利背离是最强的「见顶回落」信号",
         "判据：ROE 高于当年中位数 且 经营现金流/净利润 < 1",
         f"次年 ROE 下滑比例 <b>{div['down']:.1f}%</b>，其余样本为 {div['down_rest']:.1f}%（高 {div['down'] - div['down_rest']:.1f} 个百分点）；"
         f"次年 ROE 变动中位数 <b>{div['roe_delta']:.2f}pp</b>，其余为 {div['roe_delta_rest']:.2f}pp。",
         f"命中 {div['n']} 个公司—年度样本；高 ROE 但现金未到手的盈利，次年更难维持。"),
        ("warn", "规律 02", "预警信号叠加越多，次年 ROE 回落越明显",
         "判据：统计同时命中「盈利背离 / 应收增速差>15pp / 存货增速差>15pp / 负债率>70%」的个数",
         f"信号数 {int(s0['n_sig'])} → {int(s_top['n_sig'])} 个时，次年 ROE 变动中位数由 <b>{s0['roe_delta']:.2f}pp</b> 单调走低至 <b>{s_top['roe_delta']:.2f}pp</b>，"
         f"下滑比例由 {s0['roe_down']:.0f}% 升至 <b>{s_top['roe_down']:.0f}%</b>，次年现金含量中位数由 {s0['cf_next']:.2f} 降至 {s_top['cf_next']:.2f}。",
         f"呈单调梯度，具备组合预警价值；{int(s_top['n_sig'])} 信号组样本 {int(s_top['n'])} 个，样本更少的高信号组不足 30 个故不纳入图表。"
         "口径差异：本组以「盈利背离」替代深度分析 Q4 的「经营现金流为负」，故结论与 Q4 的四信号组合检验不同，两者互为补充。"),
        ("warn", "规律 03", "高杠杆对应的是「低盈利 + 慢增长」，而非高回报",
         "判据：资产负债率 > 70%",
         f"当年 ROE 中位数仅 <b>{debt['roe']:.2f}%</b>（其余 {debt['roe_rest']:.2f}%）；"
         f"次年营收增速中位数 <b>{debt['rev_next']:.2f}%</b>（其余 {debt['rev_next_rest']:.2f}%），"
         f"次年净利率 <b>{debt['nm_next']:.2f}%</b>（其余 {debt['nm_next_rest']:.2f}%）。",
         f"命中 {debt['n']} 个样本；高杠杆组次年 ROE 变动略高属低基数反弹，不能解读为杠杆提升收益。"),
        ("good", "规律 04", "现金含量 ≥ 1 的公司，盈利水平与次年净利率更稳",
         "判据：经营活动现金流净额 / 净利润 ≥ 1",
         f"当年 ROE 中位数 <b>{cash['roe']:.2f}%</b>（其余 {cash['roe_rest']:.2f}%），"
         f"次年 ROE <b>{cash['roe_next']:.2f}%</b>（其余 {cash['roe_next_rest']:.2f}%），"
         f"次年净利率 <b>{cash['nm_next']:.2f}%</b>（其余 {cash['nm_next_rest']:.2f}%）。",
         f"命中 {cash['n']} 个样本；代价是次年营收增速中位数 {cash['rev_next']:.2f}% 低于其余 {cash['rev_next_rest']:.2f}%，体现稳健与成长弹性取舍。"),
        ("warn", "规律 05", "存货增速差比应收增速差更能预示盈利走弱",
         "判据：存货增速差 > 15pp 与 应收增速差 > 15pp 分组对比",
         f"存货高增组次年 ROE 中位数 <b>{inv['roe_next']:.2f}%</b>（其余 {inv['roe_next_rest']:.2f}%）、"
         f"净利率 {inv['nm_next']:.2f}%（其余 {inv['nm_next_rest']:.2f}%）；"
         f"应收高增组次年 ROE {ar['roe_next']:.2f}% vs {ar['roe_next_rest']:.2f}%，净利率几乎无差。",
         f"存货高增 {inv['n']} 个、应收高增 {ar['n']} 个样本；单一应收信号区分度有限，应与盈利背离组合使用。"),
        ("", "规律 06", f"消费行业整体盈利中枢下移，{best_ind['板块']}是唯一明显修复板块",
         f"判据：12 板块 ROE 中位数，{R['y0']} 年 vs {R['y1']} 年",
         f"12 个板块中 <b>{n_down} 个</b>五年 ROE 中位数下滑，{worst3}降幅居前；"
         f"{best_ind['板块']}由 {best_ind[col0]:.1f}% 升至 <b>{best_ind[col1]:.1f}%</b>（{best_ind['五年变化']:+.1f}pp）{extra_up}。",
         "反映的是样本内中位数变化，受行业周期与成分结构共同影响，不代表全市场行业排名。"),
    ]
    html_cards = "".join(
        f'<div class="rule-card {cls}"><div class="rule-head">'
        f'<span class="rule-no">{no}</span><span class="rule-title">{title}</span></div>'
        f'<div class="rule-cond">{cond}</div><div class="rule-stat">{stat}</div>'
        f'<div class="rule-foot">{foot}</div></div>'
        for cls, no, title, cond, stat, foot in cards
    )
    st.markdown(f'<div class="rules-grid">{html_cards}</div>', unsafe_allow_html=True)

    c_left, c_right = st.columns(2)
    with c_left:
        st.markdown("#### 风险信号叠加与次年 ROE 回落")
        sig = R["sig"]
        fig_sig = go.Figure()
        fig_sig.add_bar(
            x=[f"{int(x)} 个信号" for x in sig["n_sig"]],
            y=sig["roe_delta"].round(2),
            marker_color=style_bar_colors(sig["roe_delta"].tolist()),
            name="次年 ROE 变动中位数 (pp)",
        )
        fig_sig.add_scatter(
            x=[f"{int(x)} 个信号" for x in sig["n_sig"]],
            y=sig["roe_down"].round(1), yaxis="y2", mode="lines+markers",
            line=dict(color="#1652B8", width=2.5), marker=dict(size=8),
            name="次年 ROE 下滑比例 (%)",
        )
        fig_sig.update_layout(
            yaxis=dict(title="ROE 变动中位数 (pp)"),
            yaxis2=dict(title="下滑比例 (%)", overlaying="y", side="right", range=[40, 80]),
            legend=dict(orientation="h", y=-0.22), height=340, margin=dict(t=16, b=48),
        )
        st.plotly_chart(fig_sig, width="stretch")

    with c_right:
        st.markdown(f"#### 12 板块 ROE 中位数变化（{R['y0']} → {R['y1']}）")
        ind = R["ind"].iloc[::-1]
        labels = [f"{b}  {v:+.1f}pp" for b, v in zip(ind["板块"], ind["五年变化"])]
        fig_ind = go.Figure(go.Bar(
            x=ind["五年变化"], y=labels, orientation="h",
            marker_color=style_bar_colors(ind["五年变化"].tolist()),
            hovertemplate="%{y}<extra></extra>",
        ))
        fig_ind.update_layout(
            xaxis=dict(title="ROE 中位数变化 (pp)"),
            height=340, margin=dict(t=16, b=24, l=8, r=20),
        )
        st.plotly_chart(fig_ind, width="stretch")

    st.markdown(
        '<div class="rule-boundary"><b>关于「预警对股票价格的影响」的边界说明：</b>'
        '本页只检验预警信号对<b>公司次年财务基本面</b>的影响，不在此处推导股价涨跌方向，也不构成投资建议。'
        '应用已在「🧪 因子分析」「📊 多因子策略」接入 AkShare 腾讯后复权行情，'
        '按「t 年年报披露后于 t+1 年 4 月末买入、持有至 t+2 年 4 月末」口径评估基本面因子与真实持有期收益的关系；'
        '若要进一步检验预警事件本身在事件窗口内的超额收益，需按年报实际披露日做事件研究，可作为后续扩展课题。</div>',
        unsafe_allow_html=True,
    )

# ---------------- 模块八：因子分析 ----------------
with tab8:
    st.subheader("🧪 因子分析：哪些基本面指标真正有效？")
    st.markdown(
        '<div class="factor-banner">'
        '<b>研究设计：</b>以 1000 家消费股 2021–2025 年报面板为基础，检验「t 年财务因子」对「t+1 年结果」的解释力。'
        '所有因子先按当年全样本做 1%/99% 分位去极值、z-score 标准化，再按方向统一为「越大越优」，可选剔除板块均值实现行业中性化。'
        '<div class="factor-steps">'
        '<span class="factor-step"><em>①</em>去极值 Winsorize</span>'
        '<span class="factor-step"><em>②</em>标准化 Z-Score</span>'
        '<span class="factor-step"><em>③</em>行业中性化</span>'
        '<span class="factor-step"><em>④</em>Spearman Rank IC</span>'
        '<span class="factor-step"><em>⑤</em>ICIR 与五分层单调性</span>'
        '</div></div>',
        unsafe_allow_html=True,
    )

    ret_cov = (panel.groupby("year")["ret"].apply(lambda s: s.notna().mean() * 100).dropna()
               if "ret" in panel else pd.Series(dtype=float))
    ret_years = [int(y) for y, v in ret_cov.items() if v >= 30]
    cov_by_year = ret_cov.to_dict()
    has_ret = price_df is not None and len(ret_years) >= 2

    target_options = ["基本面代理｜次年 ROE 变化（pp）", "基本面代理｜次年 ROE 水平（%）"]
    if has_ret:
        target_options.append("真实行情｜披露后持有期收益（%）")
    fa_target = {
        target_options[0]: "fund_delta",
        target_options[1]: "fund_level",
    }
    if has_ret:
        fa_target[target_options[2]] = "ret"
    fa_target_mode = st.radio("检验目标（双轨口径）", target_options, horizontal=True, key="fa_target")
    fa_target = fa_target[fa_target_mode]
    is_ret = fa_target == "ret"

    # panel 已配对 t+1 年目标，最大年份本身即可作为基本面检验的末年
    max_test_year = max(ret_years) if is_ret else int(panel["year"].max())
    fa_neutral = st.checkbox("行业内中性化（剔除 12 板块均值差异）", value=True, key="fa_neutral")
    fa_years = st.slider("检验因子年份区间", 2021, max(2021, max_test_year), (2021, max(2021, max_test_year)), key="fa_years")
    sel_years = list(range(fa_years[0], fa_years[1] + 1))

    if is_ret:
        st.caption(
            "行情口径：t 年年报最晚于 t+1 年 4 月 30 日披露，故在 t+1 年 4 月末按后复权收盘价买入、"
            "持有至 t+2 年 4 月末卖出，避免前视偏差。年度收益样本覆盖率："
            + "、".join(f"{y} 年 {cov_by_year.get(y, 0):.0f}%" for y in sorted(cov_by_year) if y <= 2024)
        )
    else:
        st.caption("基本面代理口径：检验因子对次年盈利改善的解释力，不依赖股价数据；结果不等于股价收益。")

    fa_out, fa_z, _ = fm.preprocess(panel, list(fm.FACTOR_SPECS.keys()), neutral=fa_neutral)
    ic_df, ic_yearly = fm.ic_table(fa_out, fa_z, fa_target, sel_years)

    if ic_df.empty:
        st.warning("当前年份区间无足够配对样本，请放宽年份或切换目标口径。")
    else:
        best = ic_df.iloc[0]
        n_valid_f = int((ic_df["Rank IC"].abs() >= 0.03).sum())
        k1, k2, k3, k4 = st.columns(4)
        k1.metric("最强预测因子", best["因子"], delta=f"Rank IC {best['Rank IC']:.3f}")
        k2.metric("有效因子数（|IC|≥0.03）", f"{n_valid_f} / {len(ic_df)}")
        k3.metric("检验样本量", f"{int(ic_df['有效样本'].max()):,}")
        k4.metric("ICIR（最强因子）", f"{best['ICIR']:.2f}" if pd.notna(best["ICIR"]) else "—")

        c_ic, c_heat = st.columns([1.05, 1])
        with c_ic:
            st.markdown("##### 单因子 Rank IC 排序（红正绿负）")
            fig = go.Figure(go.Bar(
                x=ic_df["Rank IC"], y=ic_df["因子"], orientation="h",
                marker_color=style_bar_colors(ic_df["Rank IC"].fillna(0).values),
                text=[f"{v:+.3f}" if pd.notna(v) else "—" for v in ic_df["Rank IC"]],
                textposition="outside",
                hovertemplate="%{y}<br>Rank IC: %{x:.3f}<extra></extra>",
            ))
            fig.add_vline(x=0, line_color="#8B97A8", line_width=1)
            fig.update_layout(
                height=max(360, len(ic_df) * 38), margin=dict(l=10, r=55, t=18, b=24),
                xaxis_title="Spearman Rank IC", yaxis=dict(autorange="reversed"),
            )
            st.plotly_chart(fig, width="stretch")

        with c_heat:
            st.markdown("##### 逐年 Rank IC 稳定性")
            if not ic_yearly.empty:
                hm = ic_yearly.reindex(ic_df["因子"].values).dropna(how="all")
                hm.columns = [f"{int(c)}年" for c in hm.columns]
                fig_h = go.Figure(go.Heatmap(
                    z=hm.values, x=list(hm.columns), y=list(hm.index),
                    colorscale=[[0, "#27AE60"], [0.5, "#F7FAFD"], [1, "#C0392B"]],
                    zmid=0, zmin=-0.15, zmax=0.15,
                    text=[[f"{v:+.3f}" if pd.notna(v) else "" for v in row] for row in hm.values],
                    texttemplate="%{text}", textfont=dict(size=11),
                    colorbar=dict(title="Rank IC", thickness=12),
                ))
                fig_h.update_layout(height=max(360, len(ic_df) * 38), margin=dict(l=10, r=10, t=18, b=24))
                st.plotly_chart(fig_h, width="stretch")
            else:
                st.info("暂无逐年 IC 数据。")

        st.markdown("##### 因子有效性明细")
        show_ic = ic_df.copy()
        if is_ret:
            for col in ["Top-Bottom差"]:
                show_ic[col] = show_ic[col] * 100
            show_ic = show_ic.rename(columns={"Top-Bottom差": "Top-Bottom差(pp)"})
        st.dataframe(show_ic, width="stretch", hide_index=True)

        c_layer, c_corr = st.columns([1, 1])
        with c_layer:
            pick_label = st.selectbox("查看单因子五分层单调性", ic_df["因子"].tolist(), key="fa_pick_factor")
            pick_key = [k for k, v in fm.FACTOR_SPECS.items() if v[2] == pick_label][0]
            lp = fm.layer_profile(fa_out, fa_z[pick_key], fa_target, 5)
            if not lp.empty:
                vals = lp["目标均值"].values * (100 if is_ret else 1)
                fig_l = go.Figure(go.Bar(
                    x=lp["分层"], y=vals,
                    marker_color=["#C0392B" if v >= 0 else "#27AE60" for v in vals],
                    text=[f"{v:+.2f}" for v in vals], textposition="outside",
                ))
                unit = "持有期收益(%)" if is_ret else ("次年 ROE 变化(pp)" if fa_target == "fund_delta" else "次年 ROE(%)")
                fig_l.update_layout(height=330, yaxis_title=unit, margin=dict(l=10, r=10, t=20, b=40))
                st.plotly_chart(fig_l, width="stretch")
                st.caption(f"第 1 层为因子值最低组，第 5 层为最高组；样本数：" +
                           " / ".join(f"{int(n)}" for n in lp["样本数"].values))

        with c_corr:
            st.markdown("##### 因子相关性（Spearman）")
            cm = fm.factor_corr(fa_out, fa_z)
            if not cm.empty:
                fig_c = go.Figure(go.Heatmap(
                    z=cm.values, x=list(cm.columns), y=list(cm.index),
                    colorscale="Blues", zmin=-1, zmax=1,
                    text=[[f"{v:.2f}" for v in row] for row in cm.values],
                    texttemplate="%{text}", textfont=dict(size=10),
                    colorbar=dict(thickness=12),
                ))
                fig_c.update_layout(height=400, margin=dict(l=10, r=10, t=14, b=10))
                st.plotly_chart(fig_c, width="stretch")

        top3 = ic_df.head(3)
        st.info(
            "**自动解读**：在「" + fa_target_mode + "」口径下，"
            + "、".join(f"**{r['因子']}**（Rank IC {r['Rank IC']:+.3f}）" for _, r in top3.iterrows())
            + " 位列前三。通常 |IC| > 0.03 视为具备一定解释力，ICIR 衡量跨年稳定性；"
            "若分层均值未呈现单调递增，说明因子与结果可能非线性或受行业周期影响。"
            "本检验为单因子样本内统计，未做样本外滚动验证，不构成投资建议。"
        )

# ---------------- 模块九：多因子策略 ----------------
with tab9:
    st.subheader("📊 多因子策略：组合构建与评估")
    st.markdown(
        '<div class="factor-banner">'
        '<b>策略逻辑：</b>将多个已验证方向的基本面因子标准化后加权合成为综合分，'
        '每年按 t 年财报重新排序调仓，等权持有综合分最高的 Top-N 组合，'
        '与「当年全样本等权基准」和 Bottom-N 组合对照，评估是否稳定跑赢基准。'
        '</div>',
        unsafe_allow_html=True,
    )

    ms_target_options = target_options
    ms_target_map = {
        target_options[0]: "fund_delta",
        target_options[1]: "fund_level",
    }
    if has_ret:
        ms_target_map[target_options[2]] = "ret"
    ms_target_mode = st.radio("评估目标（双轨口径）", target_options, horizontal=True, key="ms_target")
    ms_target = ms_target_map[ms_target_mode]
    ms_is_ret = ms_target == "ret"
    ms_max_year = max(ret_years) if ms_is_ret else int(panel["year"].max())
    ms_neutral = st.checkbox("行业内中性化", value=True, key="ms_neutral")
    ms_years = st.slider("回测/检验年份区间", 2021, max(2021, ms_max_year), (2021, max(2021, ms_max_year)), key="ms_years")
    ms_sel_years = list(range(ms_years[0], ms_years[1] + 1))

    fac_labels = [v[2] for v in fm.FACTOR_SPECS.values()]
    fac_label_to_key = {v[2]: k for k, v in fm.FACTOR_SPECS.items()}
    default_fac = ["ROE", "毛利率", "现金含量", "低杠杆", "应收克制"]
    picked_labels = st.multiselect(
        "选择纳入模型的因子", fac_labels, default=default_fac, key="ms_factors",
        help="各因子的方向已在引擎中统一为「越大越优」，反向指标（低杠杆、应收克制、存货克制）已自动取反。",
    )
    w_mode = st.radio("权重方式", ["按 Rank IC 加权", "等权"], horizontal=True, key="ms_weight")
    top_n = st.slider("组合持股数 Top-N", 10, 100, 20, 10, key="ms_topn")
    st.caption("提示：Rank IC 加权按样本内检验结果分配权重，可切到「等权」做稳健性对照；"
               "缺失因子按行业中性的 0 分处理，仅纳入至少一半因子非空的样本。")

    if not picked_labels:
        st.warning("请至少选择一个因子。")
    else:
        picked_keys = [fac_label_to_key[x] for x in picked_labels]
        ms_out, ms_z, _ = fm.preprocess(panel, picked_keys, neutral=ms_neutral)
        ms_ic, _ = fm.ic_table(ms_out, ms_z, ms_target, ms_sel_years)
        if w_mode == "按 Rank IC 加权" and not ms_ic.empty:
            ic_map = dict(zip(ms_ic["因子"], ms_ic["Rank IC"].fillna(0)))
            raw_w = {k: max(float(ic_map.get(fm.FACTOR_SPECS[k][2], 0.0)), 0.01) for k in picked_keys}
        else:
            raw_w = {k: 1.0 for k in picked_keys}
        res = fm.strategy_eval(ms_out, ms_z, raw_w, ms_target, top_n=top_n, years=ms_sel_years)
        yr = res["yearly"]
        met = res["metrics"]

        if yr.empty:
            st.warning("当前参数下无有效回测样本，请调整年份或因子。")
        else:
            st.markdown("##### 策略评估指标")
            grid = st.columns(min(4, max(1, len(met))))
            for idx, (label, val) in enumerate(met.items()):
                with grid[idx % len(grid)]:
                    if isinstance(val, (int, float)):
                        st.metric(label, f"{val:.2f}" if isinstance(val, float) else f"{val}")
                    else:
                        st.metric(label, str(val))

            chart_yr = yr.copy()
            if ms_is_ret:
                for c in ["Top组合", "基准(全样本)", "Bottom组合", "超额", "Top中位"]:
                    chart_yr[c] = chart_yr[c] * 100

            c_perf, c_ex = st.columns([1.25, 1])
            with c_perf:
                st.markdown(f"##### 逐年组合表现（{'%' if ms_is_ret else 'pp / %'}）")
                fig = go.Figure()
                fig.add_trace(go.Bar(x=chart_yr["年份"].astype(str), y=chart_yr["Top组合"], name=f"Top-{top_n} 组合",
                                     marker_color="#C0392B"))
                fig.add_trace(go.Bar(x=chart_yr["年份"].astype(str), y=chart_yr["基准(全样本)"], name="全样本等权基准",
                                     marker_color="#1652B8"))
                fig.add_trace(go.Bar(x=chart_yr["年份"].astype(str), y=chart_yr["Bottom组合"], name=f"Bottom-{top_n} 组合",
                                     marker_color="#7F8C9B"))
                fig.update_layout(barmode="group", height=340, margin=dict(l=10, r=10, t=30, b=20),
                                  legend=dict(orientation="h", y=1.12))
                st.plotly_chart(fig, width="stretch")

            with c_ex:
                st.markdown("##### 相对基准超额（红正绿负）")
                fig_e = go.Figure(go.Bar(
                    x=chart_yr["年份"].astype(str), y=chart_yr["超额"],
                    marker_color=style_bar_colors(chart_yr["超额"].values),
                    text=[f"{v:+.2f}" for v in chart_yr["超额"]], textposition="outside",
                ))
                fig_e.add_hline(y=0, line_color="#8B97A8", line_width=1)
                fig_e.update_layout(
                    height=340, margin=dict(l=10, r=10, t=30, b=20),
                    yaxis_title="超额（%）" if ms_is_ret else "超额（pp）",
                )
                st.plotly_chart(fig_e, width="stretch")

            if ms_is_ret:
                nav = np.cumprod(1 + yr["Top组合"].values)
                bnav = np.cumprod(1 + yr["基准(全样本)"].values)
                st.markdown("##### 累计净值曲线（起点 = 1.00，年度调仓复利）")
                fig_n = go.Figure()
                fig_n.add_trace(go.Scatter(x=yr["年份"].astype(str), y=nav, name=f"Top-{top_n} 组合",
                                           mode="lines+markers", line=dict(color="#C0392B", width=3)))
                fig_n.add_trace(go.Scatter(x=yr["年份"].astype(str), y=bnav, name="全样本等权基准",
                                           mode="lines+markers", line=dict(color="#1652B8", width=2, dash="dot")))
                fig_n.add_hline(y=1.0, line_color="#B7C4D6", line_width=1)
                fig_n.update_layout(height=300, margin=dict(l=10, r=10, t=24, b=20), yaxis_title="累计净值",
                                    legend=dict(orientation="h", y=1.12))
                st.plotly_chart(fig_n, width="stretch")
            else:
                cum = chart_yr["超额"].cumsum()
                st.markdown("##### 累计超额 ΔROE（pp）")
                fig_n = go.Figure(go.Scatter(x=chart_yr["年份"].astype(str), y=cum, mode="lines+markers",
                                             line=dict(color="#1652B8", width=3),
                                             fill="tozeroy", fillcolor="rgba(22,82,184,0.10)"))
                fig_n.add_hline(y=0, line_color="#B7C4D6", line_width=1)
                fig_n.update_layout(height=280, margin=dict(l=10, r=10, t=20, b=20), yaxis_title="累计超额（pp）")
                st.plotly_chart(fig_n, width="stretch")

            st.markdown("##### 逐年明细")
            disp = chart_yr.copy()
            if "Top胜率(%)" in disp:
                disp = disp.rename(columns={"Top胜率(%)": "Top组合胜率(%)"})
            st.dataframe(disp.round(2), width="stretch", hide_index=True)

            hold = res["holdings"].copy()
            if not hold.empty:
                st.markdown(f"##### 最新因子年（{int(yr['年份'].max())}）Top-{top_n} 组合名单")
                if ms_is_ret:
                    hold["目标值"] = (hold["目标值"] * 100).round(2)
                    hold = hold.rename(columns={"目标值": "持有期收益(%)"})
                else:
                    hold = hold.rename(columns={"目标值": "次年ΔROE(pp)" if ms_target == "fund_delta" else "次年ROE(%)"})
                st.dataframe(hold.reset_index(drop=True), width="stretch", hide_index=True)

            if ms_is_ret:
                st.markdown(
                    '<div class="rule-boundary"><b>回测口径与局限：</b>'
                    '行情数据为 AkShare 腾讯源后复权日线，每年取 4 月最后一个交易日收盘价，'
                    '按「t 年年报披露后于 t+1 年 4 月末买入、持有至 t+2 年 4 月末」计算年度收益，'
                    '严格规避财报前视偏差；年化超额 = 组合年化收益 − 全样本等权基准年化收益，'
                    '夏普比率按无风险利率 2% 估算，最大回撤基于年度复利净值。'
                    '未计入交易佣金、印花税、滑点、涨跌停与停牌流动性约束，且仅 4 个完整持有期，'
                    '样本外稳健性有限，<b>仅供课程方法演示，不构成投资建议</b>。</div>',
                    unsafe_allow_html=True,
                )
            else:
                st.markdown(
                    '<div class="rule-boundary"><b>口径说明：</b>'
                    '本节评估的是多因子组合相对全样本在「次年 ROE 改善 / 水平」上的超额表现，'
                    '属于<b>基本面质量预测</b>，不等同于股价收益回测。'
                    '若要检验策略的真实市场收益，请切换到「真实行情｜披露后持有期收益」口径。</div>',
                    unsafe_allow_html=True,
                )

# ---------------- 模块七：大模型辅助解读 ----------------
with tab6:
    st.subheader("🤖 大模型智能解读")
    st.caption("上传想了解的公司清单或补充材料：系统先在本地 1000 家财务库核实并计算指标，再交由大模型生成可溯源的解读。")
    st.info("**设计边界**：大模型只解读本地已核实的数值，不提供也不推测库外财务数字；前五个模块的规则筛选与四问结论保持确定性、可复现。")

    llm_cfg = get_llm_config()
    llm_ready = bool(llm_cfg["key"].strip())

    col_up, col_q = st.columns([1, 1])
    with col_up:
        company_file = st.file_uploader(
            "上传公司清单（CSV / Excel / TXT）",
            type=["csv", "xlsx", "xls", "txt"], key="llm_company_file",
        )
        manual_names = st.text_area(
            "或直接粘贴公司简称 / 6 位代码（逗号、空格或换行分隔）",
            height=82, placeholder="例如：贵州茅台, 600519, 美的集团", key="llm_manual_names",
        )
        material_file = st.file_uploader(
            "可选：上传研报 / 财报摘要（TXT / MD / CSV）",
            type=["txt", "md", "csv"], key="llm_material_file",
        )
    with col_q:
        question_preset = st.selectbox("选择要回答的问题", [
            "对比这些公司的盈利能力、成长质量与现金流状况，给出核心结论",
            "哪些公司存在盈利与现金流背离或应收扩张过快的风险？",
            "这些公司在所属消费板块中分别处于什么位置？",
            "自定义问题",
        ], key="llm_question_preset")
        custom_q = st.text_area("自定义问题", height=68, key="llm_custom_q") if question_preset == "自定义问题" else ""
        question = custom_q.strip() if question_preset == "自定义问题" and custom_q.strip() else question_preset
        st.caption(f"模型：{llm_cfg['model']} · OpenAI 兼容接口 · 结果仅作辅助解读，不构成投资建议")

    material_text = ""
    if material_file is not None:
        if material_file.size > MAX_UPLOAD_BYTES:
            st.error("补充材料超过 2MB，请精简后再上传。")
        else:
            material_file.seek(0)
            material_text = material_file.getvalue().decode("utf-8", errors="ignore")[:MAX_MATERIAL_CHARS]
            st.caption(f"已读取补充材料 {len(material_text)} 字（超出部分已截断）")

    try:
        tokens = extract_company_tokens(company_file, manual_names)
    except ValueError as exc:
        st.error(str(exc))
        tokens = []
    matched, unmatched = match_companies(tokens, df_all) if tokens else ([], [])
    if len(matched) > MAX_COMPANIES:
        st.warning(f"匹配到 {len(matched)} 家公司，为保证解读质量与成本，仅取前 {MAX_COMPANIES} 家。")
        matched = matched[:MAX_COMPANIES]

    facts_df = build_fact_sheet(matched, df_all) if matched else pd.DataFrame()
    prompt = build_prompt(question, facts_df, unmatched, material_text) if (matched or material_text.strip()) else ""

    if matched:
        st.markdown("##### ✅ 本地核实结果（来自 2021–2025 财务库）")
        st.dataframe(facts_df, width="stretch", hide_index=True)
    if unmatched:
        st.warning("以下输入未收录于本地 1000 家样本，不会交给模型推测：" + "、".join(unmatched[:20]))
    if not matched and not material_text.strip():
        st.info("上传公司清单或粘贴公司名后，系统会先在此展示本地核实结果。")

    with st.expander("查看将发送给大模型的 Prompt（数据防幻觉约束）"):
        st.code(
            prompt if prompt else "请先输入公司或补充材料，系统将自动生成仅含已核实数值的 Prompt。",
            language="text",
        )

    generate = st.button("生成智能解读", type="primary", disabled=not llm_ready or not prompt, key="llm_generate")
    if generate and prompt and llm_ready:
        try:
            with st.spinner("DeepSeek 正在依据已核实数据生成解读..."):
                placeholder = st.empty()
                answer = ""
                for delta in stream_llm_answer(prompt, llm_cfg):
                    answer += delta
                    placeholder.markdown(answer + "▌")
                placeholder.markdown(answer)
            st.caption("解读由大模型基于上述已核实数据生成，请以上方本地表格与原始财务库为准。")
        except Exception as exc:
            st.error(f"模型调用失败：{exc}。请检查 Secrets 中的 API Key、账户余额与网络连通性。")

st.markdown(
    '<div class="footer-note">'
    '<span>财务数据来自 AkShare（东方财富公开年报），行情来自 AkShare（腾讯后复权日线）· 仅供课程分析演示，不构成投资建议</span>'
    '<span class="footer-tag">SWUFE · 数据分析与可视化</span>'
    '</div>',
    unsafe_allow_html=True,
)
