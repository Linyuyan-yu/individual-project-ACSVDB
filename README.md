# A 股消费行业财务分析看板

基于 Streamlit 的交互式可视化看板，面向普通投资者快速分析 A 股消费行业上市公司的财务状况。

> 当前使用**模拟数据**（42 家公司 × 2021–2025 年），仅用于功能演示，非真实财务数据。

本仓库同时保留了早期练手的小应用，两者互不冲突：

| 文件 | 说明 |
|---|---|
| `app.py` | **主应用** — 财务分析看板（部署时选它） |
| `my-first-cloud-app.py` | 早期练手 — "我的第一个云端应用"复利计算器 |
| `my-app.py` | 早期示例脚本 — Hello ACSVDB |

## 功能模块

1. **行业对比概览** — 按所选指标对各公司排序，横向柱状图对比
2. **条件筛选选股** — 滑块设置 ROE、毛利率、负债率、营收增速等门槛，自动筛选并计算综合得分排序
3. **公司详情分析** — 近 N 年指标趋势折线图 + 与行业平均对比的雷达图
4. **风险预警提示** — 自动标记应收账款异常、存货异常、现金流连续为负、高负债公司

## 本地运行

```bash
# 1. 创建虚拟环境
python -m venv .venv

# 2. 激活虚拟环境
# Windows:
.venv\Scripts\activate
# macOS / Linux:
source .venv/bin/activate

# 3. 安装依赖
pip install -r requirements.txt

# 4. 启动
streamlit run app.py
```

Windows 用户也可直接双击 `run.bat`（需先完成第 1–3 步）。

浏览器打开 `http://localhost:8501` 即可。

## 替换为真实数据

把 Tushare Pro 拉取的数据整理成与 `data/financial_data.csv` 相同的列结构，覆盖该文件即可。app 会自动读取新数据，无需重启。

必需列：
- `code`, `name`, `industry`, `year`
- `roe`, `gross_margin`, `net_margin`, `revenue_growth`, `profit_growth`
- `debt_ratio`, `current_ratio`, `operating_cashflow`, `cashflow_to_profit`
- `ar_growth_gap`, `inventory_growth_gap`

`data/generate_data.py` 是模拟数据生成脚本，可作为字段格式的参考。

## 部署到 Streamlit Cloud

1. 把本仓库 push 到 GitHub
2. 打开 [share.streamlit.io](https://share.streamlit.io)，用 GitHub 账号登录
3. 选择本仓库，Main file 填 `app.py`，点击 Deploy
4. 得到公开链接，答辩时直接分享

## 技术栈

Python · Streamlit · Pandas · Plotly · NumPy
