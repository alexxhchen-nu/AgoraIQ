# AgoraIQ v0.4.0 — Benchmark Protocols & Canonical Use Cases

> Practical evaluation protocols and real-world Computational Social Science (CSS) use cases for stress-testing **AgoraIQ** against the methodological gaps of first-generation AI cognitive / role-play tools (such as NeurIQ).

Every protocol below is **100% reproducible offline** out of the box (zero API keys, deterministic seeds) and can also be switched to live LLMs (`--live`) when an API key is configured.

> **Empirical Results**: Verified offline benchmark results for Experiments 2 & 3 are compiled in [Empirical Benchmark Results (`docs/benchmark-results.md`)](./benchmark-results.md).

---

## 1. Grounded vs. Ungrounded Persona Ablation (Multi-Seed Factorial Sweep)

- **Plain-Language Goal**: Prove empirically how much difference it makes to compile virtual participants from real interview transcripts versus inventing random/prompt-only personas.
- **What It Tests**: Multi-seed stability, mean $\Delta\text{Polarization}$, sample standard deviation, and 95% confidence intervals across grounded vs. ungrounded populations, multiple topologies, and multiple opinion dynamics models.
- **How to Run**:
  ```bash
  agora ablate \
    --dataset municipal_ai_hearings \
    --dir ./bench_exp1_ablation \
    --seeds 42,43,44,45,46 \
    --topologies echo_chamber,watts_strogatz \
    --dynamics hegselmann_krause,backfire_polarization \
    --interventions framing_shock,bridge_tie_injection \
    --include-ungrounded \
    --ticks 15
  ```
- **Primary Artifacts**: `bench_exp1_ablation/agoraiq_output/ablation_results.json` (plus interactive 95% CI error-bar charts & topology × dynamics heatmaps in `explorer.html` and `agora serve`).

---

## 2. Public Policy Deliberation & Backfire Stress Test

- **Plain-Language Goal**: Simulate a real public debate (municipal AI hearings, climate grid transition, or civic housing zoning) and test whether a communication or network intervention reduces polarization—or triggers a backfire effect.
- **What It Tests**: Paired Baseline World vs. Counterfactual Treatment World under identical random seeds (`--seed`), across 4 pluggable dynamics models (`hegselmann_krause`, `deffuant_weisbuch`, `friedkin_johnsen`, `backfire_polarization`) and 4 intervention strategies (`framing_shock`, `bridge_tie_injection`, `hub_inoculation`, `norm_broadcast`).
- **How to Run**:
  ```bash
  agora run "Test bridge-tie injection under backfire polarization on civic housing survey" \
    --dir ./bench_exp2_policy \
    --dataset civic_housing_survey \
    --topology echo_chamber \
    --dynamics backfire_polarization \
    --intervention bridge_tie_injection \
    --duration-ticks 3 \
    --rewire-bridges 4 \
    --seed 42 \
    --ticks 15 \
    --yes
  ```
- **Interactive Sandbox**: Launch `agora serve --workspace ./bench_exp2_policy`, open **Twin-World Observatory & Live Sandbox**, and adjust dynamics, intervention, shock tick, and bridge rewiring live via `/api/simulate/preview`.
- **Primary Artifacts**: `simulation_results.json`, `explorer.html`, `replication_report.md`.

---

## 3. Automated Qualitative Coding Accuracy & Inter-Coder Reliability (IRR) Benchmark

- **Plain-Language Goal**: Measure how accurately and consistently AgoraIQ labels qualitative transcripts compared to gold-standard human codes—and verify that every label cites an exact verbatim quote.
- **What It Tests**: Macro/Micro/Per-Code F1, Cohen's $\kappa$, Krippendorff's $\alpha$, Stance MAE, and exact character-span grounding fidelity (`0 <= start_char < end_char`) across all 3 built-in CC0 datasets (`municipal_ai_hearings`, `climate_grid_forum`, `civic_housing_survey`), custom JSON codebooks (`--codebook`), or grounded-theory inductive discovery (`--inductive`).
- **How to Run**:
  ```bash
  # Default deductive coding evaluation
  agora eval --dataset municipal_ai_hearings --dir ./bench_exp3_eval_ai
  agora eval --dataset climate_grid_forum --dir ./bench_exp3_eval_climate
  agora eval --dataset civic_housing_survey --dir ./bench_exp3_eval_housing

  # Inductive theme discovery evaluation
  agora eval --dataset civic_housing_survey --inductive --dir ./bench_exp3_inductive
  ```
