"""Deterministic task prioritization. No LLM calls."""
from __future__ import annotations

from datetime import datetime

from focuspilot.models import Energy, Task

_FAR = datetime.max


def is_overdue(task: Task, now: datetime) -> bool:
    return task.deadline is not None and task.deadline < now


def urgency(task: Task, now: datetime) -> float:
    """0..1; 1.0 when due or overdue, 0.1 when there is no deadline."""
    if task.deadline is None:
        return 0.1
    hours = (task.deadline - now).total_seconds() / 3600
    return 1.0 if hours <= 0 else 1 / (1 + hours / 24)


def score(task: Task, now: datetime, energy: Energy) -> float:
    """Combine urgency, importance, size-vs-energy fit and overdue status."""
    shortness = 1 / (1 + task.remaining_minutes / 60)
    energy_term = {
        Energy.LOW: 0.3 * shortness,
        Energy.MEDIUM: 0.15,
        Energy.HIGH: 0.3 * (1 - shortness),
    }[energy]
    total = 0.45 * urgency(task, now) + 0.3 * task.importance / 5 + energy_term
    if is_overdue(task, now):
        total += 0.5
    return round(total, 6)


def rank(tasks: list[Task], now: datetime, energy: Energy) -> list[Task]:
    """Active tasks, best first. Ties break by deadline, id, then title."""
    active = [t for t in tasks if t.is_active]
    return sorted(
        active,
        key=lambda t: (-score(t, now, energy), t.deadline or _FAR, t.id or 0, t.title),
    )


def explain_top(task: Task, now: datetime, energy: Energy) -> str:
    """One plain, warm sentence on why this task is first."""
    reasons: list[str] = []
    if is_overdue(task, now):
        reasons.append("its deadline has passed, so it needs attention first")
    elif task.deadline is not None:
        days = (task.deadline - now).total_seconds() / 86400
        if days <= 1:
            reasons.append("it's due within a day")
        elif days <= 3:
            reasons.append("it's due in the next few days")
    if task.importance >= 4:
        reasons.append("it matters a lot to you")
    if energy == Energy.LOW and task.remaining_minutes <= 30:
        reasons.append("it's a short one, which suits your energy right now")
    if energy == Energy.HIGH and task.remaining_minutes >= 60:
        reasons.append("you have the energy for a bigger task")
    if not reasons:
        reasons.append("it's the best fit for your time and energy right now")
    return f"\u201c{task.title}\u201d is first because " + " and ".join(reasons[:2]) + "."
