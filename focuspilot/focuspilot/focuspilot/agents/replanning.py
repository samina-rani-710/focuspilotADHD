"""Replanning Agent: recompute priorities and the schedule, and explain why."""
from __future__ import annotations

from datetime import datetime

from focuspilot.agents.action import remaining_minutes
from focuspilot.core.replanner import replan
from focuspilot.db import Repo
from focuspilot.models import ReplanSummary


class ReplanningAgent:
    def __init__(self, repo: Repo) -> None:
        self.repo = repo

    def run(self, now: datetime, plan_start: datetime, behind: bool) -> ReplanSummary:
        prefs, tasks = self.repo.get_prefs(), self.repo.get_tasks()
        left = prefs.model_copy(
            update={"available_minutes": remaining_minutes(prefs, tasks, plan_start, now)})
        blocks, summary = replan(tasks, self.repo.get_blocks(), now, left, behind)
        self.repo.replace_blocks(blocks)
        return summary
