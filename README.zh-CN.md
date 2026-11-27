# 🏛️ AgoraIQ（中文文档）

[![Python 3.12+](https://img.shields.io/badge/python-3.12%2B-7b2cbf.svg)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-9d4edd.svg)](LICENSE)
[![Code Style: Ruff](https://img.shields.io/badge/code%20style-ruff%20(80%20cols)-c77dff.svg)](https://github.com/astral-sh/ruff)

[English](README.md) | **简体中文**

**AgoraIQ**（*Agora* 古希腊公共议事广场 + *IQ*）是面向**计算社会科学（Computational Social Science, CSS）**的新一代实证与多智能体社会仿真平台。它将**非破坏性 IRB 隐私脱敏**、**精确字符级证据锚定的双盲质性编码（含 Cohen's $\kappa$ 编码员间信度）**、**话语信念网络抽取**、**实证校准智能体编译器**以及**固定随机种子的“双生世界”反事实社会仿真**统一在三级安全护栏内核之下。

---

## 核心使命：解决第一代 AI 认知工具无法克服的五大 CSS 方法论瓶颈

1. **消除人设幻觉与刻板印象（实证锚定智能体编译器 `Corpus -> Agent`）**：拒绝凭一句话提示词捏造虚拟人设。AgoraIQ 直接从编码后的田野访谈语料中数学编译每一个 `SocialAgentProfile`：初始观点 $x_i(0) \in [-1, 1]$、信念坚定度 $c_i \in [0.15, 0.85]$、有界信任开放阈值 $\epsilon_i = 0.65 - 0.35|x_i(0)|$，以及逐字原文引语记忆库。
2. **审计级双通道质性编码与信度检验（`Cohen's kappa`）**：每条质性标注强制校验精确字符偏移量（`0 <= start_char < end_char`）与原文子串一致性。独立双编码器（`coder_a` 与 `coder_b`）自动计算总体与分维度的 **Cohen's $\kappa$** 及**一致率（Percent Agreement）**，并自动标记分歧条目供研究者裁定。
3. **打通“微观话语—宏观结构”链路（话语网络 + 四种经典社会拓扑）**：自动构建“行动者/文档 $\leftrightarrow$ 话语框架”背书网络与框架共现网络（计算节点度中心性），并将实证智能体嵌入四种经典社会网络拓扑：`echo_chamber`（回音室极化网络）、`watts_strogatz`（小世界网络）、`barabasi_albert`（无标度网络）与 `complete`（全连接网络）。
4. **因果与反事实识别（固定随机种子的双生世界反事实实验室）**：在同一伪随机种子（如 `--seed 42`）下并行演化**基线世界（Baseline World）**与**反事实干预世界（Counterfactual World，在指定时间步 $t_k$ 注入跨群体协商规范或框架冲击）**，基于信念加权的 Hegselmann-Krause / DeGroot 有界信任动力学精确度量极化指数变化量 $\Delta\text{Polarization}$ 与均值偏移 $\Delta\text{Mean Opinion}$。
5. **IRB 伦理隐私合规、三级安全护栏与离线比特级可复现**：
   - **非破坏性 PII 隐私脱敏（`pii.py`）**：自动识别并脱敏邮箱、电话、身份证/社保号及社交账号，输出带原始文件 SHA-256 校验值的净本，**绝不原地修改或覆盖原始田野语料**。
   - **零配置离线确定性引擎 + LiteLLM 在线无缝升级**：无需任何 API Key 即可 100% 离线确定性运行（任意 `--seed` 实现比特级复现）；配置 `GEMINI_API_KEY`、`OPENAI_API_KEY` 或 `ANTHROPIC_API_KEY` 时可通过 `litellm` 自动启用在线大模型。
   - **三级风险护栏与磁盘独立校验（`[✓] Verified`）**：支持 `READ_ONLY`、`WRITE_SAFE`（Dry-Run 预览面板 + `_1` 防冲突文件名保护）与 `DESTRUCTIVE`（即使传入 `--yes` 仍强制人工确认），每步执行后经 `verify_step_execution` 独立落盘核验并写入 `~/.agoraiq/provenance.db`（SQLite 溯源账本）。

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

```bash
# 1. 一键运行五阶段完整 CSS 沙盒演示（自动生成 5 份社会科学田野语料并输出复现包）
agora demo --yes

# 2. 对自定义语料目录运行端到端研究工作流
agora run "分析人工智能治理与劳动保障访谈中的制度信任与经济焦虑" \
  --dir ./my_fieldwork_corpus \
  --topology echo_chamber \
  --seed 42 \
  --yes

# 3. 仅运行隐私脱敏 + 双盲质性编码与 Cohen's kappa 信度报告
agora code --dir ./my_fieldwork_corpus --offline

# 4. 在指定社会网络拓扑上运行双生世界反事实仿真
agora simulate --dir ./my_fieldwork_corpus --topology watts_strogatz --ticks 20 --seed 42

# 5. 启动交互式研究向导菜单 / 查看 SQLite 溯源历史
agora wizard
agora history --limit 10
```

---

## 标准可复现研究产物（`<target_dir>/agoraiq_output/`）

- `sanitized_corpus.jsonl` — 脱敏语料记录与原始文件 SHA-256 哈希
- `qualitative_annotations.jsonl` — 带精确起止字符偏移量的双编码器质性标注
- `irr_report.json` — 总体与分维度 Cohen's $\kappa$、一致率及待裁定列表
- `discourse_graph.json` & `discourse_edges.csv` — 话语信念网络节点、中心性与边列表
- `grounded_agents.json` — 实证编译生成的 `SocialAgentProfile` 群体参数
- `simulation_results.json` — 基线世界与反事实世界的逐帧极化与观点演化轨迹
- `replication_report.md` — 可直接作为论文方法与附录的 Markdown 复现报告

---

## 测试与代码规范检查

```bash
CI=true pytest --cov=src/agoraiq
ruff check src tests
```

## 开源协议

MIT License.
