"""LLM layer: validation, retries, fallbacks (no network)."""
from datetime import datetime
from types import SimpleNamespace

import anthropic
import pytest

from focuspilot.llm.breakdown import StepsOut, break_down
from focuspilot.llm.client import LLM, extract_json
from focuspilot.llm.nudges import nudge
from focuspilot.llm.parser import ParsedTask, ParsedTasks, parse_tasks
from focuspilot.models import Task

NOW = datetime(2026, 12, 19, 9, 0)


class Fake:
    """Stands in for LLM.ask."""
    def __init__(self, result):
        self.result = result

    def ask(self, system, prompt, schema):
        return self.result


def make_client(replies):
    llm = LLM.__new__(LLM)
    llm.model, llm.retries = "m", 2
    calls = iter(replies)

    def create(**kw):
        r = next(calls)
        if isinstance(r, Exception):
            raise r
        return SimpleNamespace(content=[SimpleNamespace(type="text", text=r)])
    llm._client = SimpleNamespace(messages=SimpleNamespace(create=create))
    return llm


def test_extract_json_fenced():
    assert extract_json('```json\n{"a": 1}\n```') == {"a": 1}
    with pytest.raises(ValueError):
        extract_json("no json here")


def test_ask_retries_then_succeeds(monkeypatch):
    monkeypatch.setattr("time.sleep", lambda s: None)
    err = anthropic.APITimeoutError(request=SimpleNamespace())
    out = make_client([err, "garbage", '{"steps": []}'.replace("[]", "[" + ",".join(
        ['{"text":"s","minutes":3}'] * 4) + "]")]).ask("s", "p", StepsOut)
    assert out is not None and len(out.steps) == 4


def test_ask_gives_none_after_retries(monkeypatch):
    monkeypatch.setattr("time.sleep", lambda s: None)
    assert make_client(["x", "y", '{"steps": []}']).ask("s", "p", StepsOut) is None


def test_parse_empty_and_blank():
    assert parse_tasks("", NOW, None) == ([], False)
    assert parse_tasks("   \n ", NOW, None) == ([], False)


def test_rule_parse_demo_text():
    tasks, fb = parse_tasks("Assignment due tomorrow\nExam next week\nClean room\n"
                            "Dentist appointment\nPresentation in 3 days", NOW, None)
    assert len(tasks) == 5 and not fb
    assert tasks[0].deadline.day == 20 and tasks[1].deadline.day == 26
    assert tasks[4].deadline.day == 22 and tasks[2].importance == 2


def test_rule_parse_commas_long_and_special():
    assert len(parse_tasks("a, b, c", NOW, None)[0]) == 3
    long = "x" * 100000
    tasks, _ = parse_tasks(long, NOW, None)
    assert len(tasks) == 1 and len(tasks[0].title) <= 200
    weird, _ = parse_tasks("- <script>alert('hi')</script>; \u00e9\u00e8 \u2713", NOW, None)
    assert len(weird) == 2
    assert len(parse_tasks("\n".join(f"t{i}" for i in range(50)), NOW, None)[0]) == 20


def test_llm_parse_used_and_fallback_flag():
    ok = ParsedTasks(tasks=[ParsedTask(title="Essay", days_until_deadline=1)])
    tasks, fb = parse_tasks("anything", NOW, Fake(ok))
    assert tasks[0].title == "Essay" and not fb
    tasks, fb = parse_tasks("Essay due tomorrow", NOW, Fake(None))
    assert tasks and fb


def test_breakdown_fallback_rules():
    steps, fb = break_down(Task(title="Write report", est_minutes=120), None)
    assert 4 <= len(steps) <= 8 and steps[0].minutes < 5 and not fb
    short, _ = break_down(Task(title="Call", est_minutes=5), None)
    assert short[0].minutes < 5 and all(s.minutes >= 1 for s in short)


def test_breakdown_llm_first_step_capped_and_failure_flagged():
    big = StepsOut.model_validate({"steps": [{"text": f"s{i}", "minutes": 30} for i in range(5)]})
    steps, fb = break_down(Task(title="T"), Fake(big))
    assert steps[0].minutes < 5 and not fb
    _, fb = break_down(Task(title="T"), Fake(None))
    assert fb


def test_demo_cache_titles_have_steps():
    steps, _ = break_down(Task(title="Clean room"), None)
    assert steps[0].text.startswith("Put on music")


def test_nudge_fallback_warm_no_shame():
    for kind in ("start", "stuck", "behind", "done"):
        text = nudge(kind, "Essay")
        assert text and not any(w in text.lower() for w in ("lazy", "should have", "failed"))
    assert "You don't need to finish" in nudge("start", "Essay")
