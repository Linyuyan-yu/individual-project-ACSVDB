# A 股消费行业财务分析看板

基于 Streamlit 的交互式分析看板，面向普通投资者与课程项目，分析 A 股消费行业上市公司的财务状况。

> 数据来自 **AkShare**（东方财富公开财务数据），大消费 12 个板块共 **1000 家公司 × 2021–2025 年报（4989 行）**，**真实财务数据**。仅供分析演示，不构成投资建议。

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
5. **深度分析（问题驱动）** — 从"展示数据"升级为"用数据回答问题"，四个子模块均**自动生成结论**：
   - **Q1 盈利质量**：高 ROE 就一定赚钱吗？ROE × 现金含量四象限，识别"纸面富贵"公司
   - **Q2 增长含金量**：高增长是真增长还是赊账？应收/存货增速差匹配检验
   - **Q3 行业结构**：十二大消费赛道谁的赚钱质量最高？三维标准化综合排名
   - **Q4 风险信号有效性**：异常信号能提前预警吗？用历史数据做分组回测验证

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

## 数据来源与更新

真实财务数据由 `data/fetch_bulk_data.py` 通过 AkShare 东财数据中心**批量报表接口**拉取，免费、无需 token、无积分门槛：

```bash
pip install akshare
python data/fetch_bulk_data.py
```

脚本按报告期一次性拉取全市场业绩报表、资产负债表、现金流量表（5 年 × 3 表 = 15 次调用），从大消费 12 个板块中按 2025 年营业总收入降序取前 **1000 家**，生成 `data/financial_data.csv`。app 检测到文件更新后自动重新读取，无需重启。

板块口径：食品饮料、家用电器、美容护理、商贸零售、纺织服饰、农林牧渔、社会服务、文化传媒、轻工家居、医药生物、汽车消费、消费电子（由东财/申万二级行业映射而来）。

数据字段：
- `code`, `name`, `industry`, `year`
- `roe`, `gross_margin`, `net_margin`, `revenue_growth`, `profit_growth`
- `debt_ratio`, `operating_cashflow`, `cashflow_to_profit`
- `ar_growth_gap`, `inventory_growth_gap`

早期 42 家精选样本数据备份于 `data/financial_data_42_backup.csv`，早期逐公司拉取脚本为 `data/fetch_real_data.py`，均仅作留底，app 不读取。

## 部署到 Streamlit Cloud

1. 把本仓库 push 到 GitHub
2. 打开 [share.streamlit.io](https://share.streamlit.io)，用 GitHub 账号登录
3. 选择本仓库，Main file 填 `app.py`，点击 Deploy
4. 得到公开链接，答辩时直接分享

## 技术栈

Python · Streamlit · Pandas · Plotly · NumPy · AkShare
