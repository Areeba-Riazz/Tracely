# Tracely

> **Forensics for AI Agents.** *Find the step that actually broke the run, then prove it.*

[![Python 3.11](https://img.shields.io/badge/python-3.11-blue.svg)](https://www.python.org/downloads/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115+-009688.svg)](https://fastapi.tiangolo.com)
[![Tests](https://img.shields.io/badge/pytest-passing-10b981.svg)](tests/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

---

## 1. The Problem

AI agents execute in complex multi-step cycles: decomposing goals, formulating plans, issuing tool calls, parsing environment returns, and synthesizing conclusions. When the final output is incorrect, the visible error is almost never where the breakdown originated. A wrong answer at step 5 is frequently triggered by an undetected contract violation at step 2 or an archived policy document retrieved at step 3.

Today, debugging failed runs requires engineers to manually inspect hundreds of log lines, and teams managing fleets of agents have no systematic way to separate genuine root causes from downstream symptoms or cluster systemic tool failures across thousands of executions. On our 24-variant synthetic test, the single-pass baseline reached 62.5% step accuracy.

---

## 2. What Tracely Does (and Does NOT Do)

### What it does:
1. **Investigates individual failed runs:** Takes an execution trace, isolates suspect steps, and **proves causality through counterfactual replay** by substituting a corrected step and replaying the execution forward.
2. **Deterministic verification:** Outcomes are judged exclusively by strict **deterministic Python checkers**, never by asking an LLM's subjective opinion.
3. **Fleet-wide failure grouping:** Clusters runs across the fleet by verified root cause and isolates an **Unresolved (unverified)** group for human triage.
4. **Regression test synthesis:** Generates copy-pasteable `pytest` test snippets for confirmed causes to prevent regressions.
5. **Empirical transparency:** Built-in benchmarking comparing single-pass baseline attribution with staged replay.

### What it is NOT:
- **Not a production APM:** It is a focused prototype demonstrating replay attribution workflows.
- **Simplified counterfactual replay:** Replay is executed by prompting the model to continue from the patched prefix; it does not re-spin arbitrary Docker agent sandbox environments.
- **No claim of attribution primacy:** Counterfactual replay appears in published research (see [Related Work](#9-related-work--positioning)). Tracely does not claim to be the first.
- **Requires sufficient trace telemetry:** If trace steps or environment facts are missing, the run is flagged as Unresolved.

---

## 3. Architecture & How It Works

```mermaid
flowchart TB
    A["Failed agent run + trace"] --> B["Find candidate failure steps"]
    B --> C["Analyze evidence with open-weight LLM"]
    C --> D["Root-cause hypothesis"]
    D --> E["Counterfactual replay"]
    E -- Task succeeds --> F["Cause confirmed"]
    E -- Task still fails --> G["Reject hypothesis"]
    G -- More candidates remain --> D
    G -- No candidates remain --> H["Unresolved: reported as unverified"]
    F --> I["Cluster causes across runs"] & J["Generate regression test"]
    I --> K["Dashboard: top causes, evidence, suggested fixes"]
    J --> K
    H --> K
```

### Forensic Pipeline Stages:
1. **Stage A (Global Read):** Analyzes the prompt and visible failure to establish incident context.
2. **Stage B (Guided Candidate Search):** Identifies up to 3 suspect steps ordered earliest-first, filtering out deceptive downstream decoys.
3. **Stage C (Cross-Examination - Optional):** Compares overlapping candidates and prunes redundant hypotheses.
4. **Stage D (Counterfactual Replay & Deterministic Check):** Replaces the candidate step with a corrected counterfactual prefix, prompts the agent to continue, and runs a deterministic assertion on the final answer.
5. **Synthesis:** The earliest confirmed candidate is crowned the verified root cause, and an automated regression test is compiled.

---

## 4. Current Status: What Is Done vs. What Is Pending

### What Is Done in this MVP:
- [x] **Core Forensics Engine (`app/engine.py`):** Stages A, B, and D with counterfactual prefix patching and LLM client orchestration.
- [x] **Deterministic Python Checkers (`app/checkers.py`):** Strict verification logic for price caps, policy eligibility, and timezone constraints.
- [x] **High-Density Engineering UI (`static/`):**
  - Interactive trace timeline with step badges and visual markers.
  - **Animated SVG Causal Thread** connecting failure symptoms to verified root causes.
  - Live staged progress checklist (*Reading trace → Proposing candidates → Replaying prefix → Asserting check*).
  - 1-click copyable `pytest` regression tests.
  - Loading banner for server wake-up cold starts.
- [x] **Fleet Overview Dashboard:** 46 synthetic failure runs clustered into verified categories (`bad_tool_output`, `bad_retrieval`, `bad_tool_args`, `wrong_plan`, `misread_result`, and `unresolved`) with an interactive SVG bar chart and drill-down table.
- [x] **Empirical Benchmark (`eval/run_eval.py`):** Code-generated evaluation comparing baseline vs staged replay across 24 variants.
- [x] **Zero-Key Offline Resilience:** Pre-cached verified runs in `data/cache/` so the app works seamlessly even without an API key.
- [x] **Open-Weight Model Integration:** Live model calls supported via hosted open-weight models (Groq `openai/gpt-oss-120b`).
- [x] **Automated Test Suite:** Comprehensive unit and integration tests passing via `pytest`.

### What Is Pending (Next Steps for Production):
- [ ] **OpenTelemetry Ingestion SDK:** A 1-line Python decorator (`@tracely.trace`) to auto-ingest live traces from LangGraph, CrewAI, AutoGen, and LlamaIndex.
- [ ] **Container Sandbox Replay:** Replacing prompt-based continuation with ephemeral micro-VM execution (e2b / Firecracker) to re-run the agent's actual Python code with mocked network fixtures.
- [ ] **Production Fleet Analytics:** Moving from local JSON files to ClickHouse / PostgreSQL to cluster millions of live production traces and send real-time Slack/PagerDuty alerts.
- [ ] **Automated GitHub PR Bot:** Automatically opening Pull Requests in your repository with newly generated regression test suites whenever an incident occurs.
- [ ] **Academic Benchmark Evaluation:** Evaluating Tracely on the ICML 2025 **Who&When** and **TraceElephant** benchmark suites.

---

## 5. Honesty & Transparency Disclosure

Tracely enforces absolute engineering honesty. Simulated and synthetic components are explicitly labeled:

| Component | Status | Description |
|---|---|---|
| **Sample Traces** | Authored | Created with planted faults (`laptop`, `refund`, `meeting`). |
| **Model** | Hosted Open-Weight | An open-weight model (see config) served through a hosted API. |
| **Candidate Search** | Real LLM / Cached | Real LLM calls (or cached real calls with visible badge). |
| **Counterfactual Replay** | Simplified | Simplified LLM-continues-the-trace replay (no real agent is re-run). |
| **Success Check** | **Deterministic Code** | Strict Python assertions; no LLM self-grading. |
| **Fleet Dataset** | Synthetic | 46 seeded runs generated by `scripts/gen_fleet.py`. |
| **Evaluation Metrics** | Code-Computed | Generated directly by `eval/run_eval.py` from 24 synthetic variants. |
| **Regression Tests** | Displayed Only | Synthesized `pytest` code blocks; never executed on host. |

---

## 6. Empirical Evaluation

Benchmarked on 24 synthetic fault-injected variants across three task families (`laptop`, `refund`, `meeting`) using `openai/gpt-oss-120b` on Groq:

| Method | Step Accuracy | Failure-Type Accuracy | Replay-Confirmed Rate | Sample (N) |
|---|---|---|---|---|
| **Single-pass Baseline** | **62.5%** | N/A (unclassified) | **n/a (not tested)** | 24 |
| **Tracely (Staged + Replay)** | **54.2%** | **54.2%** | **100.0%** | 24 |

*Note on evaluation:* Replay-confirmed rate is not accuracy. It is the share of proposed interventions that made the deterministic checker pass, and the replay model is given the correct environment facts. Step accuracy for the staged method (54.2%) was lower than the single-pass baseline (62.5%) on this small test; in the meeting scenario, correcting the plan step also rescued the run, so more than one step was sufficient. The value of the method is verification and an explicit Unresolved outcome, not higher step accuracy. Sample: 24 synthetic variants from 3 scenario templates; results will not generalize without testing on public benchmarks such as Who&When.

---

## 7. Deployment

Tracely is configured for direct deployment on **Render's Free Web Service** tier using the included `render.yaml` blueprint.

### Deploying to Render:
1. Push your repository to GitHub.
2. In [Render Dashboard](https://dashboard.render.com), click **New +** → **Blueprint** (or **Web Service**).
3. Connect your repository. Render will automatically read `render.yaml`:
   - **Runtime:** `Python 3`
   - **Build Command:** `pip install -r requirements.txt`
   - **Start Command:** `uvicorn app.main:app --host 0.0.0.0 --port $PORT --proxy-headers --forwarded-allow-ips="*"`
   - **Health Check Path:** `/api/health`
4. In the Render service dashboard under **Environment**, set `LLM_API_KEY` to your hosted API key (e.g. Groq API key).
5. Deploy. The web app will be available on your `.onrender.com` URL with free HTTPS.

---

## 8. Quickstart & Local Setup

### Installation

```bash
# 1. Clone repository
git clone https://github.com/your-username/tracely.git
cd tracely

# 2. Create virtual environment
python -m venv .venv
source .venv/bin/activate       # On Windows: .venv\Scripts\activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Configure environment (Optional - works offline in cached mode)
cp .env.example .env
# Edit .env and supply LLM_API_KEY (optional for live mode)

# 5. Run automated test suite
pytest

# 6. Start application server
uvicorn app.main:app --host 0.0.0.0 --port 8000 --proxy-headers --forwarded-allow-ips="*"
```

Open `http://localhost:8000` in any browser.

---

## 9. Related Work & Positioning

Failure attribution and replay-based verification already exist in published research (e.g., **AgenTracer**, **CausalFlow**, **Causal Agent Replay**, **REFLECT**, **Who&When**), and Tracely does not claim to be the first:
- **Who&When** (Zhang et al., ICML 2025): Multi-agent attribution benchmark.
- **TraceElephant**: Failure attribution benchmark with replayable environments.
- **AgenTracer**: Counterfactual replay and fault injection.
- **CausalFlow / Causal Agent Replay**: Interventional attribution and repair.
- **REFLECT**: Targeted replay verification.

**Positioning Statement:** *Tracely is a practical, open prototype that builds on published attribution and replay methods, focusing on the team-level workflow: verifying causes per run, grouping them across many failed runs, and turning each confirmed cause into an automated regression test.*

---

## 10. License

MIT License. See [LICENSE](LICENSE) for details.
