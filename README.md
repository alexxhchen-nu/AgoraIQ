<p align="center">
  <img src="./assets/readme/hero.svg" width="100%" alt="AgoraIQ - Spec-Driven Computational Social Science Platform with Empirical Agent Compilation and Causal Twin-World Counterfactuals">
</p>

<p align="center">
  <a href="https://github.com/alexxhchen-nu/AgoraIQ/actions/workflows/ci.yml"><img src="https://github.com/alexxhchen-nu/AgoraIQ/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
  <a href="https://www.python.org/"><img src="https://img.shields.io/badge/python-3.12%2B-7b2cbf.svg" alt="Python 3.12+"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-9d4edd.svg" alt="License MIT"></a>
  <a href="https://github.com/astral-sh/ruff"><img src="https://img.shields.io/badge/code%20style-ruff%20(80%20cols)-c77dff.svg" alt="Ruff 80-col Style"></a>
  <img src="https://img.shields.io/badge/version-v0.6.1-7b2cbf.svg" alt="AgoraIQ v0.6.1">
  <img src="https://img.shields.io/badge/IRB%20Privacy-zero%20PII%20leak-0ea5e9.svg" alt="IRB Zero PII Leak">
  <a href="https://alexxhchen-nu.github.io/AgoraIQ/"><img src="https://img.shields.io/badge/demo-live-0ea5e9.svg" alt="Live demo"></a>
  <a href="https://colab.research.google.com/github/alexxhchen-nu/AgoraIQ/blob/main/notebooks/agoraiq_quickstart_colab_kaggle.ipynb"><img src="https://colab.research.google.com/assets/colab-badge.svg" alt="Open In Colab"></a>
  <a href="https://kaggle.com/kernels/welcome?src=https://github.com/alexxhchen-nu/AgoraIQ/blob/main/notebooks/agoraiq_quickstart_colab_kaggle.ipynb"><img src="https://kaggle.com/static/images/open-in-kaggle.svg" alt="Open In Kaggle"></a>
</p>

<p align="center">
  <b>English</b> · <a href="./README.zh-CN.md">简体中文</a>
</p>

> **What does AgoraIQ do?** AgoraIQ turns real interviews and public surveys into a safe, repeatable policy flight simulator. Instead of letting AI invent stereotypical personas from scratch, it extracts each virtual citizen's real stance and exact quotes from primary transcripts, lets humans resolve any labeling disagreements, and runs side-by-side baseline vs. intervention experiments to show whether a policy reduces or worsens polarization before you roll it out in the real world.

