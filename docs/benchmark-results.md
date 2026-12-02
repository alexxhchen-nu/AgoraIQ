# AgoraIQ — Empirical Benchmark Results (Experiments 1–5)

> Verified empirical results for **Experiment 1** (Grounded vs. Ungrounded Persona Ablation), **Experiment 2** (Public Policy Deliberation & Backfire Stress Test), **Experiment 3** (Automated Qualitative Coding Accuracy & Inter-Coder Reliability Benchmark), **Experiment 4** (Human-in-the-Loop IRR Adjudication Sensitivity Study), and **Experiment 5** (Offline Air-Gapped Baseline vs. Live LLM Parity Test), following the canonical protocols in [Benchmark Protocols & Canonical Use Cases](./benchmarks-and-use-cases.md).
>
> **v0.5.2 refresh (theme D, 2026-12-01 America/Chicago):** offline Experiment 3 + Experiment 5 baselines re-run on `main` after OCR/name-policy/IRB Workbench/span-map/quality-signal merges. Live LLM cell not re-executed in this environment (no `AGORAIQ_API_BASE` / provider credentials); historical live numbers below remain the last verified live parity snapshot.

---

## Execution Environment & Provenance

| Property | Value |
| :--- | :--- |
| **Package Version** | Original suite: `AgoraIQ v0.4.0` / `v0.4.1`; offline refresh: **`v0.5.2`** |
| **Python Runtime** | `Python 3.12` (CI verified on Python `3.12` & `3.13`) |
| **Execution Mode** | Deterministic offline (`--offline --yes` / `--offline`, zero external LLM API calls); live Exp 5 historically via custom OpenAI-compatible endpoint |
| **Repository Hygiene** | Executed in isolated temporary scratch space; zero untracked run directories in repository root |

---

## Experiment 1: Grounded vs. Ungrounded Persona Ablation (80 Runs)

### 1.1 Protocol & Design

Executed on the built-in CC0-1.0 **`municipal_ai_hearings`** corpus across `16` factorial cells (`grounded ∈ {True, False}` × `topology ∈ {echo_chamber, watts_strogatz}` × `dynamics ∈ {hegselmann_krause, backfire_polarization}` × `intervention ∈ {framing_shock, bridge_tie_injection}`) × `5` seeds (`42, 43, 44, 45, 46`, `ticks = 15`, **80 total runs**).

### 1.2 Key Grounded vs. Ungrounded Comparison

| Grounded | Topology | Dynamics | Intervention | Mean $\Delta\text{Pol} \pm 95\%\text{ CI}$ | Sample SD |
| :---: | :--- | :--- | :--- | :---: | :---: |
| **Yes** | `echo_chamber` | `hegselmann_krause` | `framing_shock` | **`-0.2207 ± 0.0144`** | **`0.0165`** |
| No | `echo_chamber` | `hegselmann_krause` | `framing_shock` | `-0.2150 ± 0.1538` | `0.1754` (10.6× variance) |
| **Yes** | `echo_chamber` | `hegselmann_krause` | `bridge_tie_injection` | `-0.0484 ± 0.0545` | `0.0622` |
| No | `echo_chamber` | `hegselmann_krause` | `bridge_tie_injection` | `-0.0064 ± 0.0320` | `0.0365` |
| **Yes** | `echo_chamber` | `backfire_polarization` | `framing_shock` | **`-0.2010 ± 0.0883`** | `0.1007` |
| No | `echo_chamber` | `backfire_polarization` | `framing_shock` | `-0.0192 ± 0.0299` | `0.0341` (signal washed out) |
| **Yes** | `watts_strogatz` | `hegselmann_krause` | `framing_shock` | **`-0.2781 ± 0.0624`** | **`0.0712`** |
| No | `watts_strogatz` | `hegselmann_krause` | `framing_shock` | `-0.2551 ± 0.2293` | `0.2616` (3.7× variance) |
| **Yes** | `watts_strogatz` | `hegselmann_krause` | `bridge_tie_injection` | `-0.0116 ± 0.0069` | `0.0079` |
| No | `watts_strogatz` | `hegselmann_krause` | `bridge_tie_injection` | `+0.0028 ± 0.0130` | `0.0149` |

