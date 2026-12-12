# INSIGHT AI

### AI-Powered Consumer Intelligence & Market Strategy Platform
### AI 消费者洞察与市场策略驾驶舱

**From Consumer Evidence to Business Strategy**  
让消费者证据转化为商业决策依据

![Version](https://img.shields.io/badge/Version-V0.3-blue)
![Status](https://img.shields.io/badge/Status-In%20Development-orange)
![Python](https://img.shields.io/badge/Python-3776AB)
![Streamlit](https://img.shields.io/badge/Streamlit-FF4B4B)
![Dify](https://img.shields.io/badge/AI-Dify-1677FF)
![SQLite](https://img.shields.io/badge/Database-SQLite-003B57)
![Plotly](https://img.shields.io/badge/Visualization-Plotly-3F4F75)

---

## 00 | Product Showcase · 产品展示

**V0.3 development edition · Actual application screenshots / 实际运行截图**

The dashboard presents six local demonstration reviews. The data engineering examples use a separate two-record controlled test dataset. These are simulated data, not representative market findings or measured business outcomes.

首页使用6条本地模拟评论；数据工程展示使用独立的2条受控测试记录。以下均为实际软件运行截图，不代表真实市场研究结论或商业收益。

### Dashboard · 驾驶舱总览

Dynamic product and channel filters, four research metrics, and product rating visualization. 产品与渠道联动筛选、四项动态研究指标及产品评分可视化。

![Dashboard 驾驶舱总览](docs/screenshots/01_dashboard.png)

### Consumer Evidence & Data Center · 消费者证据与数据中心

Source record IDs and original comments, plus a separate multi-format research data import interface. 原始评论及记录编号展示，以及独立的多格式研究数据导入入口。

![Consumer evidence and data center 消费者证据与数据中心](docs/screenshots/02_evidence_and_data_center.png)

<details>
<summary>Data Engineering Showcase · 展开数据质量审计与清洗展示（3张截图）</summary>

### Data Quality Audit · 数据质量审计

![Quality audit 数据质量审计](docs/screenshots/03_quality_audit.png)

### Cleaning Configuration · 数据清洗配置

![Cleaning configuration 数据清洗配置](docs/screenshots/04_cleaning_configuration.png)

### Cleaning Results · 数据清洗结果

![Cleaning results 数据清洗结果](docs/screenshots/05_cleaning_results.png)

The controlled test retained both records, performed six standardization operations, removed no records and reported no conversion errors. 受控测试保留2条记录，完成6次标准化操作，无记录删除及转换错误。

</details>

---

## 01 | Project Overview · 项目概述

INSIGHT AI is an AI-assisted consumer intelligence and market strategy platform designed to transform fragmented research data into structured, traceable, and actionable business insights.

The project combines consumer research methodology, data engineering, AI workflows, business analysis, and interactive visualization.

INSIGHT AI 是一个面向消费者研究、市场洞察与商业策略分析场景的 AI 辅助研究平台。

项目旨在解决传统市场研究过程中数据来源分散、人工处理效率低、分析标准不统一、AI 生成结论缺乏证据追溯等问题，将研究数据逐步转化为结构化、可核验、可执行的商业洞察。

项目采用模块化开发方式，持续探索 AI 技术与专业市场研究方法的融合。

---

## 02 | Business Problems · 商业痛点

| Business Challenge 商业痛点 | Proposed Solution 解决方案 |
|---|---|
| Fragmented research data 研究数据分散 | Unified data ingestion 统一数据导入 |
| Inconsistent data quality 数据质量不统一 | Automated quality audit 自动质量审计 |
| Time-consuming manual processing 人工处理效率低 | Configurable data cleaning 可配置数据清洗 |
| Limited research adaptability 研究场景适配不足 | Research-specific processing profiles 场景化研究配置 |
| AI hallucination and unsupported claims AI幻觉及无证据结论 | Evidence tracing and independent validation 证据追溯与独立审核 |
| Difficulty translating insights into action 洞察难以转化为行动 | Structured strategy generation and validation design 结构化策略及验证设计 |

Some solutions are currently under development.

部分解决方案仍处于持续开发阶段。

---

## 03 | Product Positioning · 产品定位

### Target Users · 目标用户

- Market Research Analysts 市场研究分析师
- Consumer Insights Analysts 消费者洞察分析师
- User Researchers 用户研究人员
- Business and Strategy Analysts 商业及战略分析师
- Product and Marketing Teams 产品及市场团队

### Business Value · 商业价值

- Improve research efficiency 提升研究效率
- Standardize analytical workflows 标准化分析流程
- Improve evidence traceability 强化证据追溯
- Reduce unsupported AI-generated conclusions 降低无证据AI结论风险
- Support evidence-based business decisions 支持循证商业决策

These are intended product benefits rather than measured commercial outcomes.

以上为项目设计目标，暂不代表已经验证的商业收益。

---

## 04 | Core Capabilities · 核心功能

### Implemented · 已实现

- Interactive research dashboard with four dynamic research KPIs and product/channel filters
- CSV, Excel, JSON and TXT data ingestion
- Automated data quality auditing
- Missing value and duplicate record detection
- ID uniqueness checking
- Configurable numeric and date normalization
- Research scenario recognition
- Recommended data processing configurations
- Original research text preservation and consistent protected-text rules across web audit and cleaning audits
- Data cleaning operation logs
- Source record traceability
- CSV and JSON processing result export
- Basic local SQLite data storage
- Interactive data visualization

中文功能说明：

- 交互式消费者研究驾驶舱：四项动态研究指标、产品与渠道联动筛选
- CSV、Excel、JSON、TXT多格式数据导入
- 自动化数据质量审计
- 缺失值及重复记录检测
- 唯一ID检查
- 可配置的数值及日期标准化
- 研究场景适配
- 数据处理规则自动推荐
- 指定研究原文字段保护，网页审计与清洗前后审计采用一致的保护规则
- 数据清洗操作日志
- 原始记录位置追溯
- CSV及JSON数据处理结果导出
- 基础SQLite本地数据存储
- 交互式数据可视化

### In Development · 开发中

- Research-aware data type validation
- Advanced data quality control
- Structured data schema validation
- Reproducible research processing workflows

正在优化研究场景感知型数据质量审计、结构化数据校验及研究处理流程的可复用性。

### Planned · 规划功能

- Quantitative survey generation and analysis
- Qualitative interview guide generation and analysis
- Consumer needs and pain point analysis
- Consumer segmentation and persona development
- Competitor and market intelligence
- AI-assisted business strategy generation
- Multi-model independent review
- Evidence-based hallucination control
- Historical research management and comparison
- Professional business report generation

后续计划建设定量问卷、定性访谈、消费者需求与痛点、用户画像与分群、竞品与市场分析、商业策略生成、多模型独立审核、历史研究管理及专业报告生成模块。

Earlier Dify workflow prototypes explored several AI analysis capabilities. Their full integration into the local application remains part of the development roadmap.

前期已通过Dify工作流原型探索部分AI分析能力，其与本地驾驶舱的完整集成仍属于后续开发任务。

---

## 05 | System Architecture · 系统架构

### Current Architecture · 当前架构

```mermaid
flowchart TD
    A[Research Data 研究数据] --> B[Data Ingestion 数据导入]
    B --> C[Research Profiles 研究场景适配]
    C --> D[Data Quality Audit 数据质量审计]
    D --> E[Data Cleaning 数据清洗]
    E --> F[Post-cleaning Audit 清洗后审计]
    F --> H[Data Export 数据导出]
    X[Local Demo Reviews 本地演示评论] --> G[Interactive Dashboard 可视化驾驶舱]
```

The current dashboard reads local demonstration data independently of the upload and cleaning pipeline; uploaded research data is not yet automatically reflected in the dashboard KPIs.

当前首页读取独立的本地演示数据，上传与清洗后的研究数据尚未自动联动首页指标。

### Target Architecture · 目标架构

```mermaid
flowchart TD
    A[Research Data and Business Context] --> B[Data Engineering]
    B --> C[Research Methodology]
    C --> D[Quantitative Research]
    C --> E[Qualitative Research]
    D --> F[Consumer Intelligence]
    E --> F
    F --> G[Market and Competitor Intelligence]
    G --> H[Business Strategy Generation]
    H --> I[Independent AI Review]
    I --> J[Evidence Validation]
    J --> K[Decision Dashboard and Reports]
```

The target architecture represents the intended future system rather than fully implemented functionality.

目标架构为项目长期设计规划，并非当前所有模块均已实现。

---

## 06 | Research Methodology · 研究方法

The project is designed around a research-driven analytical framework rather than relying solely on AI-generated summaries.

项目以商业研究方法为核心，而非单纯依赖大语言模型生成总结。

### Quantitative Research · 定量研究

Planned analytical methods:

- Descriptive statistics 描述性统计
- Cross-tabulation 交叉分析
- Consumer satisfaction analysis 消费者满意度分析
- Purchase intention analysis 购买意愿分析
- Consumer segmentation 消费者分群
- Survey-based hypothesis validation 问卷假设验证

### Qualitative Research · 定性研究

Planned analytical methods:

- Interview guide design 访谈提纲设计
- Thematic coding 主题编码
- Consumer motivation analysis 消费动机分析
- Pain point identification 痛点识别
- Evidence extraction 原文证据提取
- Hypothesis development 研究假设形成

### Business Strategy · 商业策略

Proposed strategic framework:

Research Evidence → Consumer Insights → Market Opportunities → Strategic Options → MVP Validation → KPI Evaluation

研究证据 → 消费者洞察 → 市场机会 → 策略方案 → 最小可行验证 → KPI评估

---

## 07 | Evidence Governance · 证据管理与质量控制

INSIGHT AI emphasizes evidence integrity and responsible use of AI.

项目强调证据完整性及AI分析的可靠性。

### Design Principles · 设计原则

1. Preserve original research evidence.
2. Maintain traceable source record references.
3. Separate observed facts from analytical hypotheses.
4. Calculate quantitative metrics from actual data.
5. Avoid unsupported consumer segmentation.
6. Do not fabricate citations or statistical results.
7. Require sufficient evidence before making conclusions.
8. Use independent validation for high-impact decisions.

中文原则：

1. 严格保护研究原始证据。
2. 保留原始记录追溯信息。
3. 区分已验证事实与待验证假设。
4. 所有定量指标必须来自实际数据计算。
5. 避免证据不足的消费者分群。
6. 禁止虚构引用、统计结果及研究证据。
7. 根据证据充分程度形成研究结论。
8. 对重要商业判断引入独立审核机制。

Original text preservation and processing logs have been implemented and tested on small controlled datasets. Protected text retains leading and trailing spaces, line breaks and numeric-looking strings in the tested JSON export. Advanced AI evidence validation remains under development.

原文保护及数据处理日志已在小规模受控测试数据中实现并验证。受测 JSON 导出保留原文首尾空格、换行及数字形式字符串。高级 AI 证据核验机制仍待开发。

### Quality Assurance · 阶段性测试成果

| Test scenario 测试场景 | Observed result 实际结果 |
|---|---|
| Full demo dataset 全量演示数据 | 6 reviews / 3.83 mean rating / 3 products / 4 channels |
| Single product 单产品筛选 | 2 reviews / 4.50 mean rating |
| Product + channel 双条件筛选 | 1 review / 5.00 mean rating / R001 |
| Empty filter result 空样本 | 0 reviews / N/A rating / empty-state messages |
| Controlled cleaning 受控清洗 | 2 retained / 6 operations / 0 deletions / 0 conversion errors |
| Pre- and post-cleaning audits 清洗前后审计 | Passed on the controlled test dataset 受控样本通过 |
| JSON text preservation JSON原文保护 | Both test strings retained 两条测试原文完整保留 |

These checks cover specific controlled cases, not exhaustive regression coverage. Clean-environment deployment, structured JSON schema validation and broader edge-case testing remain pending. Date strings are normalized to ISO format but may still be classified as text by the generic audit.

以上仅为特定受控场景的测试结果，不代表全面回归测试已完成。独立环境部署、结构化 JSON Schema 审核及更广泛的边界测试仍待完成；日期字符串虽已标准化为 ISO 格式，通用审计仍可能将其识别为文本。

---

## 08 | Research Case · 研究应用案例

### POP MART — Singapore Consumer Intelligence

### 泡泡玛特 · 新加坡潮玩消费者研究

The initial research prototype explored consumer motivations, pain points, and potential business opportunities in the designer toy market.

初始研究原型以新加坡潮玩市场为应用场景，探索消费者购买动机、消费痛点及潜在市场机会。

Research dimensions include:

- IP design and emotional value
- Collection motivation
- Product pricing
- Duplicate blind box products
- Inventory availability
- Gift purchasing scenarios

主要研究维度包括IP设计与情绪价值、收藏动机、产品定价、盲盒重复款、库存可获得性及礼品消费场景。

The initial prototype used a small demonstration dataset. Its findings are exploratory hypotheses rather than representative market conclusions.

初始原型使用小规模演示数据，其研究发现属于探索性假设，不代表整个新加坡消费者市场。

---

## 09 | Technology Stack · 技术栈

| Technology 技术 | Purpose 用途 |
|---|---|
| Python | Data processing and application logic 数据处理及应用逻辑 |
| Streamlit | Interactive dashboard 交互式驾驶舱 |
| Plotly | Data visualization 数据可视化 |
| SQLite | Local data storage 本地数据存储 |
| OpenPyXL | Excel file processing Excel文件处理 |
| Dify | Earlier AI workflow prototypes and planned integration AI工作流原型及后续集成 |
| Git / GitHub | Version control 版本管理 |
| AI-assisted development | Development support AI辅助开发 |

---

## 10 | Repository Structure · 项目结构

```text
INSIGHT-AI/
├── app.py
├── requirements.txt
├── README.md
├── .gitignore
├── .gitattributes
├── docs/
│   └── screenshots/
│       ├── 01_dashboard.png
│       ├── 02_evidence_and_data_center.png
│       ├── 03_quality_audit.png
│       ├── 04_cleaning_configuration.png
│       └── 05_cleaning_results.png
└── modules/
    ├── __init__.py
    ├── data_loader.py
    ├── data_audit.py
    ├── data_cleaner.py
    ├── data_center.py
    └── research_profiles.py
```

### Module Responsibilities · 模块职责

| Module 模块 | Responsibility 职责 |
|---|---|
| app.py | Main application and dashboard 主程序与驾驶舱 |
| data_loader.py | Multi-format data ingestion 多格式数据导入 |
| data_audit.py | Data quality assessment 数据质量审计 |
| data_cleaner.py | Data normalization and cleaning 数据清洗及标准化 |
| data_center.py | Research data management interface 数据管理交互界面 |
| research_profiles.py | Research scenario configuration 研究场景配置 |

Local research data, databases, private configurations, and virtual environments are excluded from version control.

本地研究数据、数据库、私人配置及虚拟环境不纳入版本管理。

---

## 11 | Quick Start · 运行指南

### Intended Local Setup · 计划中的本地运行方式

```bash
git clone https://github.com/QinYili-Liz/INSIGHT-AI.git
cd INSIGHT-AI
python -m venv .venv
```

For Windows:

```bat
.venv\Scripts\activate
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

### Current Limitations · 当前运行限制

The current development version may depend on local demonstration datasets that are not included in this repository.

The repository does not include local research data or a reproducible sample dataset. Setup instructions are provided below; clean-environment testing is still pending.

当前开发版本可能依赖未上传至仓库的本地演示数据。

本仓库未包含本地研究数据或可复现的示例数据集。下方已提供环境配置说明；独立干净环境测试仍待完成。

---

## 12 | Development Roadmap · 开发路线图

### Phase 1 — Research Prototype

- [x] Initial Dify workflow prototype
- [x] Consumer research analytical framework
- [x] Basic evidence-based analysis design

### Phase 2 — Local Dashboard

- [x] Python application
- [x] Streamlit dashboard
- [x] Interactive visualization
- [x] Basic SQLite storage

### Phase 3 — Data Engineering

- [x] Multi-format data ingestion
- [x] Data quality audit
- [x] Configurable data cleaning
- [x] Research scenario adaptation
- [x] Original text preservation
- [x] Processing logs and export
- [x] Protected-text audit rule alignment 原文保护审计规则联动
- [x] Controlled dashboard and JSON export regression checks 受控驾驶舱及JSON导出回归测试
- [ ] Advanced research-aware quality validation
- [ ] Comprehensive regression testing

### Phase 4 — Research Intelligence

- [ ] Quantitative research system
- [ ] Qualitative research system
- [ ] Consumer intelligence
- [ ] User segmentation and persona development

### Phase 5 — Market Strategy

- [ ] Competitor analysis
- [ ] Market opportunity identification
- [ ] Business strategy generation
- [ ] MVP and KPI validation design

### Phase 6 — AI Governance

- [ ] Multi-model review
- [ ] Evidence validation
- [ ] Hallucination risk control
- [ ] Research quality evaluation

### Phase 7 — Productization

- [ ] Historical research management
- [ ] Advanced decision dashboard
- [ ] Professional report export
- [ ] Reproducible deployment
- [x] V0.3 dashboard visual refresh and screenshot demonstration V0.3界面升级及截图展示
- [x] Public GitHub repository release GitHub代码仓库公开发布
- [ ] Full end-to-end product demonstration and production-ready release 完整端到端产品演示及正式产品发布

---

## 13 | About the Developer · 开发者介绍

**Qin Yili**

Master of Management — Digital Marketing  
University College Dublin

My interests focus on consumer intelligence, market research, competitive analysis, business strategy, and practical AI applications.

My background combines digital marketing research, internet platform operations, consumer research, competitive analysis, and content strategy.

INSIGHT AI is an ongoing independent project developed with AI-assisted programming. It explores how professional business research methodologies can be translated into reusable software systems.

本人为都柏林大学数字营销方向管理学硕士在读，具有互联网平台运营、消费者研究、竞品分析及内容策略相关经验。

主要研究方向为市场洞察、用户研究、商业分析、战略分析及AI商业应用。

INSIGHT AI 是本人持续开展的独立项目，采用AI辅助编程方式，探索如何将专业商业研究方法转化为可复用、可扩展的研究软件系统。

### Project Contributions · 项目贡献

- Business problem definition 商业问题定义
- Product positioning and design 产品定位与设计
- Research methodology development 研究方法设计
- AI workflow design AI工作流设计
- System architecture planning 系统架构规划
- AI-assisted software development AI辅助软件开发
- Functional testing and quality validation 功能测试及质量验证
- Continuous product iteration 产品持续迭代

GitHub: https://github.com/QinYili-Liz

---

## 14 | Project Status · 项目状态

**Current Development Version: V0.3**

This project is actively under development and is not yet a production-ready commercial platform.

当前项目处于持续开发阶段，尚未达到正式商业化生产环境的交付标准。

---

**INSIGHT AI**

*From Consumer Evidence to Business Strategy.*

