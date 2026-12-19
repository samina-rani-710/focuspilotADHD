"""Orchestrator: Input -> Plan -> Act -> Monitor -> Replan -> repeat."""
from __future__ import annotations

from datetime import datetime
from enum import Enum

from pydantic import BaseModel

from focuspilot.agents.action import ActionAgent
from focuspilot.agents.monitoring import MonitoringAgent, Signal
from focuspilot.agents.planning import PlanningAgent
from focuspilot.agents.replanning import ReplanningAgent
from focuspilot.db import Repo
from focuspilot.llm.client import LLM
from focuspilot.llm.demo_cache import demo_tasks
from focuspilot.llm.nudges import nudge
from focuspilot.models import Block, Energy, Prefs, ReplanSummary


class State(str, Enum):
    INPUT = "input"
    ACT = "act"
    MONITOR = "monitor"
    REPLAN = "replan"
    DONE = "done"


class NextCard(BaseModel):
    """Everything the 'Do this next' card shows."""

    task_id: int
    step_index: int | None
    task_title: str
    step_text: str
    minutes: int
    why: str
    nudge: str


class FocusPilot:
    """Runs the agent loop; the only object the UI talks to."""

    def __init__(self, repo: Repo | None = None, llm: LLM | None = None) -> None:
        self.repo = repo or Repo()
        self.llm = llm
        self.planning = PlanningAgent(self.repo, llm)
        self.action = ActionAgent(self.repo)
        self.monitoring = MonitoringAgent(self.repo, self.action)
        self.replanning = ReplanningAgent(self.repo)
        self.state = State.INPUT
        self.plan_start: datetime | None = None
        self.summary: ReplanSummary | None = None
        self.notes: list[str] = []

    # Input -> Plan -> Act
    def create_plan(self, text: str, prefs: Prefs, now: datetime) -> bool:
        """Plan from free text. False (with a friendly note) if nothing usable was entered."""
        self.repo.reset()
        self.repo.save_prefs(prefs)
        self.notes = self.planning.ingest_text(text, now)
        if not self.repo.get_tasks():
            self.notes = ["I couldn't find any tasks in that. Try listing one thing per line."]
            self.state = State.INPUT
            return False
        return self._act(now, fresh=True)

    def load_demo(self, now: datetime) -> bool:
        """Golden-demo scenario; works with no API key."""
        self.repo.reset()
        self.repo.save_prefs(Prefs(available_minutes=180, energy=Energy.MEDIUM))
        self.notes = self.planning.ingest_tasks(demo_tasks(now))
        return self._act(now, fresh=True)

    def _act(self, now: datetime, fresh: bool = False) -> bool:
        if fresh:
            self.plan_start, self.summary = now, None
        self.action.schedule(now, self.plan_start)
        self._refresh_state()
        return True

    def _refresh_state(self) -> None:
        tasks = self.repo.get_tasks()
        self.state = State.DONE if not any(t.is_active for t in tasks) else State.ACT

    # Monitor -> Replan
    def respond(self, signal: Signal, now: datetime) -> None:
        """Handle a check-in answer; replan automatically when needed."""
        card = self.card(now)
        if card is None and signal != Signal.BEHIND:
            return
        self.state = State.MONITOR
        if card is not None:
            self.monitoring.record(signal, card.task_id, card.step_index, now)
        if signal in (Signal.BEHIND, Signal.SKIPPED):
            self.state = State.REPLAN
            self.summary = self.replanning.run(now, self.plan_start, behind=True)
            self._refresh_state()
        else:
            self._act(now)

    def tick(self, now: datetime) -> bool:
        """Call on every refresh: replans on its own if a block ran late."""
        if self.plan_start and self.state == State.ACT and self.monitoring.is_late(now):
            self.state = State.REPLAN
            self.summary = self.replanning.run(now, self.plan_start, behind=True)
            self._refresh_state()
            return True
        return False

    # Read side
    def card(self, now: datetime) -> NextCard | None:
        """The one 'Do this next' card, or None if nothing is scheduled."""
        block = self.action.next_block()
        if block is None:
            return None
        task = self.repo.get_task(block.task_id)
        prefs = self.repo.get_prefs()
        first = self.planning.ranked(now, prefs.energy)
        why = self.planning.top_reason(now, prefs.energy) if first and first[0].id == task.id else ""
        minutes = block.minutes
        if block.step_index is not None and block.step_index < len(task.steps):
            minutes = task.steps[block.step_index].minutes
        kind = "stuck" if block.label.startswith("Just look") else \
            "behind" if self.summary else "start"
        return NextCard(task_id=task.id, step_index=block.step_index, task_title=task.title,
                        step_text=block.label, minutes=minutes, why=why,
                        nudge=nudge(kind, task.title, self.llm))

    def blocks(self) -> list[Block]:
        return self.repo.get_blocks()

    def titles(self) -> dict[int, str]:
        return {t.id: t.title for t in self.repo.get_tasks()}