> **Try it in your browser, no install:** [https://alexxhchen-nu.github.io/AgoraIQ/](https://alexxhchen-nu.github.io/AgoraIQ/) runs the
> analysis on 233 speaker turns from three U.S. congressional hearings on
> AI (public record from GovInfo; speakers shown by role). Every finding
> links back to the exact quote. Corpus and rights notes:
> [demo/corpus/NOTICE.md](./demo/corpus/NOTICE.md).

## 🎬 52-Second Workflow Walkthrough (Silent · 1080p)

https://github.com/user-attachments/assets/f63f29cd-0eef-4adc-adc5-29dd718699e5

*(Looking for the Simplified Chinese walkthrough? See [README.zh-CN.md](./README.zh-CN.md).)*

---

## 🔭 Dual Research Surfaces: Unified Air-Gapped Observatory (`explorer.html`) & 5-View Local Workbench (`agora serve`)

AgoraIQ `v0.6.1` unifies both zero-CDN, zero-Node-build research surfaces under shared design tokens (`tokens.css`), self-hosted offline **Instrument Serif & Inter Tight** `.woff2` typography, an **EN / 简体中文 bilingual switch** in the workbench, and a shared pure-vanilla-JS **SVG visualization suite (`charts.js`)**:

1. **Surface A — Air-Gapped Single-File Observatory (`agoraiq_output/explorer.html`)**: Self-contained HTML artifact inlining `tokens.css` & `charts.js` verbatim (with a persistent Light / Dark theme toggle) for peer-review replication packages across 4 interactive tabs:
   - **Twin-World Observatory**: Interactive SVG opinion polarization trajectories with hover crosshair/tooltips, play/pause + scrubbable tick timeline, shock-window shading, dynamics/intervention badges, paired deliberation cards, and $\Delta\text{Frame Salience}$ bars.
   - **Discourse Belief Network & Agent Inspector**: Interactive SVG Actor $\leftrightarrow$ Frame network graph with zoom/pan, node/edge filtering, node inspection, and grounded agent parameters.
   - **IRR Adjudication Queue**: Inspect dual-pass coder disagreements with verbatim character-span highlighting and client-side JSON adjudication export.
   - **Ablation & Evaluation Matrix**: Interactive 95% CI error-bar & topology $\times$ dynamics heatmap charts, coding F1/$\kappa$/$\alpha$ KPIs, and client-side CSV/SVG export.
2. **Surface B — 5-View Local Research Workbench (`agora serve`)**: Optional `[web]` extra launching a localhost-only (`127.0.0.1:8765`) **Warm Obsidian Dark-Mode-Only** editorial SPA backed by FastAPI REST APIs:
   - **Studio & Runner**: Top-level **Source Bundle Templates** shelf (`OpenAlex`, `GovInfo`, direct public URLs, and custom JSON with DNS-level SSRF protection, isolated `~/.agoraiq/secrets.local.json` BYO API keys, and read-only SHA-256 `source_manifest.json` snapshot fetch), dataset previews, pipeline runner, and a 60/40 split **Provenance Ledger + Selected Run Inspector** with filter pills (`All` / `Lineage` / `Flagged`), live search, active-only IRB FLAGS chips, collapsed Export menu, and expandable per-document name samples.
   - **Twin-World Observatory & Live Counterfactual Parameter Sandbox**: Compact 2-tier parameter deck wired to `/api/simulate/preview` for live Baseline vs. Counterfactual trajectories, paired deliberation cards, and sticky $\Delta\text{Frame Salience}$ bars.
   - **Discourse Network & Agent Inspector**: Interactive zoom/pan SVG graph paired with a sticky serif Agent Inspector (`2×2` hairline metrics, linked edges, verbatim quotes) and semantic stance roster cards.
   - **End-to-End IRR Adjudication Loop**: Segmented filter queue (`All` / `Disagreements` / `Pending` / `Saved`), manuscript-style span highlights, persistent Coder A vs. Coder B adjudication (SQLite `adjudications` table + synced `adjudications.json`), and one-click **"Re-compile & Re-simulate"** creating a linked immutable child run (`parent_run_id`).
   - **Ablation, Eval & Compare Lab**: Inline evaluation & multi-seed ablation controls, per-code F1 mini-bars, interactive 95% CI error-bar & heatmap visualizations, multi-run comparison, and multi-format export (`html`, `markdown`, `json`, `csv`).

<p align="center">
  <img src="./assets/readme/observatory-proof.png" width="100%" alt="AgoraIQ v0.4.0 Air-Gapped Twin-World Observatory - Unified Warm Editorial Lab UI, Light/Dark Toggle, Interactive SVG Polarization Trajectories, and Re-Coded Frame Salience">
</p>

<p align="center">
  <img src="./assets/readme/workbench-proof.png" width="100%" alt="AgoraIQ v0.6.1 Local Research Workbench - Warm Obsidian Dark-Mode 5-View Editorial SPA with Source Bundle Templates, Provenance Ledger, Selected Run Inspector, and EN/ZH Toggle">
</p>

---

## How AgoraIQ Compares with NeurIQ

When explaining AgoraIQ to a colleague, reviewer, or stakeholder, the core difference is straightforward:

> **First-generation AI tools (like NeurIQ)** ask an AI to **improvise a stage play from memory**;  
> **AgoraIQ (`v0.6.1`)** builds a **transparent social science lab backed by real transcripts and controlled experiments**.

- **Where do the virtual people come from?** Instead of inventing personas from a one-line prompt (which invites stereotypes), AgoraIQ extracts each virtual participant's stance, conviction, openness, and verbatim quotes directly from real interviews or survey transcripts.
- **Can we trust the AI's labels?** Instead of a single black-box label, AgoraIQ runs two independent coders back-to-back, pinpoints the exact quoted sentence for every tag, scores their agreement, and lets a human researcher adjudicate disagreements right in the browser and re-run the simulation.
- **How do we know a policy actually worked?** Instead of a one-off chat that changes every time you run it, AgoraIQ runs a **parallel-universe experiment** (Baseline World vs. Treatment World under the exact same random seed) and lets you test policy levers live in a local slider sandbox.
- **Is sensitive interview data safe?** Original transcripts are never altered. Emails, phones, IDs, and handles are masked into working copies; you can also *preview* suspected person names and, only if you choose, replace them. The entire pipeline + interactive web workbench can run **100% offline** with zero cloud uploads.

> **Want to stress-test AgoraIQ yourself?** See the runnable 6-protocol guide in [Benchmark Protocols & Canonical Use Cases](./docs/benchmarks-and-use-cases.md).

### What the recent fieldwork & privacy work was for (`v0.5.x`)

Real studies rarely arrive as clean text files. Researchers bring **PDFs, scans, messy exports, and interviews that still contain people’s names**. The latest AgoraIQ updates were built so you can handle that mess **without rewriting your originals**, and so you can **see privacy and quality status in the Workbench**—not only in the terminal.

**What you can do now:**

1. **Bring messier documents in** — optional PDF/DOCX support, and scanned PDFs can fall back to on-device OCR when the text layer is empty (with a clear “OCR was used” cue in the Workbench).
2. **Treat names carefully** — first *list* name-like spans for review; only *replace* them if you turn that option on (it stays off by default because over-redaction can hide useful quotes).
3. **Keep quote evidence trustworthy after name masking** — when names become placeholders, AgoraIQ keeps a map of what changed and teaches live coding not to invent the original names back into quotes.
4. **See IRB / privacy status in the browser** — after a run, Studio shows an IRB ingest summary with **expandable per-document** name samples, a download of candidates for offline review, and ledger FLAGS that appear only when warn / redact / OCR / names / quality signals are actually on.
5. **Get early warnings on dirty text** — empty files, garbled encoding, and short/weak PDF text layers raise **warn-only** quality signals so you notice problems before you trust a full study.
6. **Trust that offline scoring still holds** — we re-checked the built-in offline coding benchmarks after these changes; the air-gapped scores stayed the same. A fresh *live* LLM re-measure is optional and needs your own model endpoint.

**Suggested next steps for operators / labs** (reply with a number in handoff)

| # | Plain-language next step |
| :---: | :--- |
| **1** | ~~Done~~ — open-gov name-warn review: keep *warnings* on for Agenda Packets; keep name *replacement* off unless IRB-private after sample review ([memo](./docs/designs/2026-12-01-pick1-name-warn-review.md)). |
| **2** | ~~Done~~ — mixed PDF / OCR smoke via locator playbook ([fieldwork sources](./docs/fieldwork-input-sources.md) §2). |
| **3** | ~~Done~~ — live LLM municipal hearings re-measure (`gemini-3.1-pro-preview`): `1.0000` Macro/Micro F1, `1.0000` $\kappa$, `100.00%` span fidelity ([benchmark results](./docs/benchmark-results.md) §5.6). |
| **4** | ~~Done~~ — Customizable Source Bundles, BYO local API keys & safe snapshot fetch ([design memo](./docs/designs/2026-12-02-pick4-source-bundles.md)) + `v0.6.0` Dark-Mode-Only 5-view editorial Workbench. |

More detail for maintainers: [Workbench UI polish](./docs/designs/2026-12-01-workbench-ui-polish.md), [post-OCR themes plan](./docs/superpowers/plans/2026-11-30-agoraiq-post-ocr-next-themes.md) (closed A–D), and [HANDOVER.md](./HANDOVER.md) §1.

### Where to get real inputs (open sites, OpenAlex, GovInfo, web readers)

AgoraIQ’s built-in sets are **JSONL transcripts**, not a big PDF dump. For
real folders (pick **2** smoke path), start here:

| Kind | Examples | Role |
| :--- | :--- | :--- |
| **In-repo** | Built-in CC0 datasets; `tests/fixtures/minimal_*.pdf` | Instant offline / OCR smoke |
| **Open government** | [Regulations.gov](https://www.regulations.gov), [GovInfo](https://www.govinfo.gov), city Legistar / clerk portals, [Data.gov](https://www.data.gov) | Primary mine for hearing / agenda / comment **PDFs** |
| **OpenAlex** | [openalex.org](https://openalex.org) | Open **scholarly** catalog (papers/OA links)—great for background literature, not a substitute for council packets |
| **Web readers** | Firecrawl, Jina Reader, TinyFish | Optional: fetch JavaScript-heavy pages through a third-party reader ([below](#optional-web-readers-bring-your-own-key)) |
| **GovInfo hearings** | `agora hearings` | Search and download congressional hearing transcripts as role-only speaker turns |

Full guide (locator order → download → `--dir` → IRB notes):
[docs/fieldwork-input-sources.md](./docs/fieldwork-input-sources.md)
(§2 locator playbook). Design memo:
[docs/designs/2026-12-01-fieldwork-source-locators.md](./docs/designs/2026-12-01-fieldwork-source-locators.md).

#### Optional web readers (bring your own key)

A Direct URL source is fetched on your machine by default (`local`). For
pages that need JavaScript or come back as clutter, you can pick a
third-party reader per source, in the Workbench (**Page Reader**) or the CLI:

```bash
agora fetch-url https://example.org/hearing --reader jina --workspace .
```

| Reader | Key name | Without a key |
| :--- | :--- | :--- |
| `local` (default) | none | Stays on this machine |
| `firecrawl` | `FIRECRAWL_API_KEY` | Works with tighter limits; not needed self-hosted |
| `jina` | `JINA_API_KEY` | Works, with lower rate limits |
| `tinyfish` | `TINYFISH_API_KEY` | Refused before any network call |

- A non-local reader receives the page URL, and its terms of use apply to
  you. Only public pages are sent: internal or private addresses are
  refused before any provider is contacted.
- Keys live in `~/.agoraiq/secrets.local.json` (Workbench: **Save Local API
  Key**) or environment variables, and go out in request headers only.
- To keep data local with Firecrawl, run it yourself and set
  `FIRECRAWL_BASE_URL` (for example `http://localhost:3002`) in local
  config. A shared bundle can never change where a reader sends requests.
- `source_manifest.json` records which reader and provider host produced
  each file. Design: [docs/designs/2026-12-05-reader-providers.md](./docs/designs/2026-12-05-reader-providers.md).

### Technical Bottlenecks Solved Beyond First-Gen AI Tools

First-generation LLM wrappers and role-play frameworks invent agent personas from one-line prompts, assign unverifiable qualitative labels, and produce non-reproducible runs. **AgoraIQ `v0.6.1`** bridges empirical fieldwork and formal multi-agent simulation with mathematical grounding:

| Bottleneck in First-Gen AI | AgoraIQ Methodological Solution | Scientific Artifact |
| :--- | :--- | :--- |
| **Persona Hallucination & Stereotyping** | **Empirically Grounded Agent Compiler**: Compiles initial opinion $x_i(0) \in [-1, 1]$, conviction $c_i \in [0.15, 0.85]$, and openness threshold $\epsilon_i = 0.65 - 0.35\vert x_i(0)\vert$ directly from coded interview quotes (with grounded-vs-ungrounded ablation baselines). | `grounded_agents.json`, `ablation_results.json` |
| **Unchecked Coding & Label Drift** | **Dual-Pass Coding, Eval Harness & IRR Adjudication Loop**: Supports default, custom JSON (`--codebook`), or grounded-theory inductive discovery (`--inductive`), exact character-span verification, Cohen's $\kappa$, Krippendorff's $\alpha$, Macro/Micro F1, and persisted adjudication with immutable re-simulation. | `irr_report.json`, `adjudications.json`, `evaluation_report.json` |
| **Single-Model Theoretical Lock-In** | **4 Pluggable Opinion Dynamics & 4 Intervention Strategies**: Compare `hegselmann_krause`, `deffuant_weisbuch`, `friedkin_johnsen`, and `backfire_polarization` against `framing_shock`, `bridge_tie_injection`, `hub_inoculation`, and `norm_broadcast` across 4 topologies (plus live sandbox previews). | `simulation_results.json` |
| **Micro-Macro Link Blindspots** | **Structured CSV/JSONL Corpora & Bipartite Belief Networks**: Ingests flat or structured row-level corpora + 3 built-in CC0 CSS datasets (`municipal_ai_hearings`, `climate_grid_forum`, `civic_housing_survey`) into Actor $\leftrightarrow$ Frame graphs. | `discourse_graph.json`, `discourse_edges.csv` |
| **IRB Violations & Accidental Overwrites** | **Air-Gapped IRB Privacy & Immutable Provenance**: Non-destructive SHA-256 PII redaction, dry-run previews, collision-safe filenames (`_1`), localhost-only web workbench, and SQLite provenance with immutable `parent_run_id` re-simulation lineage. | `sanitized_corpus.jsonl`, `~/.agoraiq/provenance.db` |

---

## Architecture & 5-Stage Scientific Pipeline

<p align="center">
  <img src="./assets/readme/pipeline.svg" width="100%" alt="AgoraIQ 5-Stage Scientific Pipeline - Ingestion, Dual-Pass Coding, Discourse Compilation, Twin-World Lab, and Replication Artifacts">
</p>

1. **Structured Ingest & PII Redaction (`pii.py`, `datasets.py`)**: Parses `.txt`, `.md`, `.html`/`.htm`, optional `.pdf`/`.docx` (extras `[docs]`; scanned PDFs via `[docs-ocr]` / Indra CPU OCR when the text layer is empty), `.json`, and structured `.csv`/`.jsonl` corpora (or built-in CC0 benchmarks). HTML markup noise is stripped before PII redaction; CSV/JSONL text/speaker/group/id columns can be overridden. Opt-in `--warn-names` counts person-name-like spans without rewriting text; separately, opt-in `--redact-names` (default off) replaces those spans with `[REDACTED_NAME]` after email/ID/phone/handle masking (heuristic false positives can harm span grounding—review samples first). Records store `extract_method` (`pdf_text` / `pdf_ocr` / `docx` / `plain`); Workbench shows an **OCR FALLBACK** badge when Indra OCR was used. Primary files stay read-only with SHA-256 provenance.
2. **Deductive or Inductive Qualitative Coding (`codebook.py`, `evaluation.py`)**: Runs dual-pass span-grounded coding with default, custom, or inductively discovered codebooks; evaluates Macro/Micro F1, Cohen's $\kappa$, Krippendorff's $\alpha$, and span fidelity.
3. **Discourse Belief Networks & Agent Compiler (`discourse.py`, `models.py`)**: Builds bipartite actor-frame graphs, computes centrality, and compiles grounded `SocialAgentProfile` populations.
4. **Seeded Twin-World Simulation & Ablation (`dynamics.py`, `simulator.py`, `ablation.py`, `deliberation.py`)**: Executes pluggable dynamics and multi-tick structural interventions across 4 topologies, milestone symbolic-LLM deliberation, and multi-seed factorial ablation sweeps.
5. **Unified Dual Web Surfaces & Immutable Provenance (`report_html.py`, `web/`, `tools.py`, `verifier.py`)**: Shares zero-build `tokens.css` & `charts.js` across the Light/Dark air-gapped `explorer.html` and the 5-view FastAPI Local Workbench (Live Counterfactual Sandbox + persisted IRR adjudication & immutable `parent_run_id` re-simulation).

---

## Installation

AgoraIQ requires **Python 3.12+**:

```bash
git clone https://github.com/alexxhchen-nu/AgoraIQ.git
cd AgoraIQ

# Core + developer test tools
pip install -e ".[dev]"

# Core + developer tools + optional Local FastAPI Web Workbench
pip install -e ".[dev,web]"

# Optional PDF / DOCX fieldwork extraction (kept out of the default install)
pip install -e ".[docs]"

# Optional scanned-PDF OCR via Indra (CPU/ONNX; includes [docs] deps)
pip install -e ".[docs-ocr]"
# Air-gapped: download models once, then set INDRA_OCR_MODEL_DIR to the cache.
```

### Authentication & Model Endpoints (Offline, API Key, OAuth, or Custom Endpoint)

AgoraIQ runs **100% deterministically offline by default** with zero credentials. When you want live LLM coding or deliberation (`--live`), choose any of the following options (all outbound payloads remain automatically PII-redacted):

- **Option A — Custom OpenAI-Compatible Endpoint / Local OAuth Proxy (e.g., CPA, Ollama, LiteLLM Proxy)**:
  ```bash
  export AGORAIQ_API_BASE="http://127.0.0.1:8317/v1"
  export AGORAIQ_MODEL="openai/gemini-2.5-flash"       # optional model override
  # Optional Bearer token if your endpoint requires auth:
  export AGORAIQ_OAUTH_TOKEN="your-oauth-or-bearer-token"
  ```
- **Option B — Google OAuth / Application Default Credentials (Vertex AI)**:
  ```bash
  gcloud auth application-default login
  export GOOGLE_APPLICATION_CREDENTIALS="$HOME/.config/gcloud/application_default_credentials.json"
  ```
- **Option C — Standard Provider API Keys**: Set any of `GEMINI_API_KEY`, `GOOGLE_API_KEY`, `OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, `OPENROUTER_API_KEY`, `DEEPSEEK_API_KEY`, or `LITELLM_API_KEY`.

---

## Quickstart CLI (`agora`)

```bash
# 1. Run the end-to-end 5-stage CSS sandbox demo (deterministic offline)
agora demo --yes

# 2. Run a full study on a built-in CC0 dataset with custom dynamics & intervention
agora run "Compare backfire dynamics under bridge-tie injection" \
  --dir ./housing_study \
  --dataset civic_housing_survey \
  --dynamics backfire_polarization \
  --intervention bridge_tie_injection \
  --duration-ticks 2 \
  --rewire-bridges 4 \
  --ticks 15 --seed 42 --yes --offline

# 3. Run qualitative coding with inductive discovery or a custom JSON codebook
agora code --dir ./my_fieldwork_corpus --inductive --offline
agora code --dir ./my_fieldwork_corpus --codebook ./my_codebook.json --offline
#    Optional: map nonstandard CSV/JSONL columns (also on run/demo/eval/ablate)
agora code --dir ./regs_dot_gov_export --offline \
  --text-column comment --speaker-column author \
  --group-column cohort --id-column uid
#    Optional IRB heuristic: count + sample person-name-like spans (warn-only);
#    also writes agoraiq_output/irb_name_candidates.jsonl for offline review
agora code --dir ./my_fieldwork_corpus --warn-names --offline
# Optional name rewrite (separate flag; review FP risk first):
# agora code --dir ./my_fieldwork_corpus --warn-names --redact-names --offline

# 4. Run standalone twin-world simulation
agora simulate --dir ./my_fieldwork_corpus \
  --topology watts_strogatz \
  --dynamics deffuant_weisbuch \
  --intervention hub_inoculation \
  --ticks 20 --seed 42

# 5. Evaluate coding quality (F1, Cohen's kappa, Krippendorff's alpha, span fidelity)
agora eval --dataset municipal_ai_hearings --dir ./eval_out --offline

# 6. Run multi-seed & grounded-vs-ungrounded factorial ablation study
agora ablate --dataset climate_grid_forum --dir ./ablation_out \
  --seeds 42,43,44 \
  --topologies echo_chamber,watts_strogatz \
  --dynamics hegselmann_krause,deffuant_weisbuch \
  --interventions framing_shock,bridge_tie_injection \
  --ticks 15

# 7. Export or regenerate the 4-tab air-gapped HTML Observatory
agora report --dir ./housing_study

# 8. Launch the local interactive Web Workbench (strictly localhost by default; pass --allow-remote to override)
agora serve --host 127.0.0.1 --port 8765 --dir .

# 9. Guided wizard & SQLite provenance ledger
agora wizard
agora history --limit 10
# 10. Fetch public congressional hearings from GovInfo (needs GOVINFO_API_KEY)
agora hearings --query "artificial intelligence" --count 3 --out ./hearings

# 11. Build the zero-install demo page (built-in example, or your hearings)
agora demo-site --out ./site
agora demo-site --corpus ./hearings/hearings.jsonl --out ./site

# 12. Snapshot one public page, optionally through a web reader
agora fetch-url https://example.org/hearing --reader local --workspace .
```

---

## Replication Package Outputs (`<target_dir>/agoraiq_output/`)

Every run writes self-contained, collision-safe scientific artifacts ready for peer review:

- **`explorer.html`**: 4-tab air-gapped Twin-World Observatory UI inlining shared `tokens.css` & `charts.js` (Light/Dark toggle, interactive trajectories, zoom/pan discourse network, IRR adjudication queue, 95% CI ablation/evaluation visuals).
- **`sanitized_corpus.jsonl`**: Non-destructive PII-redacted flat or structured records with source file SHA-256 hashes.
- **`qualitative_annotations.jsonl`**: Span-grounded annotations from dual independent coding passes (`coder_a`, `coder_b`).
- **`irr_report.json`**: Macro and per-construct Cohen's $\kappa$, percentage agreement, and adjudication queue.
- **`adjudications.json`**: Persisted Coder A vs. Coder B IRR adjudication decisions synced with SQLite `adjudications` table for immutable re-simulation.
- **`discourse_graph.json` & `discourse_edges.csv`**: Bipartite belief network edges, frame co-occurrences, and degree centralities.
- **`grounded_agents.json`**: Empirically compiled agent profiles ($x_i(0)$, $c_i$, $\epsilon_i$, verbatim memory quotes).
- **`simulation_results.json`**: Tick-by-tick baseline and counterfactual trajectories, dynamics/intervention metadata, and milestone deliberation turns.
- **`evaluation_report.json`**: Macro/Micro F1, Cohen's $\kappa$, Krippendorff's $\alpha$, stance MAE, span fidelity, and LLM telemetry.
- **`ablation_results.json`**: Factorial multi-seed grounded-vs-ungrounded ablation cells with mean, std, and 95% confidence intervals.
- **`replication_report.md`**: Publication-ready Markdown methods section and empirical appendix.

---

## Verification & Quality Gate

Verified on `main` (2026-12-06): **599 passed, 7 skipped** across unit, integration, and E2E Tiers 1–5, including headless Chromium multi-viewport (`1440×900` & `390×844`) audits with 0 console errors, 0 uncaught exceptions, 0 horizontal overflow, and 0 external network requests; `92.36%` statement coverage across `src/agoraiq` (CI, unit and integration step); `ruff check src tests` clean (80-col); `node --check` clean. GitHub CI runs this gate on every push, and the same suite passes on Colab (the `390×844` overflow check failed in CI from 2026-12-02 until the 2026-12-05 fix).

To run the full suite, a GovInfo corpus refresh or a live reader comparison without using your own machine, open the [heavy-jobs Colab notebook](https://colab.research.google.com/github/alexxhchen-nu/AgoraIQ/blob/main/notebooks/agoraiq_heavy_jobs_colab.ipynb); keys go in Colab Secrets.

```bash
# Run full unit, integration, and E2E test suite with coverage gate (>=90%)
CI=true python -m pytest --cov=src/agoraiq --cov-report=term-missing --cov-fail-under=90

# Run strict code linter (80-character line limit) and JS syntax checks
ruff check src tests
node --check src/agoraiq/web/static/charts.js && node --check src/agoraiq/web/static/app.js
```

---

## License

This project is licensed under the [MIT License](LICENSE).
