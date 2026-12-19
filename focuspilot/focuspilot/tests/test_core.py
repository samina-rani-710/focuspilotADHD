"""Unit tests for models, prioritizer, scheduler, replanner and storage."""
from datetime import datetime, timedelta

import pytest
from pydantic import ValidationError

from focuspilot.core.prioritizer import explain_top, rank, score
from focuspilot.core.replanner import replan
from focuspilot.core.scheduler import build_schedule
from focuspilot.db import Repo
from focuspilot.models import BlockKind, Energy, Prefs, Status, Step, Task

NOW = datetime(2026, 12, 19, 9, 0)


def T(i, title="Task", hours=None, imp=3, est=30, **kw):
    dl = NOW + timedelta(hours=hours) if hours is not None else None
    return Task(id=i, title=f"{title} {i}", deadline=dl, importance=imp, est_minutes=est, **kw)


def check_invariants(blocks, prefs):
    assert sum(b.minutes for b in blocks) <= prefs.available_minutes
    for a, b in zip(blocks, blocks[1:]):
        assert a.end <= b.start
    assert not blocks or blocks[-1].kind == BlockKind.FOCUS  # never ends on a break


# ---------- models / validation ----------
def test_empty_title_rejected():
    with pytest.raises(ValidationError):
        Task(title="   ")


def test_very_long_title_rejected():
    with pytest.raises(ValidationError):
        Task(title="x" * 5000)


def test_bounds_rejected():
    with pytest.raises(ValidationError):
        Task(title="a", importance=9)
    with pytest.raises(ValidationError):
        Prefs(available_minutes=-5)


def test_special_chars_cleaned():
    assert Task(title="  Read\x00  \n  'Ünï' <b>; DROP TABLE tasks;--  ").title == \
        "Read 'Ünï' <b>; DROP TABLE tasks;--"


# ---------- prioritizer ----------
def test_empty_and_single():
    assert rank([], NOW, Energy.MEDIUM) == []
    assert [t.id for t in rank([T(1)], NOW, Energy.MEDIUM)] == [1]


def test_done_tasks_excluded():
    assert rank([T(1, status=Status.DONE), T(2)], NOW, Energy.LOW)[0].id == 2


def test_urgent_beats_far():
    r = rank([T(1, hours=200), T(2, hours=10)], NOW, Energy.MEDIUM)
    assert r[0].id == 2


def test_overdue_first():
    r = rank([T(1, hours=5, imp=5), T(2, hours=-30, imp=1)], NOW, Energy.MEDIUM)
    assert r[0].id == 2


def test_identical_deadlines_deterministic():
    tasks = [T(i, hours=24, imp=3) for i in (3, 1, 2)]
    assert [t.id for t in rank(tasks, NOW, Energy.MEDIUM)] == [1, 2, 3]
    assert rank(tasks, NOW, Energy.MEDIUM) == rank(list(reversed(tasks)), NOW, Energy.MEDIUM)


def test_energy_changes_choice():
    short, long_ = T(1, hours=48, est=10), T(2, hours=48, est=240)
    assert rank([long_, short], NOW, Energy.LOW)[0].id == 1
    assert rank([short, long_], NOW, Energy.HIGH)[0].id == 2


def test_twenty_tasks_sorted_by_score():
    tasks = [T(i, hours=i * 7, imp=(i % 5) + 1) for i in range(1, 21)]
    r = rank(tasks, NOW, Energy.MEDIUM)
    s = [score(t, NOW, Energy.MEDIUM) for t in r]
    assert len(r) == 20 and s == sorted(s, reverse=True)


def test_explain_is_one_sentence_with_title():
    msg = explain_top(T(1, hours=-3), NOW, Energy.MEDIUM)
    assert "Task 1" in msg and "deadline has passed" in msg and msg.count(".") == 1
    assert explain_top(T(2), NOW, Energy.MEDIUM).endswith(".")


# ---------- scheduler ----------
def test_zero_time_empty():
    blocks, carried = build_schedule([T(1)], NOW, Prefs(available_minutes=0))
    assert blocks == [] and [t.id for t in carried] == [1]


def test_no_tasks():
    assert build_schedule([], NOW, Prefs()) == ([], [])


def test_breaks_inserted_25_5():
    prefs = Prefs(available_minutes=120)
    blocks, carried = build_schedule([T(1, est=60)], NOW, prefs)
    assert [(b.kind.value, b.minutes) for b in blocks] == [
        ("focus", 25), ("break", 5), ("focus", 25), ("break", 5), ("focus", 10)]
    assert carried == []
    check_invariants(blocks, prefs)