- **Primary Artifacts**: `evaluation_report.json` + SQLite `experiment_runs` provenance entry.

---

## 4. Human-in-the-Loop IRR Adjudication Sensitivity Study

- **Plain-Language Goal**: Test how human researcher adjudication of Coder A vs. Coder B disagreements changes downstream agent compilation and polarization trajectories—without ever mutating the original run.
- **What It Tests**: End-to-end human-in-the-loop qualitative workflow, SQLite `adjudications` persistence, synced `adjudications.json`, and immutable `parent_run_id` child-run re-simulation.
- **How to Run**:
  1. Run a baseline study:
     ```bash
     agora demo --dataset climate_grid_forum --dir ./bench_exp4_adjudication --yes
     ```
  2. Start the local workbench:
     ```bash
     agora serve --workspace ./bench_exp4_adjudication
     ```
  3. Open **4. IRR Adjudication Queue**, review highlighted verbatim disagreements between Coder A and Coder B, save adjudication decisions, and click **Re-compile & Re-simulate**.
  4. Open **5. Ablation, Eval & Compare Lab** to compare the original parent run against the adjudicated child run side by side.
- **Primary Artifacts**: `adjudications.json`, SQLite `adjudications` table, linked child run with `parent_run_id`.

---

## 5. Offline Air-Gapped Baseline vs. Live LLM Deliberation Parity Test

- **Plain-Language Goal**: Compare AgoraIQ's deterministic zero-API offline engine against live LLM-backed coding and deliberation turns under the exact same corpus and random seed.
- **What It Tests**: Reproducibility, $\Delta\text{Polarization}$ & $\Delta\text{Frame Salience}$ parity, token/latency/cost telemetry (`LLMCallTelemetry`), disk/memory caching, and outbound recursive PII redaction.
- **How to Run**:
  ```bash
  # 1. Deterministic offline baseline
  agora eval --dataset municipal_ai_hearings --offline --dir ./bench_exp5_offline

  # 2a. Live LLM via standard API key (GEMINI_API_KEY / OPENAI_API_KEY / ANTHROPIC_API_KEY)
  agora eval --dataset municipal_ai_hearings --live --dir ./bench_exp5_live

  # 2b. Live LLM via local OAuth gateway / CPA / pear / custom OpenAI-compatible endpoint
  export AGORAIQ_API_BASE="http://127.0.0.1:8317/v1"
  export AGORAIQ_OAUTH_TOKEN="optional-bearer-token"   # optional for no-auth local proxies
  export AGORAIQ_MODEL="openai/gemini-2.5-flash"       # optional model override
  agora eval --dataset municipal_ai_hearings --live --dir ./bench_exp5_oauth_proxy

  # 2c. Live LLM via Google OAuth / Application Default Credentials (Vertex AI)
  gcloud auth application-default login
  export GOOGLE_APPLICATION_CREDENTIALS="$HOME/.config/gcloud/application_default_credentials.json"
  agora eval --dataset municipal_ai_hearings --live --dir ./bench_exp5_google_oauth
  ```
- **Primary Artifacts**: `evaluation_report.json` (including `llm_telemetry` token, latency, and cache-hit metrics).

---

## 6. IRB Privacy Redaction, Zero-CDN Air-Gap & Adversarial Hardening Suite

- **Plain-Language Goal**: Verify that raw fieldwork files are never altered, personal identifiers (emails, phone numbers, SSNs/IDs) never leak into outputs or LLM prompts, exported HTML has zero external network calls or XSS vectors, and local workbench APIs block path-traversal or symlink-escape attacks.
- **What It Tests**: Automated 5-tier E2E and white-box adversarial verification (449 tests across unit, integration, Tier 1–5 E2E, and multi-viewport Light/Dark Playwright browser audits).
- **How to Run**:
  ```bash
  CI=true python3 -m pytest --cov=src/agoraiq --cov-fail-under=90
  ```
- **Primary Artifacts**: Full pytest coverage report, Playwright zero-console-error & zero-overflow verification across `1440x900` desktop and `390x844` mobile in Light and Dark themes.
