# INSIGHT AI

### AI 商业分析与用户研究工作台

让没有编程基础的用户也能开展数据分析、市场研究与消费者洞察。

从原始数据、问卷答卷、消费者评论和访谈录音，到统计分析、商业洞察与专业报告。

![License](https://img.shields.io/badge/License-MIT-blue)
![Version](https://img.shields.io/badge/Version-V1.3.2-green)
![Platform](https://img.shields.io/badge/Platform-Windows-blue)
![Privacy](https://img.shields.io/badge/Data-Local%20First-teal)

**[下载最新正式版本](https://github.com/QinYili-Liz/INSIGHT-AI/releases/latest)** · [快速使用指南](docs/quick_start_cn.md) · [English](README_EN.md)

## INSIGHT AI 能为你做什么？

| 你的任务 | INSIGHT AI 提供的能力 |
| --- | --- |
| 处理杂乱的原始数据 | 数据质量审计、智能清洗、多表关联、异常检查及 Excel 底稿 |
| 开展定量研究 | AI 问卷设计、答卷统计、交叉分析、满意度、购买意愿及 IPA 分析 |
| 开展定性研究 | 访谈提纲设计、现场录音、可选本地语音转写、PDF OCR、需求与痛点分析 |
| 分析零售经营数据 | 销售趋势、商品表现、市场分布、RFM 客户分群、历史复购分析 |
| 制作专业研究成果 | Excel 统计底稿、Word 研究执行材料、HTML 可视化报告及 JSON 结构化成果 |

## 核心价值

- **降低专业门槛**：使用现有分析功能无需自行编写 Python 或统计代码。
- **提高工作效率**：将研究设计、数据处理、统计分析与成果交付整合在同一工作台。
- **强化分析可靠性**：采用确定性程序计算统计结果，保留原始数据、处理记录与研究证据。
- **保护数据自主权**：基础计算在本地执行，云端 AI 功能需要用户主动授权。

## 体验真实案例

项目内置公开历史零售交易数据的分析案例，展示经营表现、销售趋势、客户行为与市场分布。

[查看零售交易可视化报告示例](docs/retail_demo.html)

[智能数据清洗操作指南](docs/smart_cleaning_cn.md)

## 产品发展方向

INSIGHT AI 正在向通用商业数据分析 Agent 演进，重点研发：

- 自动构建商业分析框架
- 通用多维数据统计与分析
- 自动化计算与独立结果复核
- 智能数据可视化
- 商业洞察及专业报告生成

上述发展方向为后续开发计划，并非当前版本已经实现的功能。

---

当前社区版免费开源，基础数据处理和分析功能无需 AI API Key。可选 AI 研究功能需自行配置模型 API，模型服务可能产生费用。

## Windows 安装
1. 安装 [Python 3.13](https://www.python.org/downloads/)，解压本 ZIP 到一个全新目录。
2. 双击 `setup_windows.bat`，确认 Y 后安装固定版本依赖、运行离线检查及隔离 UI 测试。首次安装需联网下载软件包，但不会请求模型。
3. 双击 `start_insight.bat` 启动；默认仅绑定本机 127.0.0.1，并关闭 Streamlit 使用统计。以终端显示的 URL 为准。
   若 Windows 智能应用控制拦截下载的批处理文件，不要关闭安全防护。先核对发行附件 SHA-256（如 `certutil -hashfile "文件名.zip" SHA256`）、扫描并检查来源。确认来源可信且未被进一步拦截时，可在解压目录地址栏输入 cmd 并回车，使用以下手动方式安装：
   ```cmd
   python -c "import sys; assert sys.version_info[:2]==(3,13)"
   python -m venv .venv
   .venv\Scripts\python.exe tools\verify_release.py
   .venv\Scripts\python.exe -m pip install -r requirements.txt
   .venv\Scripts\python.exe -m pip check
   .venv\Scripts\python.exe -m unittest -v test_v090 test_v093 test_v095 test_v096 test_v100 test_v110 test_v120 test_v121 test_v122 test_v123 test_v130 test_v131 test_v132
   .venv\Scripts\python.exe smoke_ui.py
   .venv\Scripts\python.exe -m streamlit run insight_app.py --server.address=127.0.0.1 --browser.gatherUsageStats=false --theme.base=light --theme.primaryColor="#167c80"
   ```
这是源码分发，不是免安装 EXE。默认使用 Python 3.13；不要覆盖现有私人项目。核对 ZIP 发布方及外部公布的 SHA-256，内部 MANIFEST 校验只用于发现文件损坏或改动。

可选录音转写与 PDF OCR：基础安装后停止系统，双击 `setup_media_windows.bat` 选择功能并确认安装，完成后重启。无需手工填写默认模型目录，详见 [配置说明](docs/local_media.md)。

## 5 分钟体验
- 工作台 → 打开完整公开案例。首页展示已计算的历史交易指标与趋势；不是实时数据。
- 查看正向交易额、订单、已识别客户、历史复购比例、趋势、市场和 RFM 分组。
- 导出 HTML / Excel / JSON；HTML 可离线打开，展开所需附录后使用浏览器打印 PDF。
- 展开首页「首次使用」，下载明确标注为模拟数据的问卷 CSV，上传练习。定量研究支持数据导入与 Python 统计；数据质量与清洗独立可用。
- 专业研究工作室默认为仅本地。若需要生成研究设计或解释，选择 DeepSeek 或阿里百炼中国内地，输入自己的 API Key，确认脱敏及发送权限后提交。未配置时不会调用模型。
- Dify 独立工作流选项需要兼容的已发布接口；高级兼容页需要另行配置自己的旧版接口与数据字段。新用户无需配置这些功能；不包含任何私人 Dify 工作流、密钥或历史数据。

## V1.2 文件导入与执行
- 定性与设计模式：支持最多 10 个 CSV、XLSX、JSON、TXT、DOCX、含可提取文字 PDF；每个 8 MiB、合计 24 MiB，Office ZIP 解压 32 MiB 上限，最多 20,000 片段（不是人数）。Excel 当前活动工作表、JSON 对象列表、CSV 首行表头需有有效且唯一的列名。识别常用评论列，用户可调整；不推断所有字段含义。
- Word 取正文段落（含表格内段落），不处理图片、批注、页眉页脚；PDF 最多 100 页，每页需有可提取文字，普通导入不支持 OCR、表格重建；扫描件可先走可选本地 OCR。文件预览与原文索引在本机。空白排除，文件内重复文本计数但保留；片段内统一空白，索引保存原文与文件哈希、位置。提交前下载索引，报告历史只保存提交文本。
- 定量模式请在本地定量/零售模块先计算，再转入结果或上传单个已计算 TXT 摘要；不将原始表格交给模型计算。数据清洗后的评论可准备给专业研究工作室。
- 每次资料上限 20,000 字符，超长阻止提交、不截断、不自动抽样；定性模式超限可本地无损分批（每批选择、独立授权）。完整输入及具体引擎变化后需重新确认授权。导入不是自动脱敏或事实核验。
- 私人使用：保留独立私人项目。兼容旧 Dify 使用该私人目录内的 .streamlit/secrets.toml 和 data/dify_api_schema.json；独立研究 Dify 使用本机独立研究配置（不同工作流）：Windows 的 %LOCALAPPDATA%/INSIGHT_AI/research_studio.json，字段 api_key 为自己已发布且接口兼容的工作流 API Key；不要将此文件复制进公开项目。不得将私人目录上传或覆盖公共发行包，密钥及历史应独立备份。
- 研究执行与现场访谈：离线导入已有研究 JSON / INSIGHT AI Excel，生成 Word、HTML 预览、Excel 录入模板、通用文本草稿。现场录音后可选本机转写；扫描 PDF 可选 OCR。详见 [可选媒体配置](docs/local_media.md)。不自动跨批归并，不支持问卷自动发布、实时字幕或说话人分离。

## 报告阅读与核验
- Excel 首张为决策摘要，后续为研究底稿；HTML 展示发现、待验证策略、限制和详细附录，JSON 保留原始模型输出。
- 定性证据检查会提示正文提到却未列入的已知原文编号、无法解析的引用等；编号可解析不代表语义正确。历史报告重新导出不调用模型，不自动重写原结论。

## 数据与准确性
内置案例为公开数据的**已计算汇总**，不是实时交易或 POP MART 数据。Chen, D. (2015). Online Retail [Dataset]. UCI Machine Learning Repository. https://doi.org/10.24432/C5BW33 ，CC BY 4.0。
分析进行了去重、交易过滤、订单汇总、客户和 RFM 归类等转换；不附原始明细和个人编号。原始数据及许可见 THIRD_PARTY_DATA.md。
正向交易金额不是净营收；历史观察期内复购比例不等于未来留存。模型结构校验不代表独立实证或业务因果验证。

## 安全与费用
- API 密钥由使用者提供，直连密钥不写入项目文件；不要在截图、报告或源码中泄露。
- 仅在本机操作；默认绑定 127.0.0.1。不得将此版本直接作为多人互联网服务部署。
- 保存的数据与统计结果在本机，仍可能含敏感资料。上传模型前需脱敏并取得授权；用户选择的服务商可接收研究输入。
- 不自动重试付费模型请求；任务不明确时检查账单与任务页。离线功能不调用模型。
- 不跨页面保留所有未保存表单，请先保存需要保留的结果。

## 离线测试
` .venv\Scripts\python.exe -m unittest -v test_v090 test_v093 test_v095 test_v096 test_v100 test_v110 test_v120 test_v121 test_v122 test_v123 test_v130 test_v131 test_v132 `
包含模拟边界用例及公开汇总核查，不调用模型。测试不含作者真实研究历史。

## 许可与发布
原始项目代码及原创说明采用 MIT（见 LICENSE）；公共案例汇总及其衍生示例报告适用 CC BY 4.0（见 THIRD_PARTY_DATA.md）；第三方依赖各自保留许可。当前不含付费专业版或自动更新功能；升级前备份本地资料及历史报告，阅读版本说明。
