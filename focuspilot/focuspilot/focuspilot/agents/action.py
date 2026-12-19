"""Action Agent: build schedules and apply status changes."""
from __future__ import annotations

from datetime import datetime

from focuspilot.core.prioritizer import rank
from focuspilot.core.scheduler import build_schedule
from focuspilot.db import Repo
from focuspilot.models import ACTIVE, Block, BlockKind, Prefs, Status, Task


def remaining_minutes(prefs: Prefs, tasks: list[Task], plan_start: datetime, now: datetime) -> int:
    """Available time left: total minus the larger of elapsed time and finished work."""
    elapsed = max(0, int((now - plan_start).total_seconds() // 60))
    worked = sum(s.minutes for t in tasks for s in t.steps if s.status == Status.DONE)
    worked += sum(t.est_minutes for t in tasks if t.status == Status.DONE and not t.steps)
    return max(0, prefs.available_minutes - max(elapsed, worked))


class ActionAgent:
    def __init__(self, repo: Repo) -> None:
        self.repo = repo

    def schedule(self, now: datetime, plan_start: datetime) -> tuple[list[Block], list[Task]]:
        """Rank, schedule into the time that's left, and save the blocks."""
        prefs, tasks = self.repo.get_prefs(), self.repo.get_tasks()
        left = prefs.model_copy(
            update={"available_minutes": remaining_minutes(prefs, tasks, plan_start, now)})
        blocks, carried = build_schedule(rank(tasks, now, prefs.energy), now, left)
        self.repo.replace_blocks(blocks)
        return blocks, carried

    def next_block(self) -> Block | None:
        for b in self.repo.get_blocks():
            if b.kind == BlockKind.FOCUS:
                return b
        return None

    def complete_step(self, task_id: int, step_index: int | None) -> None:
        """Mark a step done; the task is done once every step is."""
        task = self.repo.get_task(task_id)
        if step_index is None or not task.steps:
            self.repo.set_task_status(task_id, Status.DONE)
            return
        self.repo.set_step_status(task_id, step_index, Status.DONE)
        if not any(s.status in ACTIVE for s in self.repo.get_task(task_id).steps):
            self.repo.set_task_status(task_id, Status.DONE)
