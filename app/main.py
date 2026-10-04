"""FastAPI app: UI, JSON API, rate limit, cache fallback."""

from __future__ import annotations

import json
import logging

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from . import cache, config, fleet
from .checkers import check_substring
from .engine import diagnose, load_scenario, list_scenarios, run_pipeline, stage_a, stage_b
from .llm import LLMClient, LLMError
from .ratelimit import RateLimiter
from .schemas import (
    Attempt,
    CustomTraceRequest,
    Diagnosis,
    Scenario,
    ScenarioListItem,
    ScenarioPublic,
)

logger = logging.getLogger(__name__)

app = FastAPI(title=config.PRODUCT_NAME, docs_url=None, redoc_url=None)
limiter = RateLimiter()
STATIC_DIR = config.ROOT / "static"
if STATIC_DIR.exists():
    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


@app.middleware("http")
async def limit_body_size(request: Request, call_next):
    length = request.headers.get("content-length")
    if length and length.isdigit() and int(length) > config.MAX_BODY_BYTES:
        return JSONResponse({"detail": "Request body too large."}, status_code=413)
    return await call_next(request)


@app.get("/")
def index():
    index_path = STATIC_DIR / "index.html"
    if not index_path.exists():
        return JSONResponse({"status": "ok", "ui": "not built yet"})
    return FileResponse(index_path)


@app.get("/api/health")
def health():
    return {
        "status": "ok",
        "llm": "live" if config.llm_configured() else "fallback",
    }


@app.get("/api/config")
def api_config():
    return {
        "product_name": config.PRODUCT_NAME,
        "model": config.LLM_MODEL,
        "enable_cross_examination": config.ENABLE_CROSS_EXAMINATION,
        "rate_limit_per_hour": config.RATE_LIMIT_PER_HOUR,
        "llm_configured": config.llm_configured(),
    }


@app.get("/api/scenarios")
def api_scenarios():
    items = [
        ScenarioListItem(
            id=s.id,
            title=s.title,
            task=s.task,
            failure_summary=s.failure_summary,
        )
        for s in list_scenarios()
    ]
    return [i.model_dump() for i in items]


@app.get("/api/scenarios/{scenario_id}")
def api_scenario(scenario_id: str):
    try:
        scenario = load_scenario(scenario_id)
    except FileNotFoundError:
        return JSONResponse({"detail": "Unknown scenario."}, status_code=404)
    public = ScenarioPublic(
        id=scenario.id,
        title=scenario.title,
        task=scenario.task,
        failure_summary=scenario.failure_summary,
        steps=scenario.steps,
        world_facts=scenario.world_facts,
        checker=scenario.checker,
    )
    payload = public.model_dump()
    assert "true_root_step" not in payload
    return payload


def _client_ip(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


@app.post("/api/diagnose/custom")
def api_diagnose_custom(body: CustomTraceRequest, request: Request):
    raw = body.model_dump_json()
    if len(raw.encode("utf-8")) > config.MAX_BODY_BYTES:
        return JSONResponse({"detail": "Request body too large."}, status_code=413)

    failure = body.failure_summary or "The agent produced an incorrect or incomplete final answer."
    scenario = Scenario(
        id="custom",
        title="Custom trace",
        task=body.task,
        failure_summary=failure,
        steps=body.steps,
        world_facts=body.world_facts or "No environment facts were provided.",
        checker="check_laptop",
        true_root_step=0,
        true_failure_type="unknown",
    )
    llm = LLMClient()
    if not llm.available:
        return JSONResponse(
            {
                "detail": "Custom traces require a live model. Cached sample cases are available without a key.",
            },
            status_code=503,
        )
    if not limiter.allow(_client_ip(request)):
        return JSONResponse(
            {"detail": "Live rate limit reached. Try again later."},
            status_code=429,
        )

    try:
        if not (body.expected_answer and body.expected_answer.strip()):
            summary = stage_a(llm, scenario)
            candidates = stage_b(llm, scenario, summary)
            attempts = [
                Attempt(
                    candidate=cand,
                    replay_answer="Unverified: no success criterion available.",
                    checker_passed=False,
                    verdict="rejected",
                )
                for cand in candidates
            ]
            diagnosis = Diagnosis(
                scenario_id="custom",
                mode="live",
                summary=summary,
                attempts=attempts,
                root_cause=None,
                also_sufficient=[],
                regression_test="",
                suggested_fix="",
                limitations=[
                    "Unverified: no success criterion available.",
                    "Custom traces have no planted ground truth and no deterministic checker unless you supply an expected answer.",
                    "Replay was skipped because there is nothing to confirm against.",
                ],
                events=[
                    "Reading trace",
                    "Searching candidates",
                    "Unverified: no success criterion available.",
                ],
            )
            return JSONResponse(diagnosis.model_dump())

        diagnosis = run_pipeline(
            scenario,
            llm,
            mode="live",
            checker_fn=check_substring(body.expected_answer),
        )
        diagnosis.limitations.append(
            "Custom expected-answer check is a simple substring match, not a scenario-specific checker."
        )
        return JSONResponse(diagnosis.model_dump())
    except LLMError as exc:
        return JSONResponse({"detail": str(exc)}, status_code=502)


@app.post("/api/diagnose/{scenario_id}")
def api_diagnose(scenario_id: str, request: Request, mode: str = "live"):
    if mode not in ("live", "cached"):
        return JSONResponse({"detail": "mode must be live or cached."}, status_code=400)
    try:
        load_scenario(scenario_id)
    except FileNotFoundError:
        return JSONResponse({"detail": "Unknown scenario."}, status_code=404)

    if mode == "cached" or not config.llm_configured():
        cached = cache.load_cached(scenario_id)
        if cached:
            return JSONResponse(cached.model_dump())
        return JSONResponse({"detail": "No cached result for this case."}, status_code=404)

    ip = _client_ip(request)
    if mode == "live" and not limiter.allow(ip):
        cached = cache.load_cached(scenario_id)
        if cached:
            extra = list(cached.limitations)
            extra.append("Live rate limit reached (10/hour). Showing a cached result.")
            return JSONResponse(cached.model_copy(update={"limitations": extra}).model_dump())
        return JSONResponse(
            {
                "detail": "Live rate limit reached. Try cached mode, or wait before running live again.",
            },
            status_code=429,
        )

    try:
        result = diagnose(scenario_id, mode="live")
        return JSONResponse(result.model_dump())
    except Exception:
        logger.exception("diagnose failed")
        cached = cache.load_cached(scenario_id)
        if cached:
            extra = list(cached.limitations)
            extra.append("Live call failed; showing a cached result.")
            return JSONResponse(cached.model_copy(update={"limitations": extra}).model_dump())
        return JSONResponse({"detail": "Diagnosis failed and no cache is available."}, status_code=503)


@app.get("/api/fleet")
def api_fleet():
    return fleet.summarize()


@app.get("/api/fleet/runs")
def api_fleet_runs(cause: str = "unresolved"):
    return {"cause": cause, "synthetic": True, "runs": fleet.runs_for_cause(cause)}


@app.get("/api/eval")
def api_eval():
    path = config.EVAL_RESULTS_PATH
    if not path.exists():
        return {"status": "missing", "message": "Evaluation not yet run"}
    return json.loads(path.read_text(encoding="utf-8"))
