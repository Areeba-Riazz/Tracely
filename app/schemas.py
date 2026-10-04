"""Pydantic models for traces, diagnoses, and LLM JSON shapes."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Step(BaseModel):
    id: int
    type: Literal[
        "plan",
        "tool_call",
        "tool_result",
        "retrieval",
        "reasoning",
        "final_answer",
    ]
    content: str


class Scenario(BaseModel):
    id: str
    title: str
    task: str
    failure_summary: str
    steps: list[Step]
    world_facts: str
    checker: str
    true_root_step: int
    true_failure_type: str


class Candidate(BaseModel):
    step: int
    failure_type: Literal[
        "wrong_plan",
        "wrong_tool",
        "bad_tool_args",
        "bad_tool_output",
        "bad_retrieval",
        "misread_result",
        "ignored_instruction",
        "hallucination",
    ]
    evidence: str
    corrected_content: str
    confidence: Literal["low", "medium", "high"]


class Attempt(BaseModel):
    candidate: Candidate
    replay_answer: str
    checker_passed: bool
    verdict: Literal["confirmed", "rejected"]


class Diagnosis(BaseModel):
    scenario_id: str
    mode: Literal["live", "cached"]
    summary: str
    attempts: list[Attempt]
    root_cause: Candidate | None
    also_sufficient: list[int]
    regression_test: str
    suggested_fix: str
    limitations: list[str]
    events: list[str] = Field(default_factory=list)


class ScenarioPublic(BaseModel):
    """Scenario as returned by the API (no ground-truth fields)."""

    id: str
    title: str
    task: str
    failure_summary: str
    steps: list[Step]
    world_facts: str
    checker: str


class ScenarioListItem(BaseModel):
    id: str
    title: str
    task: str
    failure_summary: str


class StageAResult(StrictModel):
    summary: str


class StageBResult(StrictModel):
    candidates: list[Candidate]


class StageCResult(StrictModel):
    keep_step: int
    reason: str


class StageDResult(StrictModel):
    final_answer: str


class ReportResult(StrictModel):
    suggested_fix: str
    regression_test: str


class BaselineResult(StrictModel):
    step: int
    reason: str


class CustomTraceRequest(BaseModel):
    task: str
    steps: list[Step]
    expected_answer: str | None = None
    failure_summary: str = ""
    world_facts: str = ""
