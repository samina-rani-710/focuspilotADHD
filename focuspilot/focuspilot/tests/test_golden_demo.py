"""Golden demo end to end, with no API key."""
from datetime import datetime, timedelta

from focuspilot.agents.monitoring import Signal
from focuspilot.models import BlockKind, Prefs, Status
from focuspilot.orchestrator import FocusPilot, State

NOW = datetime(2026, 12, 19, 9, 0)


def finish_task(pilot, title, now):
    """Press Done until the named task is complete."""
    for _ in range(20):
        card = pilot.card(now)
        if card is None or card.task_title != title:
            return
        pilot.respond(Signal.DONE, now)


def test_golden_demo():
    pilot = FocusPilot()
    assert pilot.load_demo(NOW)
    assert len(pilot.repo.get_tasks()) == 5 and pilot.state == State.ACT

    card = pilot.card(NOW)
    assert card.task_title == "Finish assignment" and card.minutes < 5
    assert "due within a day" in card.why and card.nudge

    first_plan = pilot.blocks()
    assert sum(b.minutes for b in first_plan) <= 180
    assert any(b.kind == BlockKind.BREAK for b in first_plan)

    finish_task(pilot, "Finish assignment", NOW)
    done = [t for t in pilot.repo.get_tasks() if t.status == Status.DONE]
    assert [t.title for t in done] == ["Finish assignment"]

    later = NOW + timedelta(minutes=5)
    pilot.respond(Signal.BEHIND, later)
    s = pilot.summary
    assert s and "Finish assignment" in s.message and "15-minute" in s.message
    new = pilot.blocks()
    assert new and all(pilot.titles()[b.task_id] != "Finish assignment"
                       for b in new if b.task_id)
    assert new != first_plan
    assert max(b.minutes for b in new if b.kind == BlockKind.FOCUS) <= 15
    assert s.deferred, "something should be parked, with less time left"
    for a, b in zip(new, new[1:]):
        assert a.end <= b.start


def test_stuck_inserts_tiny_step_and_skip_replans():
    pilot = FocusPilot()
    pilot.load_demo(NOW)
    pilot.respond(Signal.STUCK, NOW)
    card = pilot.card(NOW)
    assert card.step_text.startswith("Just look at it") and card.minutes == 2
    title = card.task_title
    pilot.respond(Signal.SKIPPED, NOW)
    assert pilot.summary and title in pilot.summary.deferred
    assert pilot.card(NOW).task_title != title


def test_auto_replan_when_late():
    pilot = FocusPilot()
    pilot.load_demo(NOW)
    assert not pilot.tick(NOW + timedelta(minutes=1))
    assert pilot.tick(NOW + timedelta(minutes=40))
    assert pilot.summary is not None


def test_everything_done_and_no_time():
    pilot = FocusPilot()
    assert not pilot.create_plan("", Prefs(), NOW) and pilot.notes
    assert pilot.create_plan("Email teacher", Prefs(available_minutes=0), NOW)
    assert pilot.card(NOW) is None and pilot.state == State.ACT
    pilot.create_plan("Email teacher", Prefs(available_minutes=60), NOW)
    for _ in range(10):
        if pilot.card(NOW):
            pilot.respond(Signal.DONE, NOW)
    assert pilot.state == State.DONE


def test_create_plan_from_text_no_key():
    pilot = FocusPilot()
    assert pilot.create_plan("Essay due tomorrow\nClean room", Prefs(available_minutes=90), NOW)
    assert pilot.card(NOW).task_title == "Essay due tomorrow"
