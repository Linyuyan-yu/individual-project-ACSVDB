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
6. **规律总结（跨年度统计）** — 基于全样本 3,989 个「当年 → 次年」配对样本，用中位数与比例总结 6 条可复现规律：盈利背离的见顶回落信号、风险信号叠加梯度、高杠杆与低盈利、现金含量与盈利稳健性、存货与应收信号区分度、12 板块五年 ROE 中枢变化。该模块本身只检验对次年财务基本面的影响，不推导股价方向。
7. **因子分析（🧪）** — 从"展示指标"升级为"检验因子有效性"。内置 9 个基本面因子（ROE、毛利率、净利率、营收/利润增速、现金含量、低杠杆、应收克制、存货克制），按年度做 1%/99% 去极值、z-score 标准化、可选行业内中性化与方向统一；输出 Spearman Rank IC、ICIR、逐年 IC 热力图、五分层单调性与因子相关性矩阵。支持**双轨目标**：基本面代理（次年 ROE 变化 / 水平）与真实行情收益。
8. **多因子策略（📊）** — 将所选因子按等权或 Rank IC 加权合成综合分，每年按 t 年财报调仓，等权持有 Top-N 组合，与全样本等权基准、Bottom-N 组合对照。展示逐年表现、超额收益、累计净值/累计超额、策略指标（行情口径：年化收益、年化超额、夏普、最大回撤、信息比率、胜率；基本面口径：平均超额 ΔROE、跑赢年数）与最新持仓名单。明确边界：未计交易成本、涨跌停与流动性约束，仅供课程方法演示，不构成投资建议。
9. **智能解读（大模型辅助）** — 使用者上传公司清单（CSV/Excel/TXT）或研报摘要，系统先在本地 1000 家财务库精确匹配并计算指标，再把已核实数据与统计口径组装成结构化 Prompt，调用 DeepSeek（OpenAI 兼容接口）流式生成「核心发现 / 风险提示 / 数据口径」三段解读。页面可展开审查完整 Prompt，未收录公司不作推测。所有数字来自本地确定性计算，大模型只负责解读，不构成投资建议。

### 大模型密钥配置（可选）

密钥不写入代码、不进入公开仓库，通过环境变量或 Streamlit Secrets 注入：

- **Streamlit Cloud**：在应用后台 `Settings → Secrets` 添加 `LLM_API_KEY = '你的 DeepSeek Key'`（可选 `LLM_MODEL = 'deepseek-flash'`、`LLM_BASE_URL = 'https://api.deepseek.com'`），保存后自动重启生效。
- **本地运行**：在项目根目录新建 `.streamlit/secrets.toml` 写入相同内容（该文件已在 `.gitignore` 中排除），或设置系统环境变量 `LLM_API_KEY`。

未配置密钥时应用自动进入**降级模式**：智能解读按钮停用，但本地核实表格与 Prompt 预览可正常演示，不影响其余八个模块。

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

### 行情收益数据（因子与策略模块）

由 `data/fetch_price_returns.py` 通过 AkShare **腾讯后复权日线**（`stock_zh_a_hist_tx`）批量抓取，生成 `data/price_returns.csv`：

```bash
python data/fetch_price_returns.py
```

严格无未来函数的对齐口径：t 年年报最晚于 t+1 年 4 月 30 日披露，因此取 t+1 年 4 月最后一个交易日的后复权收盘价买入，持有至 t+2 年 4 月最后一个交易日卖出，`ret_t = P_(t+2,04) / P_(t+1,04) - 1`。可评估因子年份为 2021–2024（4 个完整持有期）。若该文件缺失，因子/策略模块自动降级到基本面代理口径并提示，不影响其他页面。

早期 42 家精选样本数据备份于 `data/financial_data_42_backup.csv`，早期逐公司拉取脚本为 `data/fetch_real_data.py`，均仅作留底，app 不读取。

## 部署到 Streamlit Cloud

1. 把本仓库 push 到 GitHub
2. 打开 [share.streamlit.io](https://share.streamlit.io)，用 GitHub 账号登录
3. 选择本仓库，Main file 填 `app.py`，点击 Deploy
4. 得到公开链接，答辩时直接分享

## 技术栈

Python · Streamlit · Pandas · Plotly · NumPy · AkShare · OpenAI SDK（DeepSeek 兼容接口）