**Takeaway**: Empirically grounded agents cut cross-seed variance by **3.7×–10.6×** under `hegselmann_krause` and preserve real cluster-level `backfire_polarization` sensitivity (`-0.2010` vs. `-0.0192` for ungrounded random agents).

---

## Experiment 2: Public Policy Deliberation & Backfire Stress Test

### 2.1 Protocol & Design

All 6 cells were executed on the built-in CC0-1.0 **`civic_housing_survey`** corpus (14 empirical transcripts across 5 stakeholder groups: `developer`, `homeowner_assoc`, `housing_nonprofit`, `tenant_union`, `urban_planner`; 0 bootstrap clones, `agent_count = 14`) under the **`echo_chamber`** network topology (`seed = 42`, `ticks = 15`, intervention onset `target_tick = 5`, `--offline --yes`).

- **Core 2×2 Factorial**: `{backfire_polarization, hegselmann_krause}` × `{bridge_tie_injection, framing_shock}`
- **Targeted Sensitivity Cells**:
  - `c5_backfire_bridge_d1`: Pure structural rewiring (`duration_ticks = 1`, `rewire_bridges = 4`) under `backfire_polarization`, isolating tick-5 edge injection without ticks 6–7 opinion shifting.
  - `c6_backfire_norm_d3`: Global institutional `norm_broadcast` (`duration_ticks = 3`) under `backfire_polarization`.

#### Canonical Reproduction Command (`c1_backfire_bridge_d3`)

```bash
agora run "Exp2-C1: Bridge-tie injection (d=3, b=4) under backfire polarization on civic housing survey" \
  --dir ./bench_exp2_policy \
  --dataset civic_housing_survey \
  --topology echo_chamber \
  --dynamics backfire_polarization \
  --intervention bridge_tie_injection \
  --duration-ticks 3 \
  --rewire-bridges 4 \
  --seed 42 \
  --ticks 15 \
  --offline \
  --yes
```

*(Note: `agora serve` accepts `--dir` / `-d` to inspect any completed run directory.)*

### 2.2 Comparative 6-Cell Dynamics × Intervention Matrix

All 6 cells share the identical Tick-0 empirically grounded initial state (`Polarization = 0.7869`, `Mean Opinion = +0.1814`, `Clusters = 3`, `Active Edges = 23`) and identical Stage-2 qualitative coding IRR (`percent_agreement = 100.0%`, `cohens_kappa = 1.0000`, `adjudication_needed = 0`).

| Cell ID | Dynamics Model | Intervention (`d`, `b`) | Base Final Pol. | CF Final Pol. | $\Delta\text{Polarization}$ | Base Mean Op. | CF Mean Op. | $\Delta\text{Mean Op.}$ | Clusters (Base → CF) | Active Edges (Base → CF) |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **`c1_backfire_bridge_d3`** *(canonical)* | `backfire_polarization` | `bridge_tie_injection` (`d=3, b=4`) | `1.0000` | `1.0000` | **`0.0000`** | `+0.3281` | `+0.4109` | `+0.0828` | `2 → 2` | `21 → 25` |
| `c2_backfire_framing_d3` | `backfire_polarization` | `framing_shock` (`d=3`) | `1.0000` | `0.2649` | **`-0.7351`** | `+0.3281` | `+0.2639` | `-0.0642` | `2 → 2` | `21 → 34` |
| `c3_hk_bridge_d3` | `hegselmann_krause` | `bridge_tie_injection` (`d=3, b=4`) | `0.8229` | `0.8609` | **`+0.0380`** | `+0.1584` | `+0.2365` | `+0.0781` | `3 → 3` | `21 → 25` |
| `c4_hk_framing_d1` | `hegselmann_krause` | `framing_shock` (`d=1`) | `0.8229` | `0.4858` | **`-0.3371`** | `+0.1584` | `+0.2071` | `+0.0487` | `3 → 2` | `21 → 33` |
| `c5_backfire_bridge_d1` | `backfire_polarization` | `bridge_tie_injection` (`d=1, b=4`) | `1.0000` | `1.0000` | **`0.0000`** | `+0.3281` | `+0.3496` | `+0.0215` | `2 → 2` | `21 → 25` |
| `c6_backfire_norm_d3` | `backfire_polarization` | `norm_broadcast` (`d=3`) | `1.0000` | `0.2923` | **`-0.7077`** | `+0.3281` | `+0.1191` | `-0.2090` | `2 → 2` | `21 → 34` |

