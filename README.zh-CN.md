<p align="center">
  <img src="./assets/readme/hero.svg" width="100%" alt="AgoraIQ - 面向计算社会科学的新一代实证智能体编译与双生世界因果反事实仿真平台">
</p>

<p align="center">
  <a href="https://github.com/alexxhchen-nu/AgoraIQ/actions/workflows/ci.yml"><img src="https://github.com/alexxhchen-nu/AgoraIQ/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
  <a href="https://www.python.org/"><img src="https://img.shields.io/badge/python-3.12%2B-7b2cbf.svg" alt="Python 3.12+"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-9d4edd.svg" alt="License MIT"></a>
  <a href="https://github.com/astral-sh/ruff"><img src="https://img.shields.io/badge/code%20style-ruff%20(80%20cols)-c77dff.svg" alt="Ruff 80-col Style"></a>
  <img src="https://img.shields.io/badge/version-v0.6.2-7b2cbf.svg" alt="AgoraIQ v0.6.2">
  <img src="https://img.shields.io/badge/IRB%20隐私合规-零泄露-0ea5e9.svg" alt="IRB Zero PII Leak">
  <a href="https://alexxhchen-nu.github.io/AgoraIQ/"><img src="https://img.shields.io/badge/demo-live-0ea5e9.svg" alt="在线演示"></a>
  <a href="https://colab.research.google.com/github/alexxhchen-nu/AgoraIQ/blob/main/notebooks/agoraiq_quickstart_colab_kaggle.ipynb"><img src="https://colab.research.google.com/assets/colab-badge.svg" alt="Open In Colab"></a>
  <a href="https://kaggle.com/kernels/welcome?src=https://github.com/alexxhchen-nu/AgoraIQ/blob/main/notebooks/agoraiq_quickstart_colab_kaggle.ipynb"><img src="https://kaggle.com/static/images/open-in-kaggle.svg" alt="Open In Kaggle"></a>
</p>

<p align="center">
  <a href="./README.md">English</a> · <b>简体中文</b>
</p>

> **AgoraIQ 是做什么的？** AgoraIQ 把真实访谈记录与公众问卷变成一座安全、可复现的政策飞行模拟器。它不让 AI 凭空捏造刻板人设，而是直接从原始文本中提取每位虚拟市民的真实立场与原话引证，让研究者亲自裁定标签分歧，并通过平行的基线与干预对照实验，在政策真正落地前预演它究竟会弥合分歧还是加剧极化。

