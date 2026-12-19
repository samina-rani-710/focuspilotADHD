"""Deterministic schedule generation with breaks. No LLM calls."""
from __future__ import annotations

from datetime import datetime, timedelta

from focuspilot.models import ACTIVE, Block, BlockKind, Energy, Prefs, Task

LOW_ENERGY_FOCUS_CAP = 15


def effective_focus(prefs: Prefs) -> int:
    """Shorter focus intervals when the user reports low energy."""
    if prefs.energy == Energy.LOW:
        return min(prefs.focus_min, LOW_ENERGY_FOCUS_CAP)
    return prefs.focus_min


def _items(task: Task) -> list[tuple[int | None, str, int]]:
    if not task.steps:
        return [(None, task.title, task.est_minutes)]
    return [(i, s.text, s.minutes) for i, s in enumerate(task.steps) if s.status in ACTIVE]


def build_schedule(
    ranked: list[Task], start: datetime, prefs: Prefs
) -> tuple[list[Block], list[Task]]:
    """Pack tasks in rank order into the available time.

    Returns (blocks, carried_over): blocks never overlap and total
    focus+break minutes never exceed ``prefs.available_minutes``; tasks
    that did not fully fit are carried over.
    """
    budget = prefs.available_minutes
    focus = effective_focus(prefs)
    blocks: list[Block] = []
    carried: list[Task] = []
    cursor, since_break = start, 0

    def add(minutes: int, kind: BlockKind, task: Task | None, idx: int | None, label: str) -> None:
        nonlocal cursor
        end = cursor + timedelta(minutes=minutes)
        blocks.append(Block(start=cursor, end=end, kind=kind,
                            task_id=task.id if task else None, step_index=idx, label=label))
        cursor = end

    for task in ranked:
        fully = True
        for idx, label, minutes in _items(task):
            remaining = minutes
            while remaining > 0:
                if budget <= 0:
                    break
                if since_break >= focus:
                    if budget <= prefs.break_min:
                        budget = 0
                        break
                    add(prefs.break_min, BlockKind.BREAK, None, None, "Break")
                    budget -= prefs.break_min
                    since_break = 0
                chunk = min(remaining, focus - since_break, budget)
                add(chunk, BlockKind.FOCUS, task, idx, label)
                remaining -= chunk
                since_break += chunk
                budget -= chunk
            if remaining > 0:
                fully = False
                break
        if not fully:
            carried.append(task)
    return blocks, carried
