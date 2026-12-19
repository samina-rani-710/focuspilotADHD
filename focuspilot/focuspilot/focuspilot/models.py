"""Pydantic data models shared by every layer of FocusPilot."""
from __future__ import annotations

import re
from datetime import datetime
from enum import Enum

from pydantic import BaseModel, Field, field_validator, model_validator

_CTRL = re.compile(r"[\x00-\x08\x0b-\x1f\x7f]")


def _clean(text: str) -> str:
    """Strip control characters and collapse whitespace."""
    return re.sub(r"\s+", " ", _CTRL.sub("", text)).strip()


class Energy(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class Status(str, Enum):
    TODO = "todo"
    DOING = "doing"
    DONE = "done"
    SKIPPED = "skipped"


class BlockKind(str, Enum):
    FOCUS = "focus"
    BREAK = "break"


ACTIVE = (Status.TODO, Status.DOING)


class Step(BaseModel):
    """One small, concrete action inside a task."""

    id: int | None = None
    text: str = Field(min_length=1, max_length=300)
    minutes: int = Field(default=10, ge=1, le=240)
    status: Status = Status.TODO

    @field_validator("text", mode="before")
    @classmethod
    def _text(cls, v: object) -> object:
        return _clean(v) if isinstance(v, str) else v


class Task(BaseModel):
    """A user responsibility, optionally broken into steps."""

    id: int | None = None
    title: str = Field(min_length=1, max_length=200)
    deadline: datetime | None = None
    importance: int = Field(default=3, ge=1, le=5)
    est_minutes: int = Field(default=30, ge=5, le=1440)
    status: Status = Status.TODO
    steps: list[Step] = Field(default_factory=list, max_length=20)

    @field_validator("title", mode="before")
    @classmethod
    def _title(cls, v: object) -> object:
        return _clean(v) if isinstance(v, str) else v

    @property
    def is_active(self) -> bool:
        return self.status in ACTIVE

    @property
    def remaining_minutes(self) -> int:
        """Minutes of work still left on this task."""
        if not self.is_active:
            return 0
        if self.steps:
            return sum(s.minutes for s in self.steps if s.status in ACTIVE)
        return self.est_minutes


class Prefs(BaseModel):
    """User planning preferences for the day."""

    available_minutes: int = Field(default=120, ge=0, le=960)
    energy: Energy = Energy.MEDIUM
    focus_min: int = Field(default=25, ge=5, le=90)
    break_min: int = Field(default=5, ge=1, le=30)


class Block(BaseModel):
    """A scheduled slice of time (focus or break)."""

    start: datetime
    end: datetime
    kind: BlockKind
    task_id: int | None = None
    step_index: int | None = None
    label: str = ""

    @model_validator(mode="after")
    def _order(self) -> "Block":
        if self.end <= self.start:
            raise ValueError("block end must be after start")
        return self

    @property
    def minutes(self) -> int:
        return int((self.end - self.start).total_seconds() // 60)


class ReplanSummary(BaseModel):
    """Plain-language 'what changed and why' for the user."""

    moved_up: list[str] = Field(default_factory=list)
    deferred: list[str] = Field(default_factory=list)
    reasons: list[str] = Field(default_factory=list)
    message: str = ""
