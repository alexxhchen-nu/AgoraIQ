<p align="center">
  <img src="./assets/readme/hero.svg" width="100%" alt="AgoraIQ - 面向计算社会科学的新一代实证智能体编译与双生世界因果反事实仿真平台">
</p>

<p align="center">
  <a href="https://www.python.org/"><img src="https://img.shields.io/badge/python-3.12%2B-7b2cbf.svg" alt="Python 3.12+"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-9d4edd.svg" alt="License MIT"></a>
  <a href="https://github.com/astral-sh/ruff"><img src="https://img.shields.io/badge/code%20style-ruff%20(80%20cols)-c77dff.svg" alt="Ruff 80-col Style"></a>
  <img src="https://img.shields.io/badge/测试覆盖率-97%25-10b981.svg" alt="Test Coverage 97%">
  <img src="https://img.shields.io/badge/IRB%20隐私合规-零泄露-0ea5e9.svg" alt="IRB Zero PII Leak">
</p>

<p align="center">
  <a href="./README.md">English</a> · <b>简体中文</b>
</p>

---

## 🔭 双生世界交互式观测站（`explorer.html`）

AgoraIQ 为每次实证研究自动生成单文件、零外部网络依赖的 HTML 交互式观测台。在任意浏览器中打开 `agoraiq_output/explorer.html`，即可全景交互探索多智能体观点演化轨迹、里程碑因果干预冲击、双生世界对齐的符号-大模型协商论述，以及字符级田野质性证据溯源。

<p align="center">
  <img src="./assets/readme/observatory-proof.png" width="100%" alt="AgoraIQ 双生世界观测台界面 - 交互式有界信任动力学轨迹、协商论述流与字符级田野证据溯源">
</p>

> **观测台核心交互功能：**
> - **动态 SVG 极化轨迹图**：实时追踪信念加权 Hegselmann-Krause 动力学下的观点极化聚类，支持交互式里程碑时间步切换（$t=0$ 初始分歧点、$t=5$ 反事实干预冲击、$t=15$ 最终稳态）。
> - **话语框架显著度净偏移（$\Delta\text{Frame Salience}$）**：直观展示基线世界与反事实世界在干预后质性框架显著度的净增减柱状对比。
> - **双生世界对照协商卡片**：同屏对比同一时间步下未干预基线智能体与反事实干预智能体的论述演化与观点漂移。
> - **字符级证据高亮溯源**：点击任意智能体协商卡片，右侧质性文档即刻平滑滚动并高亮该智能体记忆中引用的逐字田野证据（包含字符偏移量校验与来源定位）。

---

## 核心使命：解决第一代 AI 认知工具无法克服的五大 CSS 方法论瓶颈

第一代大语言模型封装工具与虚拟角色扮演框架普遍存在“凭一句话捏造虚假人设”、“无从核验的标签漂移”以及“无法复现的黑箱运行”。**AgoraIQ** 以数学与严密质性方法为基石，真正打通田野实证语料与多智能体社会仿真的鸿沟：

| 第一代 AI 工具瓶颈 | AgoraIQ 实证解决方法论 | 产出科研物料 |
| :--- | :--- | :--- |
| **人设幻觉与刻板印象** | **实证锚定智能体编译器**：从质性编码结果直接数学编译初始观点 $x_i(0) \in [-1, 1]$、信念坚定度 $c_i \in [0.15, 0.85]$ 与开放阈值 $\epsilon_i = 0.65 - 0.35\vert x_i(0)\vert$，严格锚定逐字引语记忆。 | `grounded_agents.json` |
| **标签漂移与不可信标注** | **双盲字符级质性编码与 Cohen's $\kappa$**：强制校验严格字符偏移量（`0 <= start_char < end_char`）与原文子串一致性；独立双通道自动计算宏观与分框架的 **Cohen's $\kappa$** 及一致率，标记分歧供裁定。 | `irr_report.json`, `qualitative_annotations.jsonl` |
| **微观话语—宏观结构脱节** | **二分信念网络与四种经典社会拓扑**：抽取“行动者—框架”背书网络与“框架—框架”共现网络并计算度中心性；将智能体嵌入 `echo_chamber`（回音室）、`watts_strogatz`（小世界）、`barabasi_albert`（无标度）或 `complete`（全连通）网络。 | `discourse_graph.json`, `discourse_edges.csv` |
| **缺乏因果与反事实识别** | **固定随机种子的双生世界反事实实验室**：在完全一致的伪随机种子（`--seed 42`）下，并行演化基线世界与反事实世界（指定时间步 $t_k$ 注入跨界协商干预），量化因果极化差 $\Delta\text{Polarization}$。 | `simulation_results.json` |
| **脱离证据的虚假辩论** | **里程碑符号-大模型协商与反事实重编码**：智能体在里程碑节点基于信念有界空间与记忆原话展开论辩；仿真后质性重编码器自动测量因果框架显著度净变化 $\Delta\text{Frame Salience}$。 | `explorer.html`, `replication_report.md` |
| **IRB 伦理合规与覆盖风险** | **气隙离线 IRB 隐私合规与三级安全护栏**：非破坏性 PII 脱敏（保留 SHA-256 原始哈希，绝不原地改动原件）、Dry-Run 预览、防覆盖文件名保护（`_1`）与 SQLite 溯源审计。 | `sanitized_corpus.jsonl`, `~/.agoraiq/provenance.db` |