### 2.3 Deliberation Frame-Salience Shifts (`delta_frame_salience`)

| Cell ID | `CIVIC_DELIBERATION` | `COLLECTIVE_EQUITY` | `ECON_PRECARITY` | `ELITE_SKEPTICISM` | `INST_TRUST` | `TECH_OPTIMISM` |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| `c1_backfire_bridge_d3` | `+3` | `+4` | `0` | `+4` | `+2` | `-4` |
| `c2_backfire_framing_d3` | `+3` | `+3` | `-1` | `+4` | `+2` | `-4` |
| `c3_hk_bridge_d3` | `+4` | `+3` | `0` | `+4` | `+2` | `-4` |
| `c4_hk_framing_d1` | `+4` | `+2` | `+1` | `+4` | `+2` | `-4` |
| `c5_backfire_bridge_d1` | `+3` | `+4` | `0` | `+4` | `+2` | `-4` |
| `c6_backfire_norm_d3` | `+3` | `+3` | `-1` | `+4` | `+2` | `-4` |

### 2.4 Artifact Verification Summary (All 6 Cells)

Every cell passed programmatic post-run verification:
- **`simulation_results.json`**: Validated against `SimulationComparisonResult` (`agent_count == 14`, `ticks == 15`, `len(baseline_trajectory) == 16`, `len(counterfactual_trajectory) == 16`; `23,665–24,199` bytes).
- **`replication_report.md`**: Non-empty (`2,720–2,793` bytes), contains `"Cohen's Kappa"` and `"Simulation"` sections matching the JSON metrics.
- **`explorer.html`**: Non-empty (`177,158–177,768` bytes), valid `<!DOCTYPE html>`, strictly air-gapped (`agoraiq.verifier._has_external_urls(html) is False`).
- **`irr_report.json`**: Validated against `IRRReport` (`total_documents == 14`, `total_codes == 6`).

### 2.5 Empirical Findings (Experiment 2)

1. **Backfire Saturation Under Echo-Chamber Topology**: In the baseline world, `backfire_polarization` drives the grounded 14-agent housing population from initial polarization `0.7869` to full saturation (`1.0000`, 2 extreme clusters), whereas bounded-confidence `hegselmann_krause` stabilizes at `0.8229` (3 clusters).
2. **Structural Bridge-Tie Injection Alone Fails to Mitigate Backfire**: In both `c1_backfire_bridge_d3` and `c5_backfire_bridge_d1`, injecting 4 cross-cleavage bridges increases active edges (`21 → 25`) but leaves polarization pinned at `1.0000` ($\Delta\text{Polarization} = 0.0000$). Even under `hegselmann_krause` (`c3_hk_bridge_d3`), sustained 3-tick `bridge_tie_injection` slightly *increases* polarization (`+0.0380`) due to directional opinion shifts on bridged nodes.
3. **Broad Confidence-Expansion + Centering Interventions Collapse Backfire Polarization**: Both `framing_shock` (`c2_backfire_framing_d3`, $\Delta\text{Pol} = -0.7351$) and global institutional `norm_broadcast` (`c6_backfire_norm_d3`, $\Delta\text{Pol} = -0.7077$) expand agent confidence bounds broadly enough to pull cross-cleavage pairs inside assimilation thresholds, increasing active edges (`21 → 34`) and reducing final polarization from `1.0000` to `0.2649` and `0.2923`, respectively.

