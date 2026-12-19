"""Progress Monitoring Agent: check-ins and status updates."""
from __future__ import annotations

from datetime import datetime
from enum import Enum

from focuspilot.agents.action import ActionAgent
from focuspilot.db import Repo
from focuspilot.models import ACTIVE, BlockKind, Status, Step

MICRO = "Just look at it for 2 minutes, no pressure to do anything yet"


class Signal(str, Enum):
    STARTED = "started"
    DONE = "done"
    STUCK = "stuck"
    BEHIND = "behind"
    SKIPPED = "skipped"


QUESTIONS = {Signal.STARTED: "Have you started?", Signal.DONE: "Did you finish this step?",
             Signal.STUCK: "Are you stuck?", Signal.BEHIND: "Are you behind?",
             Signal.SKIPPED: "Skip this for today?"}


class MonitoringAgent:
    def __init__(self, repo: Repo, action: ActionAgent) -> None:
        self.repo, self.action = repo, action

    def record(self, signal: Signal, task_id: int, step_index: int | None, now: datetime) -> None:
        """Log the check-in and update task/step status accordingly."""
        self.repo.add_checkin(QUESTIONS[signal], signal.value, task_id, now)
        if signal == Signal.STARTED:
            self.repo.set_task_status(task_id, Status.DOING)
        elif signal == Signal.DONE:
            self.action.complete_step(task_id, step_index)
        elif signal == Signal.SKIPPED:
            self.repo.set_task_status(task_id, Status.SKIPPED)
        elif signal == Signal.STUCK:
            self._shrink(task_id, step_index or 0)

    def _shrink(self, task_id: int, idx: int) -> None:
        """Insert a tiny 'just look at it' step before the stuck one."""
        task = self.repo.get_task(task_id)
        steps = list(task.steps) or [Step(text=task.title, minutes=task.est_minutes)]
        if idx < len(steps) and not steps[idx].text.startswith(MICRO):
            steps.insert(idx, Step(text=MICRO, minutes=2))
            self.repo.set_steps(task_id, steps)

    def is_late(self, now: datetime) -> bool:
        """True if a scheduled focus block has ended but its step isn't done."""
        tasks = {t.id: t for t in self.repo.get_tasks()}
        for b in self.repo.get_blocks():
            task = tasks.get(b.task_id)
            if b.kind != BlockKind.FOCUS or b.end >= now or task is None or not task.is_active:
                continue
            if b.step_index is None or (b.step_index < len(task.steps)
                                        and task.steps[b.step_index].status in ACTIVE):
                return True
        return False