---

## 系统架构与五阶段科学流水线

<p align="center">
  <img src="./assets/readme/pipeline.svg" width="100%" alt="AgoraIQ 五阶段科学流水线 - 语料摄入脱敏、双盲质性编码、话语网络编译、双生世界仿真与复现包归档">
</p>

1. **语料摄入与 PII 隐私脱敏（`pii.py`）**：对姓名、邮箱、电话、身份证号等进行非破坏性脱敏，保留原始文件 SHA-256 哈希与字符精确索引。
2. **双盲质性编码与信度检验（`codebook.py`）**：`coder_a` 与 `coder_b` 独立双通道标注，自动计算 **Cohen's $\kappa$** 信度报告并输出待裁定分歧列表。
3. **话语信念网络与实证编译器（`discourse.py`, `models.py`）**：抽取二分背书网络与框架共现网络，计算度中心性并数学编译群体智能体参数（$x_i, c_i, \epsilon_i$）。
4. **双生世界反事实仿真（`simulator.py`, `deliberation.py`）**：在 4 种社会拓扑中运行有界信任动力学，生成里程碑对话并自动完成仿真后质性重编码。
5. **科研复现包与交互观测台（`tools.py`, `verifier.py`, `report_html.py`）**：导出达到论文投稿标准的 Markdown 报告与单文件 HTML 观测台，经落盘校验与 SQLite 记录。

---

## 安装指南

环境要求：**Python 3.12+**

```bash
git clone https://github.com/alexxhchen-nu/AgoraIQ.git
cd AgoraIQ
pip install -e ".[dev]"
```

---

## 快速上手（`agora` 命令行）

AgoraIQ 提供功能完备、带有富文本进度展示的命令行终端：

```bash
# 1. 一键运行五阶段端到端 CSS 沙盒演示（自动生成 5 份典型田野案例并产出完整复现包）
agora demo --yes

# 2. 对自定义访谈语料目录执行自然语言研究指令
agora run "分析人工智能治理与劳动保障访谈中的制度信任与经济焦虑框架" \
  --dir ./my_fieldwork_corpus \
  --topology echo_chamber \
  --seed 42 \
  --yes

# 3. 独立导出或重新生成双生世界 HTML 交互式观测台
agora report --dir ./agoraiq_output

# 4. 仅运行双盲质性编码与 Cohen's kappa 编码员间信度报告
agora code --dir ./my_fieldwork_corpus --offline

# 5. 在指定网络拓扑上运行双生世界多智能体仿真
agora simulate --dir ./my_fieldwork_corpus --topology watts_strogatz --ticks 20 --seed 42

# 6. 启动交互式研究向导菜单
agora wizard

# 7. 查看可审计的 SQLite 溯源执行账本
agora history --limit 10
```

---

## 标准科研复现包目录结构（`<target_dir>/agoraiq_output/`）

- **`explorer.html`**：交互式单文件双生世界观测台（含 SVG 极化曲线、协商论述流与字符级质性证据高亮）。
- **`sanitized_corpus.jsonl`**：带原始文件 SHA-256 哈希的非破坏性脱敏语料记录。
- **`qualitative_annotations.jsonl`**：双编码器精确字符偏移标注列表。
- **`irr_report.json`**：总体与各框架的 Cohen's $\kappa$、一致率与裁定队列。
- **`discourse_graph.json` & `discourse_edges.csv`**：二分话语网络、共现关系与度中心性数据。
- **`grounded_agents.json`**：实证编译生成的 `SocialAgentProfile` 群体参数文件。
- **`simulation_results.json`**：双生世界逐帧观点向量、极化指标与里程碑协商流。
- **`replication_report.md`**：符合学术标准的 Markdown 方法与实证附录报告。

---

## 测试与质量验证

```bash
# 运行完整测试套件与覆盖率统计（目标 >=90%）
CI=true pytest --cov=src/agoraiq --cov-report=term-missing

# 运行代码规范检查（严格 80 列限制）
ruff check src tests
```

---

## 开源协议

本项目采用 [MIT 许可证](LICENSE)。