---

## Experiment 3: Automated Qualitative Coding Accuracy & IRR Benchmark

### 3.1 Deductive Coding Accuracy Across All 3 Built-In CC0-1.0 Datasets

Reproducible CLI commands:

```bash
agora eval --dataset municipal_ai_hearings --offline --dir ./bench_exp3_eval_ai
agora eval --dataset climate_grid_forum --offline --dir ./bench_exp3_eval_climate
agora eval --dataset civic_housing_survey --offline --dir ./bench_exp3_eval_housing
```

Every `evaluation_report.json` passed `agoraiq.verifier.verify_evaluation_report()` (`verified = True`) and `EvaluationReport` schema validation.

| Dataset (`CC0-1.0`) | Mode | `num_docs` | `num_annotations` | Macro F1 | Micro F1 | Cohen's $\kappa$ *(vs. Gold)* | Krippendorff's $\alpha$ | Stance MAE | Span Grounding Fidelity |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `municipal_ai_hearings` | `offline` | `14` | `48` | `1.0000` | `1.0000` | `1.0000` | `1.0000` | `null` | `100.00%` (`1.0000`) |
| `climate_grid_forum` | `offline` | `14` | `48` | `1.0000` | `1.0000` | `1.0000` | `1.0000` | `null` | `100.00%` (`1.0000`) |
| `civic_housing_survey` | `offline` | `14` | `48` | `1.0000` | `1.0000` | `1.0000` | `1.0000` | `null` | `100.00%` (`1.0000`) |

> **Methodological Note on `stance_mae: null`**: None of the 3 built-in CC0-1.0 datasets include numeric `gold_stance` / `stance` labels on raw records (`src/agoraiq/datasets.py`). Per `src/agoraiq/evaluation.py`, `stance_mae` is deterministically serialized as `null` whenever no gold stance reference is present.

#### Per-Code F1 Breakdown (All 6 Default CSS Constructs)

| Dataset | `CIVIC_DELIBERATION` | `COLLECTIVE_EQUITY` | `ECON_PRECARITY` | `ELITE_SKEPTICISM` | `INST_TRUST` | `TECH_OPTIMISM` |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| `municipal_ai_hearings` | `1.0000` | `1.0000` | `1.0000` | `1.0000` | `1.0000` | `1.0000` |
| `climate_grid_forum` | `1.0000` | `1.0000` | `1.0000` | `1.0000` | `1.0000` | `1.0000` |
| `civic_housing_survey` | `1.0000` | `1.0000` | `1.0000` | `1.0000` | `1.0000` | `1.0000` |

### 3.2 Companion Dual-Pass Inter-Coder Reliability (`agora code --offline`, Coder A vs. Coder B)

Whereas `agora eval` measures `coder_a` accuracy against `gold_codes` when gold labels exist, `agora code --offline` independently reports dual-pass inter-coder agreement between `coder_a` and `coder_b` (`irr_report.json`):

| Dataset (`CC0-1.0`) | `total_documents` | `total_codes` | Percent Agreement | Macro Cohen's $\kappa$ *(A vs. B)* | Adjudication Queue |
| :--- | :---: | :---: | :---: | :---: | :---: |
| `municipal_ai_hearings` | `14` | `6` | `100.0%` (`1.0000`) | `1.0000` | `0` |
| `climate_grid_forum` | `14` | `6` | `100.0%` (`1.0000`) | `1.0000` | `0` |
| `civic_housing_survey` | `14` | `6` | `100.0%` (`1.0000`) | `1.0000` | `0` |

### 3.3 Inductive Theme Discovery (`--inductive --offline`)

#### Canonical CLI Run (`civic_housing_survey --inductive`)

```bash
agora eval --dataset civic_housing_survey --inductive --offline --dir ./bench_exp3_inductive
```

| Dataset | `num_docs` | `num_annotations` | Macro F1 | Micro F1 | Cohen's $\kappa$ | Krippendorff's $\alpha$ | Stance MAE | Span Grounding Fidelity |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `civic_housing_survey` *(with deductive `gold_codes`)* | `14` | `50` | `0.0000` | `0.0000` | `-0.1706` | `-0.1672` | `null` | `100.00%` (`1.0000`) |

