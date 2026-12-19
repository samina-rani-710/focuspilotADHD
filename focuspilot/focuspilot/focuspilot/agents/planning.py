"""Planning Agent: understand input, break tasks down, prioritize."""
from __future__ import annotations

from datetime import datetime

from focuspilot.core.prioritizer import explain_top, rank
from focuspilot.db import Repo
from focuspilot.llm.breakdown import break_down
from focuspilot.llm.client import LLM
from focuspilot.llm.parser import parse_tasks
from focuspilot.models import Energy, Task


class PlanningAgent:
    def __init__(self, repo: Repo, llm: LLM | None) -> None:
        self.repo, self.llm = repo, llm

    def ingest_text(self, text: str, now: datetime) -> list[str]:
        """Parse free text, break each task into steps, store them. Returns friendly notes."""
        tasks, fallback = parse_tasks(text, now, self.llm)
        notes = self.ingest_tasks(tasks)
        if fallback:
            notes.append("The AI helper wasn't available, so I used my built-in planner.")
        return notes

    def ingest_tasks(self, tasks: list[Task]) -> list[str]:
        notes: list[str] = []
        for task in tasks:
            if not task.steps:
                steps, fb = break_down(task, self.llm)
                task = task.model_copy(update={"steps": steps})
                if fb and not notes:
                    notes.append("The AI helper wasn't available, so I used my built-in planner.")
            self.repo.add_task(task)
        return notes

    def ranked(self, now: datetime, energy: Energy) -> list[Task]:
        return rank(self.repo.get_tasks(), now, energy)

    def top_reason(self, now: datetime, energy: Energy) -> str:
        top = self.ranked(now, energy)
        return explain_top(top[0], now, energy) if top else ""
