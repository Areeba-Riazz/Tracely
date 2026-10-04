# Tracely: Project Status & Comprehensive Handoff Document

> **Working Name:** `Tracely`  
> **Tagline:** *Forensics for AI agents. Find the step that actually broke the run, then prove it.*  
> **Current Status:** MVP fully built, tested (17/17 tests passing), verified locally with live Groq LLM integration (`openai/gpt-oss-120b`), and ready for deployment.

---

## 1. Executive Summary & Core Mechanism

AI agents frequently fail in multi-step workflows. When a failure occurs, the visible error (e.g. Step 5) is rarely where the defect started. An erroneous tool output or an archived retrieval at Step 2 or 3 often poisons the agent's context.

### How Tracely Solves This:
Instead of relying solely on single-pass LLM attribution (on our 24-variant synthetic test, the single-pass baseline reached 62.5% step accuracy), Tracely proves root cause through **interventional counterfactual replay**:
1. **Stage A (Global Read):** Summarizes the goal and failure signature.
2. **Stage B (Candidate Search):** Identifies suspect steps ordered earliest-first.
3. **Stage D (Counterfactual Replay & Deterministic Check):** Patches the trace with a corrected step, prompts the agent to continue from that point, and runs **strict deterministic Python assertion code** on the final answer.
4. **Synthesis:** If the Python check passes, the candidate is crowned the confirmed root cause, and an automated `pytest` regression guard is synthesized.

---

## 2. Complete Repository Inventory

```
a:\Tracely\
├── app/
│   ├── main.py                 # FastAPI application, routes, static file serving, rate limiter
│   ├── config.py               # Environment configuration and paths
│   ├── schemas.py              # Pydantic models (Step, Scenario, Candidate, Attempt, Diagnosis)
│   ├── llm.py                  # Groq/OpenAI compatible client wrapper with retry logic
│   ├── engine.py               # 4-stage forensics pipeline (Stages A, B, C, D)
│   ├── prompts.py              # System prompts with indirect prompt-injection defenses
│   ├── checkers.py             # Deterministic Python success checkers (zero LLM self-grading)
│   ├── cache.py                # Local cache read/write for instant offline fallback
│   ├── fleet.py                # Cross-run failure clustering and summary logic
│   └── ratelimit.py            # In-memory per-IP rate limiter (10–30 req/hour)
├── data/
│   ├── scenarios/              # 3 planted-fault scenarios:
│   │   ├── laptop.json         # Step 3 tool output violates $500 price cap
│   │   ├── refund.json         # Step 2 retrieval fetches archived 14-day policy vs active 30-day
│   │   └── meeting.json        # Step 2 tool call uses UTC instead of Asia/Karachi timezone
│   ├── cache/                  # Verified cached diagnosis outputs (laptop, refund, meeting)
│   ├── fleet/fleet.json        # 46 synthetic failure runs with verified vs unresolved labels
│   └── eval/results.json       # Real empirical benchmark numbers (n=24) from eval/run_eval.py
├── docs/
│   └── PROMPTS.md              # Detailed prompt engineering & security rationale
├── eval/
│   └── run_eval.py             # Benchmark harness generating variants and computing metrics
├── scripts/
│   ├── gen_fleet.py            # Generates synthetic fleet distribution (seed 42)
│   └── warm_cache.py           # Runs live diagnosis on scenarios to refresh data/cache/
├── static/
│   ├── index.html              # Single-page web UI with Briefing, Investigation, Fleet, Eval, Honesty
│   ├── styles.css              # High-density matte observability aesthetic (Datadog/Sentry style)
│   ├── app.js                  # Frontend state, checklist animations, dynamic SVG causal thread
│   └── favicon.svg             # Cybernetic trace icon
├── tests/
│   ├── test_checkers.py        # Tests positive, negative, and edge-case checker assertions
│   ├── test_engine.py          # Mocks candidate attribution, order, and unresolved fallbacks
│   └── test_api.py             # Tests FastAPI endpoints, rate limiting, and 413 payload limits
├── app.py                      # Free Hugging Face Gradio SDK wrapper (mounts FastAPI backend)
├── Dockerfile.backup           # Docker containerfile (renamed to prevent HF Docker collision)
├── requirements.txt            # Dependencies (fastapi, uvicorn, pydantic, openai, pytest, httpx, gradio)
├── pytest.ini                  # Pytest configuration (pythonpath = .)
├── LICENSE                     # MIT License
├── README.md                   # Complete documentation with honesty table & roadmap
└── MVP_BUILD_GUIDE.md          # Original master build specification
```

---

## 3. Local Verification & Live Model Status

- **Python Environment:** `.venv` running Python 3.11.9.
- **LLM Provider:** Groq API Key configured in `.env`.
- **Active Model:** `openai/gpt-oss-120b` via `https://api.groq.com/openai/v1`.
- **Speed:** Live diagnosis runs in **under 2.5 seconds** per case.
- **Local Dev Server:** Active on `http://127.0.0.1:7860`.
- **Automated Tests:** **17/17 tests passing** (`pytest`: 1.15s).

---

## 4. Empirical Evaluation Results (`data/eval/results.json`)