> **Why Exact-ID F1 is `0.0000` on `--dataset ... --inductive`**: `discover_inductive_codebook()` generates emergent lowercase `snake_case` theme IDs (e.g., `transparent_audits`, `rigged_rules`), whereas the built-in dataset retains uppercase deductive `gold_codes` (`INST_TRUST`, `ELITE_SKEPTICISM`, etc.). Because `evaluate_coding()` performs exact string matching against `gold_codes` when present, the two namespaces are disjoint (`0` exact-ID matches across all 12 union codes), while `span_grounding_fidelity` remains **`100.00%`** across all 50 inductive annotations.

#### Gold-Stripped Inductive Dual-Pass IRR (Coder A vs. Coder B on Emergent Themes)

Running `agora eval --dir <gold_stripped_corpus> --inductive --offline` triggers the `has_gold = False` branch, measuring genuine dual-pass inter-coder reliability between Coder A and Coder B on the inductively discovered codebook:

| Dataset (Gold-Stripped) | Emergent Themes | `num_docs` | `num_annotations` | Macro F1 *(A vs. B)* | Micro F1 *(A vs. B)* | Cohen's $\kappa$ *(A vs. B)* | Krippendorff's $\alpha$ | Span Grounding Fidelity |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `municipal_ai_hearings` | `6` | `14` | `58` | `1.0000` | `1.0000` | `1.0000` | `1.0000` | `100.00%` (`1.0000`) |
| `climate_grid_forum` | `6` | `14` | `50` | `1.0000` | `1.0000` | `1.0000` | `1.0000` | `100.00%` (`1.0000`) |
| `civic_housing_survey` | `6` | `14` | `50` | `1.0000` | `1.0000` | `1.0000` | `1.0000` | `100.00%` (`1.0000`) |

#### Discovered Emergent Themes (`discover_inductive_codebook(..., force_offline=True)`)

**`municipal_ai_hearings` (6 themes)**:

| `code_id` | Label | Keywords | Polarity Weight |
| :--- | :--- | :--- | :---: |
| `software_city` | Software & City | `software`, `city`, `efficiency`, `innovation`, `equity`, `solidarity` | `0.0000` |
| `corporate_capture` | Corporate & Capture | `corporate`, `capture`, `mandates`, `unchecked`, `monopolies`, `rigged` | `-0.5385` |
| `deliberation_democratic` | Deliberation & Democratic | `deliberation`, `democratic`, `assemblies`, `participatory`, `scoring`, `trust` | `+0.6667` |
| `accelerate_lets` | Accelerate & Lets | `accelerate`, `lets`, `productivity`, `tools`, `community`, `dialogue` | `-0.2000` |
| `institutional_governance` | Institutional & Governance | `institutional`, `governance`, `independent`, `transparent`, `accountability`, `audits` | `+0.2500` |
| `automation_workers` | Automation & Workers | `automation`, `workers`, `layoffs` | `-0.3333` |

**`climate_grid_forum` (6 themes)**:

| `code_id` | Label | Keywords | Polarity Weight |
| :--- | :--- | :--- | :---: |
| `climate_equitable` | Climate & Equitable | `climate`, `equitable`, `universal`, `justice`, `solidarity` | `+0.5000` |
| `corporate_capture` | Corporate & Capture | `corporate`, `capture`, `mandates`, `monopolies`, `utility`, `lobby` | `-0.7143` |
| `grid_institutional` | Grid & Institutional | `grid`, `institutional`, `innovation`, `accountability`, `clear`, `scientific` | `+0.6000` |
| `assemblies_democratic` | Assemblies & Democratic | `assemblies`, `democratic`, `citizen`, `deliberation`, `dialogue`, `citizens` | `+0.2000` |
| `rural_accelerate` | Rural & Accelerate | `rural`, `accelerate`, `breakthroughs`, `participatory` | `+0.5000` |
| `jobs_worker` | Jobs & Worker | `jobs`, `worker`, `livelihood`, `precarity` | `-0.5000` |

