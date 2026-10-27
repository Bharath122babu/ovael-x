"""Stable execution types and shared cooperative deadline context."""

from __future__ import annotations

from contextvars import ContextVar
from time import monotonic
from dataclasses import dataclass
from typing import Generic, TypeVar
from pydantic import BaseModel, ConfigDict, Field


T = TypeVar("T")


WORKER_DEADLINE: ContextVar[float | None] = ContextVar('ovael_worker_deadline',default=None)


def time_left() -> float | None:
    deadline = WORKER_DEADLINE.get()
    return None if deadline is None else max(0.0, deadline - monotonic())

@dataclass(frozen=True, slots=True)
class WorkerManifest:
    worker_id: str
    parent_decision_id: str
    role: str
    user_id: str
    subject_id: str
    course_id: str | None
    concept_id: str
    objective: str
    language: str
    source_policy: str
    tools: tuple[str, ...]
    model_call_cap: int
    timeout_seconds: float
    permissions: tuple[str, ...] = ("read_scoped_sources", "propose_artifact")
    delegation_depth: int = 1


@dataclass(slots=True)
class WorkerOutcome(Generic[T]):
    value: T
    trace: dict


class HarnessError(ValueError):
    pass


class Draft(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    markdown: str = Field(min_length=1,max_length=8000)
    citations: list[str] = Field(min_length=1,max_length=6)


class Review(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    supported: bool
    issues: list[str] = Field(max_length=8)
    codes: list[str] = Field(default_factory=list, max_length=8)