def test_task_longer_than_available_carried_over():
    prefs = Prefs(available_minutes=40)
    blocks, carried = build_schedule([T(1, est=300)], NOW, prefs)
    assert [t.id for t in carried] == [1]
    check_invariants(blocks, prefs)
    assert sum(b.minutes for b in blocks) <= 40


def test_low_energy_shorter_intervals():
    blocks, _ = build_schedule([T(1, est=45)], NOW, Prefs(energy=Energy.LOW))
    assert max(b.minutes for b in blocks if b.kind == BlockKind.FOCUS) == 15


def test_steps_scheduled_and_done_skipped():
    t = T(1, steps=[Step(text="open doc", minutes=5, status=Status.DONE),
                    Step(text="write title", minutes=5), Step(text="outline", minutes=20)])
    blocks, _ = build_schedule([t], NOW, Prefs())
    assert [b.label for b in blocks if b.kind == BlockKind.FOCUS][0] == "write title"
    assert all(b.step_index != 0 for b in blocks)


@pytest.mark.parametrize("avail", [1, 5, 6, 7, 25, 26, 30, 31, 59, 61, 480])
def test_invariants_many_budgets(avail):
    prefs = Prefs(available_minutes=avail)
    tasks = [T(i, hours=i * 5, est=40) for i in range(1, 8)]
    blocks, _ = build_schedule(rank(tasks, NOW, Energy.MEDIUM), NOW, prefs)
    check_invariants(blocks, prefs)


def test_twenty_tasks_fit_invariants():
    prefs = Prefs(available_minutes=300)
    tasks = [T(i, hours=i, est=25) for i in range(1, 21)]
    blocks, carried = build_schedule(rank(tasks, NOW, Energy.MEDIUM), NOW, prefs)
    check_invariants(blocks, prefs)
    assert carried


# ---------- replanner ----------
def test_replan_after_one_done_explains():
    tasks = [T(1, "Essay", hours=10, imp=5, status=Status.DONE), T(2, "Exam", hours=100),
             T(3, "Room", imp=1)]
    old, _ = build_schedule(rank([t.model_copy(update={"status": Status.TODO}) for t in tasks],
                                 NOW, Energy.MEDIUM), NOW, Prefs())
    blocks, summary = replan(tasks, old, NOW + timedelta(hours=2), Prefs(available_minutes=60),
                             behind=True)
    check_invariants(blocks, Prefs(available_minutes=60))
    assert "Essay 1" in summary.message and "15-minute" in summary.message
    assert all(b.task_id != 1 for b in blocks)


def test_replan_overdue_moves_front_and_defers():
    tasks = [T(1, hours=-5, est=30), T(2, hours=40, est=300), T(3, status=Status.SKIPPED)]
    blocks, summary = replan(tasks, [], NOW, Prefs(available_minutes=30))
    assert blocks[0].task_id == 1
    assert "Task 3" in summary.deferred and "Task 2" in summary.deferred
    assert any("deadline" in r for r in summary.reasons)


def test_replan_no_time_or_tasks():
    blocks, summary = replan([], [], NOW, Prefs(available_minutes=0))
    assert blocks == [] and summary.message


# ---------- storage ----------
def test_db_roundtrip_special_chars():
    repo = Repo()
    t = repo.add_task(Task(title="O'Brien \"quote\" ✓; DROP TABLE tasks;--", deadline=NOW,
                           steps=[Step(text="it's step 1", minutes=5)]))
    got = repo.get_tasks()
    assert got[0].title == t.title and got[0].deadline == NOW and got[0].steps[0].text == "it's step 1"


def test_db_status_blocks_prefs_checkins():
    repo = Repo()
    t = repo.add_task(Task(title="A", steps=[Step(text="s1"), Step(text="s2")]))
    repo.set_step_status(t.id, 0, Status.DONE)
    repo.set_task_status(t.id, Status.DOING)
    got = repo.get_task(t.id)
    assert got.steps[0].status == Status.DONE and got.status == Status.DOING
    blocks, _ = build_schedule([got], NOW, Prefs())
    repo.replace_blocks(blocks)
    assert repo.get_blocks() == blocks
    repo.save_prefs(Prefs(energy=Energy.LOW))
    assert repo.get_prefs().energy == Energy.LOW
    repo.add_checkin("Started?", "yes", t.id, NOW)
    assert repo.get_checkins()[0]["answer"] == "yes"
    repo.reset()
    assert repo.get_tasks() == [] and repo.get_prefs() == Prefs()