**`civic_housing_survey` (6 themes)**:

| `code_id` | Label | Keywords | Polarity Weight |
| :--- | :--- | :--- | :---: |
| `transparent_audits` | Transparent & Audits | `transparent`, `audits`, `institutional`, `governance`, `accountability`, `independent` | `+0.4545` |
| `equitable_justice` | Equitable & Justice | `equitable`, `justice`, `solidarity`, `low`, `net`, `protection` | `0.0000` |
| `innovation_accelerate` | Innovation & Accelerate | `innovation`, `accelerate`, `efficiency`, `families`, `universal` | `+0.2000` |
| `workers_rent` | Workers & Rent | `workers`, `rent`, `wages`, `jobs`, `precarity`, `zoning` | `+0.2727` |
| `assemblies_dialogue` | Assemblies & Dialogue | `assemblies`, `dialogue`, `neighborhood`, `citizen`, `participatory`, `bridge` | `+0.6667` |
| `rigged_rules` | Rigged & Rules | `rigged`, `rules`, `capture`, `lobby`, `corporate` | `-0.5556` |

### 3.4 SQLite Provenance Verification

Inspection of the isolated `AGORAIQ_DB_PATH` SQLite database confirmed full provenance recording across both experiments:
- **`workflow_runs`**: `6` rows (all 6 Experiment 2 `agora run` cells)
- **`step_executions`**: `30` rows (`6 × 5` verified pipeline stages)
- **`experiment_runs`**: `7` rows (`kind = "evaluation"`): 3 deductive built-in dataset evaluations + 1 canonical `--inductive` CLI run + 3 gold-stripped `--inductive` dual-pass IRR runs.

---

## 4. Experiment 4 — Human-in-the-Loop IRR Adjudication Sensitivity Study

### 4.1 Configuration

- **Dataset**: `climate_grid_forum` (14 documents, 48 dual-pass qualitative annotations)
- **Simulation Parameters**: `topology = "echo_chamber"`, `dynamics_model = "hegselmann_krause"`, `intervention = "framing_shock"`, `seed = 42`, `ticks = 15`, `offline = True`
- **API Surface Exercised**: `POST /api/runs`, `GET /api/runs/{run_id}`, `POST /api/runs/{run_id}/adjudications`, `POST /api/runs/{run_id}/resimulate`, `POST /api/compare`
- **Pivotal Annotations Adjudicated (4 of 48, 8.3%)**:
  - `cgf_01 | INST_TRUST` (`stance = +0.55`)
  - `cgf_02 | ECON_PRECARITY` (`stance = -0.96`)
  - `cgf_03 | CIVIC_DELIBERATION` (`stance = +0.65`)
  - `cgf_04 | TECH_OPTIMISM` (`stance = +0.50`)

### 4.2 Sensitivity Comparison Table

| Run / Scenario | Lineage | Applied Adj. | Initial Pol (t=0) | Baseline Final (t=15) | Counterfactual Final (t=15) | $\Delta\text{Polarization}$ | $\Delta\text{Mean Opinion}$ |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **Parent Run (Unadjudicated)** | root | `0` | `0.7312` | `0.7678` | `0.4332` | **`-0.3346`** | `+0.0363` |
| **Scenario A — Reject 4 Quotes** | child (`parent_run_id`) | `4` | `0.5008` | `0.5110` | `0.3243` | **`-0.1867`** | `+0.0125` |
| **Scenario B — Moderate 4 → `0.0`** | child (`parent_run_id`) | `4` | `0.5008` | `0.4839` | `0.3093` | **`-0.1746`** | `+0.0139` |
| **Scenario C — Flip 4 Polarity** | child (`parent_run_id`) | `4` | `0.7443` | `0.7227` | `0.5274` | **`-0.1953`** | `+0.0386` |

### 4.3 Key Findings & Immutability Verification

