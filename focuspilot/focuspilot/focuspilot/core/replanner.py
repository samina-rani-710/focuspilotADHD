"""Deterministic replanning with a 'what changed and why' summary."""
from __future__ import annotations

from datetime import datetime

from focuspilot.core.prioritizer import is_overdue, rank
from focuspilot.core.scheduler import build_schedule
from focuspilot.models import Block, BlockKind, Energy, Prefs, ReplanSummary, Status, Task


def _order(blocks: list[Block]) -> list[int]:
    seen: list[int] = []
    for b in blocks:
        if b.kind == BlockKind.FOCUS and b.task_id is not None and b.task_id not in seen:
            seen.append(b.task_id)
    return seen


def replan(
    tasks: list[Task],
    old_blocks: list[Block],
    now: datetime,
    prefs: Prefs,
    behind: bool = False,
) -> tuple[list[Block], ReplanSummary]:
    """Recompute priorities and the schedule from ``now``.

    ``prefs.available_minutes`` is the time still left today. When the user
    is behind, shorter low-energy sprints are used to make restarting easier.
    """
    use = prefs.model_copy(update={"energy": Energy.LOW}) if behind else prefs
    ranked = rank(tasks, now, use.energy)
    blocks, carried = build_schedule(ranked, now, use)

    old, new = _order(old_blocks), _order(blocks)
    by_id = {t.id: t for t in tasks}
    moved = [by_id[i].title for n, i in enumerate(new)
             if i in by_id and (i not in old or n < old.index(i))]
    scheduled = set(new)
    deferred = [t.title for t in carried if t.id not in scheduled]
    deferred += [t.title for t in tasks if t.status == Status.SKIPPED]

    reasons: list[str] = []
    overdue = [t.title for t in ranked if is_overdue(t, now)]
    if overdue:
        reasons.append(f"{', '.join(overdue)} passed its deadline, so it moved to the front.")
    if behind:
        reasons.append("You said you're behind, so I switched to shorter 15-minute sprints.")
    if deferred:
        reasons.append("Some things didn't fit today. They're parked for later, with no pressure.")
    if not reasons:
        reasons.append("Priorities were re-checked against your remaining time and energy.")

    done = [t.title for t in tasks if t.status == Status.DONE]
    head = f"Nice work finishing {', '.join(done)}. " if done else ""
    message = head + "Here's your updated plan. " + " ".join(reasons)
    return blocks, ReplanSummary(moved_up=moved, deferred=deferred, reasons=reasons, message=message)
