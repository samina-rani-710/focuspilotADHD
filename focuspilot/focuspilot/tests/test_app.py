"""Headless Streamlit run of the golden demo: no exception may reach the user."""
from pathlib import Path

from streamlit.testing.v1 import AppTest

APP = str(Path(__file__).resolve().parent.parent / "app.py")


def _run():
    at = AppTest.from_file(APP, default_timeout=20).run()
    assert not at.exception
    return at


def _click(at, label_part):
    btn = next(b for b in at.button if label_part in b.label)
    btn.click()
    at.run()
    assert not at.exception
    return at


def test_app_golden_demo_flow():
    at = _run()
    assert any("not medical advice" in c.value for c in at.caption)
    at = _click(at, "Demo Mode")
    assert any("Finish assignment" in m.value for m in at.markdown) or at.header
    assert at.header[0].value.startswith("Open the document")
    at = _click(at, "Done")
    at = _click(at, "behind")
    assert any("What changed" in e.label for e in at.expander)
    assert not at.exception


def test_app_empty_input_warns():
    at = _click(_run(), "Make my plan")
    assert at.warning


def test_app_text_plan_no_key(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    at = _run()
    at.text_area[0].set_value("Essay due tomorrow\nClean room")
    at = _click(at, "Make my plan")
    assert at.header and not at.exception