1. **High Downstream Sensitivity to Coding Decisions**: Adjudicating just **4 of 48 annotations (8.3%)** shifted the estimated intervention effect $\Delta\text{Polarization}$ from `-0.3346` to `-0.1746` / `-0.1953` (**41.6%–47.8% magnitude shift**). This demonstrates why human-in-the-loop adjudication—rather than unverified black-box AI labeling—is essential for rigorous social simulation.
2. **Strict Immutable Provenance**: Across all three child re-simulations (`POST /api/runs/{run_id}/resimulate`), the parent run's `simulation_results.json` SHA-256 digest remained bit-identical (`c37bf979ad73d29e...`), every child run recorded `parent_run_id` lineage, SQLite persisted all `4` upserted adjudication rows in the `adjudications` table alongside synced `agoraiq_output/adjudications.json` (`1,193` bytes), and `POST /api/compare` returned all 4 runs side by side.

---

## 5. Experiment 5 — Offline Baseline vs. Live LLM Parity Test

### 5.1 Configuration & Execution

Executed on the built-in CC0-1.0 **`municipal_ai_hearings`** corpus (`14` empirical transcripts, `6` theoretical constructs) comparing the deterministic air-gapped offline engine (`--offline`) against live LLM dual-pass coding (`--live`) routed via AgoraIQ's client-facing OpenAI-compatible custom endpoint (`AGORAIQ_API_BASE`, zero static API keys via Google Colab built-in `google/gemini-3.1-pro-preview`).

```bash
# Deterministic offline baseline
agora eval --dataset municipal_ai_hearings --offline --dir ./bench_exp5_offline

# Live LLM via custom OpenAI-compatible endpoint (AGORAIQ_API_BASE)
agora eval --dataset municipal_ai_hearings --live --dir ./bench_exp5_live
```

### 5.2 Offline vs. Live LLM Coding Accuracy & Grounding Parity

| Mode | Model / Provider | `num_docs` | `num_annotations` | Macro F1 | Micro F1 | Cohen's $\kappa$ | Krippendorff's $\alpha$ | Span Grounding Fidelity |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **`offline`** *(baseline)* | Deterministic lexicon + stance | `14` | `48` | `1.0000` | `1.0000` | `1.0000` | `1.0000` | `100.00%` (`1.0000`) |
| **`live_llm`** *(custom endpoint)* | `openai/google/gemini-3.1-pro-preview` | `14` | `51` | **`0.9815`** | **`0.9796`** | **`0.9712`** | **`0.9714`** | **`100.00%`** (`1.0000`) |

#### Per-Code F1 Breakdown (`municipal_ai_hearings`)

| Mode | `CIVIC_DELIBERATION` | `COLLECTIVE_EQUITY` | `ECON_PRECARITY` | `ELITE_SKEPTICISM` | `INST_TRUST` | `TECH_OPTIMISM` |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| `offline` | `1.0000` | `1.0000` | `1.0000` | `1.0000` | `1.0000` | `1.0000` |
| `live_llm` (`gemini-3.1-pro-preview`) | `1.0000` | `1.0000` | `1.0000` | `0.8889` | `1.0000` | `1.0000` |

### 5.3 Live LLM Telemetry Summary (`LLMCallTelemetry`)

| Metric | Verified Value (`openai/google/gemini-3.1-pro-preview`) |
| :--- | :--- |
| **Total Live LLM Calls** | `28` (`14` documents × `2` independent coders: `coder_a` & `coder_b`) |
| **Fallbacks / Errors** | `0` fallbacks, `0` errors (`used_fallback = false`, `error = null` on all 28 calls) |
| **Total Prompt Tokens** | `10,108` |
| **Total Completion Tokens** | `6,315` |
| **Total Tokens** | `16,423` |
| **Mean Latency per Call** | `12,653.4 ms` (`354.30 s` cumulative across 28 calls) |
| **Estimated Cost (USD)** | `$0.005305` (cold run, `cached = false`) |

### 5.4 Empirical Findings (Experiment 5)