> **无需安装，浏览器里直接试用：** [https://alexxhchen-nu.github.io/AgoraIQ/](https://alexxhchen-nu.github.io/AgoraIQ/)
> 用三场美国国会 AI 听证会的 233 段发言做了一遍分析（GovInfo 公开记录，发言人只显示角色），每个结论都能点回原话。语料与版权说明见
> [demo/corpus/NOTICE.md](./demo/corpus/NOTICE.md)。

## 🎬 52 秒工作流演示（无声 · 1080p）

https://github.com/user-attachments/assets/f1c63c37-02a8-461f-9238-d8299210a265

*（英文版演示视频见 [README.md](./README.md)。）*

---

## 🔭 双研究界面：统一气隙观测站（`explorer.html`）与五视图本地研究工作台（`agora serve`）

AgoraIQ `v0.6.1` 以零外部 CDN、零 Node 构建的方式，通过共享的设计令牌（`tokens.css`）、内置离线的 **Instrument Serif 与 Inter Tight** `.woff2` 双字体排版系统、工作台 **中英双语切换** 及纯原生 JS **SVG 可视化引擎（`charts.js`）** 统一两套交互式研究界面：

1. **界面 A — 气隙离线单文件观测站（`agoraiq_output/explorer.html`）**：完整内联 `tokens.css` 与 `charts.js`（保留浅色/深色主题切换）的单文件 HTML 复现产物，内置 4 个交互标签页：
   - **双生世界观测台**：支持悬停十字准星与提示框、播放/暂停与可拖动时间步滑块、冲击窗口阴影、动力学/干预徽章、双生世界对照协商卡片及 $\Delta\text{Frame Salience}$ 框架偏移条形图。
   - **话语信念网络与智能体检查器**：支持缩放/平移与节点/边筛选的交互式 SVG “行动者 $\leftrightarrow$ 框架”网络图，并可点击查看实证智能体参数。
   - **IRR 编码分歧裁定队列**：逐条审查双编码器分歧及原文字符级高亮证据，支持一键导出 JSON 裁定记录。
   - **消融与评估矩阵**：交互式 95% 置信区间误差棒图与拓扑 $\times$ 动力学热力图、F1/$\kappa$/$\alpha$ 评估指标卡片，以及客户端 CSV/SVG 导出。
2. **界面 B — 五视图本地研究工作台（`agora serve`）**：通过可选 `[web]` 扩展启动默认仅绑定本地回环（`127.0.0.1:8765`）的**纯深色黑曜石（Warm Obsidian Dark-Only）**期刊风格 FastAPI SPA：
   - **Studio & Runner**：顶部内置**语料源模板包货架**（支持 `OpenAlex`、`GovInfo`、公开直链与自定义 JSON，含 DNS 级 SSRF 防护、本机隔离 `~/.agoraiq/secrets.local.json` API Key 管理及只读 SHA-256 `source_manifest.json` 快照拉取）、语料预览、流水线运行器，以及 60/40 分栏的**运行溯源账本 + 选中运行检查器**（支持 `全部 / 子运行 / 含标记` 筛选、实时搜索、生效信号芯片、折叠导出菜单与按文档展开的人名样本）。
   - **双生世界观测台与实时反事实参数沙盒**：紧凑双层参数台直连 `/api/simulate/preview`，即时刷新基线与反事实极化轨迹、对照协商卡片及粘性 $\Delta\text{Frame Salience}$ 条形图。
   - **话语网络与智能体检查器**：支持缩放/平移的交互式 SVG 图谱，搭配粘性衬线智能体检查器（`2×2` 细线指标、关联边分组、原文引证）与语义化立场名册卡。
   - **端到端 IRR 裁定与不可变重仿真闭环**：分段筛选队列（`全部 / 仅看分歧 / 待裁定 / 已裁定`）、手稿式高亮语境、持久化 Coder A vs. Coder B 裁定（SQLite `adjudications` 表 + 同步 `adjudications.json`），支持一键 **“重新编译并重跑”** 创建带 `parent_run_id` 的不可变子运行。
   - **消融、评估与对比实验室**：内联评估与多种子消融控制栏、逐编码 F1 迷你进度条、交互式 95% CI 误差棒与热力图、多运行横向对比及多格式导出（`html`、`markdown`、`json`、`csv`）。

<p align="center">
  <img src="./assets/readme/observatory-proof.png" width="100%" alt="AgoraIQ v0.4.0 气隙双生世界观测台 - 统一暖纸编辑实验室风格、亮暗主题切换、交互式 SVG 极化轨迹与重编码框架偏移">
</p>

<p align="center">
  <img src="./assets/readme/workbench-proof.png" width="100%" alt="AgoraIQ v0.6.1 本地研究工作台 - 纯深色黑曜石五视图期刊级 FastAPI 界面、语料模板货架、溯源账本与中英双语切换">
</p>

---

## AgoraIQ 和 NeurIQ 有什么区别？

如果要向非技术背景的同事、评审专家或合作方介绍 AgoraIQ，最直接的区别是：

> **第一代 AI 工具（如 NeurIQ）** 像是在请 AI **“凭印象演一场即兴舞台剧”**；  
> **AgoraIQ（`v0.6.1`）** 则像是在建一座 **“有真凭实据、能反复做对照实验的社会科学实验室”**。

- **虚拟受访者从哪来？** 不允许 AI 靠一句话提示词凭空编人设（避免刻板印象），而是直接从真实访谈记录或问卷中提炼每个人的立场强弱、顽固程度与原话档案。
- **AI 打的标签靠不靠谱？** 不是黑盒单次打标，而是由两位独立“质检员”背靠背标注、精确锁定原文证据句并计算一致率；出现分歧时，研究者可在网页里对照高亮原文亲自拍板并一键重演。
- **政策/舆论推演怎么证明有效？** 不是跑一次随机对话看热闹，而是在完全相同条件下同时运行“平行宇宙对照实验”（对照组 vs. 干预组），并可在本地参数沙盒里拉动滑块实时观察极化变化。
- **敏感访谈隐私安全吗？** 绝不修改原始访谈文件。邮箱、电话、证件号、账号会自动打码进工作副本；对人名可先*预览*疑似命中，只有你主动开启时才会替换。整套分析与交互界面支持 **100% 断网离线运行**，满足高校 IRB 伦理与内网审查要求。

> **想亲手运行对标实验与压测？** 详见可直接复现的 6 大实验协议指南：[Benchmark Protocols & Canonical Use Cases](./docs/benchmarks-and-use-cases.md)。

### 这轮田野与隐私改动是为了什么（`v0.5.x`）

真实课题很少是“干净纯文本”。研究者手里往往是 **PDF、扫描件、脏导出表，以及仍含真实人名的访谈**。最近一轮 AgoraIQ 更新，就是为了让你能处理这些脏数据——**不改动原始文件**——并在 **Workbench 网页里直接看到隐私与质量状态**，而不只靠命令行。

**具体来说，你现在可以：**

1. **吃进更杂的文档** — 可选 PDF/DOCX；扫描件在文字层为空时可走本机 OCR，Workbench 会标明“用过 OCR”。
2. **对人名更谨慎** — 先*列出*疑似人名供审阅；只有你打开替换开关才会改写（默认关闭，因为误伤会让有用引文变糊）。
3. **人名打码后，引文证据仍可信** — 变成占位符后仍保留对照关系，并提醒在线编码不要把真名“编回去”。
4. **在浏览器里看 IRB / 隐私状态** — 运行后 Studio 显示 IRB 摄入摘要：**按文档展开**的人名样本、可下载候选清单做线下审阅，以及仅在预警 / 打码 / OCR / 人名 / 质量信号真正开启时才出现的 FLAGS 芯片。
5. **脏文本早报警** — 空文件、乱码、过短的 PDF 文字层等只做**警告**、不改原文，方便你在当真研究前发现问题。
6. **离线打分仍然站得住** — 这些改动后，我们重跑了内置离线编码基准，分数未变。若要用在线大模型再对拍一次，需你自备端点（可选）。

**给课题负责人 / 实验室的建议下一步**（在交接里回复数字即可）

| # | 下一步安排 |
| :---: | :--- |
| **1** | ~~已完成~~ — 开放政府人名预警评审：议程包保留*预警*、默认不开启人名*替换*（除非 IRB 私密语料并经样本审阅；[备忘](./docs/designs/2026-12-01-pick1-name-warn-review.md)）。 |
| **2** | ~~已完成~~ — 混合 PDF / OCR 冒烟（定位手册 [田野输入来源](./docs/fieldwork-input-sources.md) §2）。 |
| **3** | ~~已完成~~ — 在线 LLM 市政听证评估复测（`gemini-3.1-pro-preview`）：Macro/Micro F1 `1.0000`、$\kappa$ `1.0000`、原文保真度 `100.00%`（[基准结果](./docs/benchmark-results.md) §5.6）。 |
| **4** | ~~已完成~~ — 可定制语料源模板包、本机 BYO API Key 与安全只读快照拉取（[设计备忘](./docs/designs/2026-12-02-pick4-source-bundles.md)）及 `v0.6.0` 纯深色五视图期刊风格工作台。 |

维护者细节见：[Workbench UI 精修](./docs/designs/2026-12-01-workbench-ui-polish.md)、[post-OCR 主题计划](./docs/superpowers/plans/2026-11-30-agoraiq-post-ocr-next-themes.md)（A–D 已关闭）与 [HANDOVER.md](./HANDOVER.md) §1。

### 真实输入从哪来（开放站点、OpenAlex、GovInfo、网页读取器）

内置基准是 **JSONL 转写文本**，不是大批量 PDF。若要真实文件夹（选项 **2** 冒烟路径），可从这里入手：

| 类型 | 例子 | 作用 |
| :--- | :--- | :--- |
| **仓库内** | 内置 CC0 数据集；`tests/fixtures/minimal_*.pdf` | 立刻离线 / OCR 冒烟 |
| **开放政府** | [Regulations.gov](https://www.regulations.gov)、[GovInfo](https://www.govinfo.gov)、各市 Legistar / 市书记门户、[Data.gov](https://www.data.gov) | 听证/议程/公众意见 **PDF** 主来源 |
| **OpenAlex** | [openalex.org](https://openalex.org) | 开放**学术**目录（论文 / OA 链接）—适合背景文献，不能替代市政议程包 |
| **网页读取器** | Firecrawl、Jina Reader、TinyFish | 可选：通过第三方读取器抓取依赖 JavaScript 的页面（[见下文](#可选网页读取器自带-key)） |
| **GovInfo 听证会** | `agora hearings` | 检索并下载国会听证会文字记录，按发言切分，发言人只保留角色 |

完整说明（定位顺序 → 下载 → `--dir` → IRB 注意）：
[docs/fieldwork-input-sources.md](./docs/fieldwork-input-sources.md)
（§2 定位剧本）。设计备忘：
[docs/designs/2026-12-01-fieldwork-source-locators.md](./docs/designs/2026-12-01-fieldwork-source-locators.md)。

#### 可选网页读取器（自带 Key）

公开直链语料默认在本机抓取（`local`）。遇到需要 JavaScript 才能显示、或抓回来很杂乱的页面，可以给单个语料源选择第三方读取器：在工作台里用 **网页读取方式**，或在命令行：

```bash
agora fetch-url https://example.org/hearing --reader jina --workspace .
```

| 读取器 | Key 名称 | 没有 Key 时 |
| :--- | :--- | :--- |
| `local`（默认） | 无 | 留在本机 |
| `firecrawl` | `FIRECRAWL_API_KEY` | 可用，限额更紧；自托管不需要 |
| `jina` | `JINA_API_KEY` | 可用，限速更低 |
| `tinyfish` | `TINYFISH_API_KEY` | 在任何网络请求之前直接拒绝 |

- 非本地读取器会收到页面网址，并由你承担遵守其使用条款的责任。只会发送公开页面：内网或私有地址在联系任何服务商之前就会被拒绝。
- Key 保存在 `~/.agoraiq/secrets.local.json`（工作台：**保存本地 Key**）或环境变量中，只通过请求头发送。
- 想用 Firecrawl 又不让数据离开本机，可自行部署，并在本地配置里设置 `FIRECRAWL_BASE_URL`（例如 `http://localhost:3002`）。别人分享的模板包无法改变读取器的请求地址。
- `source_manifest.json` 会记录每个文件由哪个读取器、哪个服务商主机生成。设计文档：[docs/designs/2026-12-05-reader-providers.md](./docs/designs/2026-12-05-reader-providers.md)。

### 核心方法论：解决第一代 AI 工具无法克服的 CSS 瓶颈

第一代大语言模型封装工具与虚拟角色扮演框架普遍存在“凭一句话捏造人设”、“无从核验的标签漂移”以及“无法复现的黑箱运行”。**AgoraIQ `v0.6.1`** 以数学与严密质性方法为基石，打通田野实证语料与多智能体社会仿真的鸿沟：

| 第一代 AI 工具瓶颈 | AgoraIQ 实证解决方法论 | 产出科研物料 |
| :--- | :--- | :--- |
| **人设幻觉与刻板印象** | **实证锚定智能体编译器**：从质性编码直接编译初始观点 $x_i(0) \in [-1, 1]$、信念坚定度 $c_i \in [0.15, 0.85]$ 与开放阈值 $\epsilon_i = 0.65 - 0.35\vert x_i(0)\vert$，并提供实证 vs. 随机无锚定消融基线。 | `grounded_agents.json`, `ablation_results.json` |
| **标签漂移与不可信标注** | **双盲质性编码、评估基准与 IRR 裁定闭环**：支持默认编码簿、自定义 JSON（`--codebook`）及扎根理论归纳发现（`--inductive`），强制字符偏移校验，输出 Cohen's $\kappa$、Krippendorff's $\alpha$、Macro/Micro F1，并支持持久化裁定与不可变重仿真。 | `irr_report.json`, `adjudications.json`, `evaluation_report.json` |
| **单一动力学模型局限** | **4 种可插拔社会动力学与 4 种结构干预策略**：在 4 种网络拓扑上对比 `hegselmann_krause`、`deffuant_weisbuch`、`friedkin_johnsen`、`backfire_polarization` 与 `framing_shock`、`bridge_tie_injection`、`hub_inoculation`、`norm_broadcast`（并支持实时沙盒预览）。 | `simulation_results.json` |
| **微观话语—宏观结构脱节** | **结构化 CSV/JSONL 语料与二分信念网络**：支持逐行结构化语料及 3 套内置 CC0 实证基准语料（`municipal_ai_hearings`、`climate_grid_forum`、`civic_housing_survey`），构建行动者 $\leftrightarrow$ 框架网络。 | `discourse_graph.json`, `discourse_edges.csv` |
| **IRB 隐私合规与覆盖风险** | **气隙离线 IRB 隐私合规与不可变溯源**：非破坏性 SHA-256 PII 脱敏、Dry-Run 预览、防覆盖文件名（`_1`）、仅限本地回环的 Web 服务与支持 `parent_run_id` 不可变重仿真血缘的 SQLite 溯源账本。 | `sanitized_corpus.jsonl`, `~/.agoraiq/provenance.db` |

---

## 系统架构与五阶段科学流水线

<p align="center">
  <img src="./assets/readme/pipeline.svg" width="100%" alt="AgoraIQ 五阶段科学流水线 - 语料摄入脱敏、双盲质性编码、话语网络编译、双生世界仿真与复现包归档">
</p>

1. **结构化语料摄入与 PII 脱敏（`pii.py`, `datasets.py`）**：解析 `.txt`、`.md`、`.html`/`.htm`、可选 `.pdf`/`.docx`（extras `[docs]`；扫描件在文本层为空时可用 `[docs-ocr]` / Indra CPU OCR）、`.json` 及逐行结构化 `.csv`/`.jsonl` 语料（或内置 CC0 基准集）。HTML 噪声在 PII 脱敏前清洗；可用列名覆盖指定 CSV/JSONL 的文本/发言人/分组/ID 字段。可选 `--warn-names` 仅统计疑似人名跨度、不改写脱敏文本；另有独立可选 `--redact-names`（默认关闭）在邮箱/证件/电话/账号脱敏之后将疑似人名替换为 `[REDACTED_NAME]`（启发式误报可能影响 span 锚定——请先审阅样本）。记录含 `extract_method`（`pdf_text` / `pdf_ocr` / `docx` / `plain`）；Workbench 在使用 Indra OCR 时显示 **OCR FALLBACK** 徽章。原始田野文件只读，并记录 SHA-256 哈希。
2. **演绎/归纳双盲质性编码与评估（`codebook.py`, `evaluation.py`）**：使用默认、自定义或归纳生成的编码簿完成双通道字符级标注，并计算 Macro/Micro F1、Cohen's $\kappa$、Krippendorff's $\alpha$ 与原文保真度。
3. **话语信念网络与实证编译器（`discourse.py`, `models.py`）**：抽取二分背书与共现网络、计算中心性，并数学编译实证 `SocialAgentProfile` 群体。
4. **可插拔双生世界仿真与消融实验（`dynamics.py`, `simulator.py`, `ablation.py`, `deliberation.py`）**：运行多种社会动力学与多时间步结构干预、里程碑符号-大模型协商，以及多种子因子消融扫描。
5. **统一双 Web 界面与不可变溯源（`report_html.py`, `web/`, `tools.py`, `verifier.py`）**：在亮/暗色气隙 `explorer.html` 与五视图 FastAPI 本地工作台之间共享零构建 `tokens.css` 与 `charts.js`（支持实时反事实沙盒、持久化 IRR 裁定与不可变 `parent_run_id` 重仿真）。

---

## 安装指南

环境要求：**Python 3.12+**

```bash
git clone https://github.com/alexxhchen-nu/AgoraIQ.git
cd AgoraIQ

# 核心环境 + 开发测试依赖
pip install -e ".[dev]"

# 核心环境 + 开发测试 + 可选本地 FastAPI Web 工作台
pip install -e ".[dev,web]"

# 可选：PDF / DOCX 田野文档抽取（不进入默认安装）
pip install -e ".[docs]"

# 可选：扫描件 PDF OCR（Indra，CPU/ONNX；已包含 [docs] 依赖）
pip install -e ".[docs-ocr]"
# 气隙环境：首次下载模型后设置 INDRA_OCR_MODEL_DIR 指向本地缓存。
```

### 认证与模型端点（离线 / API Key / OAuth / 自定义端点）

AgoraIQ **默认 100% 确定性离线运行**，无需任何密钥。需要启用在线 LLM 编码或协商（`--live`）时，可任选以下方式（所有出站请求仍强制自动 PII 脱敏）：

- **方式 A — 自定义 OpenAI 兼容端点 / 本地 OAuth 代理（如 CPA、Ollama、LiteLLM Proxy）**：
  ```bash
  export AGORAIQ_API_BASE="http://127.0.0.1:8317/v1"
  export AGORAIQ_MODEL="openai/gemini-2.5-flash"       # 可选：指定模型名
  # 如端点需要 Bearer Token，可额外设置：
  export AGORAIQ_OAUTH_TOKEN="你的-oauth-或-bearer-token"
  ```
- **方式 B — Google 账号 OAuth 登录（Vertex AI ADC）**：
  ```bash
  gcloud auth application-default login
  export GOOGLE_APPLICATION_CREDENTIALS="$HOME/.config/gcloud/application_default_credentials.json"
  ```
- **方式 C — 标准厂商 API Key**：任选配置 `GEMINI_API_KEY`、`GOOGLE_API_KEY`、`OPENAI_API_KEY`、`ANTHROPIC_API_KEY`、`OPENROUTER_API_KEY`、`DEEPSEEK_API_KEY` 或 `LITELLM_API_KEY`。

---

## 快速上手（`agora` 命令行）

```bash
# 1. 一键运行五阶段端到端 CSS 沙盒演示（默认确定性离线）
agora demo --yes

# 2. 基于内置 CC0 实证语料与自定义动力学/干预策略运行完整研究
agora run "对比回火极化动力学下跨群体桥接干预的因果效应" \
  --dir ./housing_study \
  --dataset civic_housing_survey \
  --dynamics backfire_polarization \
  --intervention bridge_tie_injection \
  --duration-ticks 2 \
  --rewire-bridges 4 \
  --ticks 15 --seed 42 --yes --offline

# 3. 使用归纳编码发现或自定义 JSON 编码簿运行质性编码
agora code --dir ./my_fieldwork_corpus --inductive --offline
agora code --dir ./my_fieldwork_corpus --codebook ./my_codebook.json --offline
#    可选：映射非标准 CSV/JSONL 列名（run/demo/eval/ablate 同样支持）
agora code --dir ./regs_dot_gov_export --offline \
  --text-column comment --speaker-column author \
  --group-column cohort --id-column uid
#    可选 IRB 启发式：统计并抽样疑似人名跨度（仅警告、不改写）；
#    同时写出 agoraiq_output/irb_name_candidates.jsonl 供离线人工审阅
agora code --dir ./my_fieldwork_corpus --warn-names --offline
# 可选人名改写（独立开关；请先评估误报风险）：
# agora code --dir ./my_fieldwork_corpus --warn-names --redact-names --offline

# 4. 独立运行指定动力学与干预策略的双生世界仿真
agora simulate --dir ./my_fieldwork_corpus \
  --topology watts_strogatz \
  --dynamics deffuant_weisbuch \
  --intervention hub_inoculation \
  --ticks 20 --seed 42

# 5. 运行质性编码质量评估（F1、Cohen's kappa、Krippendorff's alpha、原文保真度）
agora eval --dataset municipal_ai_hearings --dir ./eval_out --offline

# 6. 运行多种子及实证/非实证对照的因子消融实验
agora ablate --dataset climate_grid_forum --dir ./ablation_out \
  --seeds 42,43,44 \
  --topologies echo_chamber,watts_strogatz \
  --dynamics hegselmann_krause,deffuant_weisbuch \
  --interventions framing_shock,bridge_tie_injection \
  --ticks 15

# 7. 独立导出或重新生成四标签页气隙 HTML 观测台
agora report --dir ./housing_study

# 8. 启动本地交互式 Web 工作台（默认严格限制 localhost，如需远程绑定须显式传入 --allow-remote）
agora serve --host 127.0.0.1 --port 8765 --dir .

# 9. 交互式研究向导与 SQLite 溯源执行账本
agora wizard
agora history --limit 10
# 10. 从 GovInfo 拉取公开的国会听证会（需要 GOVINFO_API_KEY）
agora hearings --query "artificial intelligence" --count 3 --out ./hearings

# 11. 生成免安装演示页（内置示例，或用你拉取的听证会）
agora demo-site --out ./site
agora demo-site --corpus ./hearings/hearings.jsonl --out ./site

# 12. 抓取单个公开网页快照，可选第三方网页读取器
agora fetch-url https://example.org/hearing --reader local --workspace .
```

---

## 标准科研复现包目录结构（`<target_dir>/agoraiq_output/`）

- **`explorer.html`**：内联共享 `tokens.css` 与 `charts.js` 的四标签页气隙单文件观测台（亮/暗色主题切换、交互式极化轨迹、缩放/平移话语网络、IRR 裁定队列、95% CI 消融与评估可视化）。
- **`sanitized_corpus.jsonl`**：带原始文件 SHA-256 哈希的非破坏性脱敏语料记录（支持扁平与结构化逐行格式）。
- **`qualitative_annotations.jsonl`**：双编码器精确字符偏移标注列表。
- **`irr_report.json`**：总体与各框架的 Cohen's $\kappa$、一致率与裁定队列。
- **`adjudications.json`**：与 SQLite `adjudications` 表同步的 Coder A vs. Coder B IRR 裁定记录，支撑不可变重仿真。
- **`discourse_graph.json` & `discourse_edges.csv`**：二分话语网络、共现关系与度中心性数据。
- **`grounded_agents.json`**：实证编译生成的 `SocialAgentProfile` 群体参数文件。
- **`simulation_results.json`**：双生世界逐帧观点向量、动力学/干预元数据与里程碑协商流。
- **`evaluation_report.json`**：Macro/Micro F1、Cohen's $\kappa$、Krippendorff's $\alpha$、立场 MAE、原文保真度与 LLM 遥测。
- **`ablation_results.json`**：多种子实证 vs. 非实证因子消融汇总（均值、标准差与 95% 置信区间）。
- **`replication_report.md`**：符合学术标准的 Markdown 方法与实证附录报告。

---

## 测试与质量验证

`main`（2026-12-06）已通过完整验证：**599 项测试通过、7 项按需跳过**，覆盖单元测试、集成测试与端到端 Tiers 1–5，其中包括无头 Chromium 多视口（`1440×900` 与 `390×844`）审计：0 控制台错误、0 未捕获异常、0 横向溢出、0 外部网络请求；`src/agoraiq` 语句覆盖率 `92.36%`（CI 单元与集成测试步骤）；`ruff check src tests` 0 警告（严格 80 列）；`node --check` 零语法错误。GitHub CI 在每次推送时运行这套门禁，Colab 上同样通过（`390×844` 溢出检查在 2026-12-02 至 2026-12-05 修复前一直未通过）。

想跑完整测试、刷新 GovInfo 语料或实测网页读取器，又不占用自己的电脑，可打开 [重任务 Colab 笔记本](https://colab.research.google.com/github/alexxhchen-nu/AgoraIQ/blob/main/notebooks/agoraiq_heavy_jobs_colab.ipynb)；Key 放在 Colab Secrets 里。

```bash
# 运行完整单元、集成与端到端测试套件及覆盖率门禁（>=90%）
CI=true python -m pytest --cov=src/agoraiq --cov-report=term-missing --cov-fail-under=90

# 运行代码规范检查（严格 80 列限制）与 JS 语法校验
ruff check src tests
node --check src/agoraiq/web/static/charts.js && node --check src/agoraiq/web/static/app.js
```

---

## 开源协议

本项目采用 [MIT 许可证](LICENSE)。