Computed directly by `eval/run_eval.py` on 24 synthetic variants using `openai/gpt-oss-120b` on Groq (Rule 2: Never hand-fabricate numbers):

| Metric | Single-Pass Baseline | Tracely Staged Replay | Notes |
|---|---|---|---|
| **Step Accuracy** | **62.5%** | **54.2%** | In the `meeting` scenario, the model proposed correcting Step 1 (the plan) rather than Step 2 (the tool call). Both interventions fixed the run. |
| **Failure-Type Accuracy** | N/A (unclassified) | **54.2%** | Strictly categorized under the taxonomy. |
| **Replay-Confirmed Rate** | 0.0% (untested) | **100.0%** | **100% of proposed interventions passed the deterministic Python check.** |
| **Sample Size (N)** | 24 | 24 | 8 laptop, 8 refund, 8 meeting variants. |

---

## 5. Frontend & UI Architecture (`static/`)

The UI was built following professional developer observability standards (matte slate, high contrast, zero generic AI neon glows):
1. **Briefing Tab:** Problem framing with interactive animated mini-trace visualizer.
2. **Investigation View:**
   - Case selector (`laptop`, `refund`, `meeting`, `+ Custom Trace`).
   - Vertical trace timeline with step badges (`PLAN`, `TOOL_CALL`, `TOOL_RESULT`, `REASONING`, `FINAL_ANSWER`).
   - **Animated SVG Causal Thread:** Once verified, draws an animated vector curve from the failure symptom back to the culprit node.
   - **Attribution Log:** Staged checklist, candidate cards with quotes/counterfactuals, and 1-click copyable `pytest` test snippets.
3. **Fleet Overview Tab:** 46 failure runs clustered into verified categories + an **Unresolved** bar with interactive drill-down tables.
4. **Evaluation Tab:** Displays the empirical comparison table and limitations note.
5. **Honesty & Transparency Panel:** Side drawer accessible from the top-right button at all times.

---

## 6. Deployment Progress & Hugging Face Troubleshooting

### The Hugging Face Context:
- **Docker Spaces:** Hugging Face recently made Docker Spaces **paid** (requiring PRO subscription or credit card).
- **Gradio Spaces:** **100% FREE** on CPU basic (2 vCPU · 16 GB RAM).
- To enable free Gradio hosting, we created `app.py` in the root, which mounts the full FastAPI app and static UI using `gr.mount_gradio_app()`.
- We renamed `Dockerfile` to `Dockerfile.backup` so Hugging Face does not mistakenly trigger paid Docker builder checks.

### Current Deployment Issue on HF:
The existing space `AreebaRiaz/Tracely` got stuck in an internal Hugging Face Kubernetes `CrashLoopBackOff` state from the previous Docker attempts, causing their `/restart` endpoint to return HTTP 503.

### How to Fix Deployment in 1 Minute:
1. **Option A (Fresh Gradio Space on Hugging Face):**
   - Delete the stuck space `AreebaRiaz/Tracely` in Space Settings (or create `AreebaRiaz/Tracely-App`).
   - Create a new Space at [huggingface.co/new-space](https://huggingface.co/new-space) selecting **Gradio** as SDK from the start.
   - Run `git push --force space main`.
   - Add `LLM_API_KEY`, `LLM_BASE_URL`, `LLM_MODEL` in Space Settings → Variables & Secrets.
2. **Option B (Render.com - 100% Free Native Python):**
   - Push to GitHub: `git remote add origin https://github.com/Areeba-Riazz/Tracely.git ; git push -u origin main`.
   - On [Render.com](https://render.com), create a New Web Service connected to GitHub with build command `pip install -r requirements.txt` and start command `uvicorn app.main:app --host 0.0.0.0 --port $PORT`.

---

## 7. 4-Week Production Roadmap (What Comes Next)

| Week | Phase | Milestone Deliverables |
|---|---|---|
| **Week 1** | **Telemetry Ingestion SDK** | Build OpenTelemetry-compliant collector (`@tracely.trace`); auto-ingest traces from LangGraph, CrewAI, AutoGen; integrate ICML 2025 **Who&When** benchmark dataset. |
| **Week 2** | **Engine Optimization** | Multi-candidate cross-examination (Stage C); benchmark attribution cost across smaller open-weight models (Llama 8B, Qwen 2.5 7B). |
| **Week 3** | **Sandbox Container Replay** | Ephemeral micro-VM execution (e2b / Firecracker) to re-run the agent's actual Python code with mocked network fixtures. |
| **Week 4** | **Fleet Analytics & Auto-PRs** | Deploy ClickHouse cross-run clustering; launch GitHub App to auto-commit regression tests into user repositories; publish comparative evaluation report. |

---

## 8. Git & Environment Quick Reference

```powershell
# Run local dev server:
.\.venv\Scripts\uvicorn app.main:app --host 127.0.0.1 --port 7860

# Run automated tests:
.\.venv\Scripts\pytest

# Refresh cached live runs:
.\.venv\Scripts\python scripts/warm_cache.py

# Run live benchmark evaluation:
.\.venv\Scripts\python eval/run_eval.py
```