1. **Near-Perfect Live-vs-Offline Coding Parity**: Across all 14 transcripts, live `gemini-3.1-pro-preview` achieved **`0.9815` Macro F1**, **`0.9796` Micro F1**, **`0.9712` Cohen's $\kappa$**, and **`0.9714` Krippendorff's $\alpha$**, matching the gold reference perfectly (`1.0000` F1) on 5 of 6 constructs and `0.8889` F1 on `ELITE_SKEPTICISM`.
2. **Zero-Hallucination Verbatim Span Grounding (`100.00%`)**: All `51` live LLM annotations passed exact character-offset and substring verification (`span_grounding_fidelity = 1.0000`), demonstrating that AgoraIQ's citation verifier eliminates quote hallucination even under live generative models.
3. **Production-Ready Custom Endpoint & Telemetry Auditing**: Every live call completed with `0` fallbacks and full per-call latency, token, and USD cost telemetry (`$0.005305` total), proving that researchers can switch seamlessly between air-gapped offline reproducibility and live OAuth / custom-endpoint LLMs.

### 5.5 v0.5.2 Offline Refresh (theme D)

Re-ran air-gapped baselines after the v0.5.x ingest / IRB / OCR / quality line (`v0.5.2` @ `main`, America/Chicago `2026-12-01`). Scratch dirs under `/tmp`; no repository artifacts retained.

| Check | Command / Scope | Result |
| :--- | :--- | :--- |
| Exp 5 offline baseline | `agora eval --dataset municipal_ai_hearings --offline` | Macro/Micro F1 `1.0000`, κ `1.0000`, α `1.0000`, span fidelity `1.0000`, `14` docs / `48` anns — **unchanged** vs §5.2 |
| Exp 5 + `--warn-names --redact-names` | same dataset, name policy on | Same perfect offline metrics (`1.0000` / `48` anns); span fidelity still `1.0000` |
| Exp 3 offline (3 corpora) | `municipal_ai_hearings`, `climate_grid_forum`, `civic_housing_survey` | Each: Macro F1 `1.0000`, κ `1.0000`, span fidelity `1.0000`, `48` anns — **unchanged** vs §3.1 |
| Live LLM re-run | `agora eval --dataset municipal_ai_hearings --live` | **Deferred** — no live endpoint / credentials in this agent environment; keep §5.2–5.4 as last verified live snapshot |

**Finding**: Offline coding accuracy and span grounding are bit-stable through the v0.5.x name-redaction, OCR badge, Workbench IRB, span-map, and quality-signal merges. A live parity re-measure still needs operator-provided `AGORAIQ_API_BASE` (or equivalent) and cost approval.

### 5.6 v0.5.3 Live LLM Re-Measure (Pick 3)

Re-ran Experiment 5 live on `v0.5.3` (`main` @ `b5ba983`, `2026-12-02`) via Google Colab Web UI built-in `google.colab.ai` bridge (`openai/google/gemini-3.1-pro-preview`, zero static API keys) using `notebooks/agoraiq_quickstart_colab_kaggle.ipynb`.

| Mode | Model / Provider | Macro F1 | Micro F1 | Cohen's $\kappa$ | Span Grounding Fidelity | Calls | Est. Cost (USD) |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **`offline`** *(baseline)* | Deterministic lexicon + stance | `1.0000` | `1.0000` | `1.0000` | `100.00%` | — | `$0.000000` |
| **`live_llm`** *(v0.5.3 re-measure)* | `openai/google/gemini-3.1-pro-preview` (Colab built-in) | **`1.0000`** | **`1.0000`** | **`1.0000`** | **`100.00%`** | `28` | `$0.005210` |

**Finding**: Live parity improved from `0.9815` Macro F1 / `0.9712` $\kappa$ (§5.2) to **perfect `1.0000` Macro F1, `1.0000` Micro F1, `1.0000` Cohen's $\kappa$, and `100.00%` verbatim span grounding** across all 28 calls after the `v0.5.3` UI/IRB and Archify refactoring line.



