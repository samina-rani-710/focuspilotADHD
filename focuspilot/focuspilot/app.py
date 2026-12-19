"""FocusPilot: Streamlit UI."""
from __future__ import annotations

import os
from datetime import datetime

import streamlit as st

from focuspilot.agents.monitoring import Signal
from focuspilot.llm.client import make_llm
from focuspilot.models import BlockKind, Energy, Prefs
from focuspilot.orchestrator import FocusPilot, State

st.set_page_config(page_title="FocusPilot", page_icon="\U0001F9ED", layout="centered")
st.markdown("""<style>
.stButton>button{height:3.2rem;font-size:1.1rem;border-radius:12px}
.block-container{max-width:720px;padding-top:2rem}
</style>""", unsafe_allow_html=True)


def _api_key() -> str | None:
    try:
        key = st.secrets.get("ANTHROPIC_API_KEY")
    except Exception:  # no secrets file configured
        key = None
    return key or os.environ.get("ANTHROPIC_API_KEY")


def _pilot() -> FocusPilot:
    if "pilot" not in st.session_state:
        st.session_state.pilot = FocusPilot(llm=make_llm(_api_key()))
    return st.session_state.pilot


def _safe(action, *args) -> None:
    try:
        action(*args)
    except Exception:
        st.session_state.error = True


pilot = _pilot()
now = datetime.now()
st.title("\U0001F9ED FocusPilot")
st.caption("A planning helper for getting started and staying on track. It is not medical advice and "
           "does not diagnose or treat ADHD or replace professional care.")
if st.session_state.pop("error", False):
    st.warning("Something went wrong on my side. Your plan is safe, please try again.")

if pilot.state == State.INPUT:
    st.subheader("What's on your plate?")
    text = st.text_area("One thing per line, with any deadlines", height=160,
                        placeholder="Assignment due tomorrow\nExam next week\nClean my room")
    hours = st.slider("Hours you have today", 0.0, 8.0, 3.0, 0.5)
    energy = st.select_slider("Energy / focus right now", ["low", "medium", "high"], value="medium")
    for note in pilot.notes:
        st.info(note)
    if st.button("Make my plan", type="primary", width="stretch"):
        if not text.strip():
            st.warning("Add at least one thing to get started.")
        else:
            _safe(pilot.create_plan, text, Prefs(available_minutes=int(hours * 60),
                                                  energy=Energy(energy)), now)
            st.rerun()
    if st.button("Try Demo Mode (no API key needed)", width="stretch"):
        _safe(pilot.load_demo, now)
        st.rerun()
    if _api_key() is None:
        st.caption("No API key found, so I'll use my built-in planner.")
    st.stop()

_safe(pilot.tick, now)
for note in pilot.notes:
    st.info(note)
if pilot.summary:
    with st.expander("What changed and why", expanded=True):
        st.write(pilot.summary.message)
        if pilot.summary.moved_up:
            st.write("**Moved up:** " + ", ".join(pilot.summary.moved_up))
        if pilot.summary.deferred:
            st.write("**Parked for later:** " + ", ".join(pilot.summary.deferred))

card = pilot.card(now)
if pilot.state == State.DONE:
    st.success("All done. You did it. Take a real break, you earned it.")
elif card is None:
    st.info("Nothing fits in the time left today. Everything is parked for later, which is okay.")
else:
    with st.container(border=True):
        st.caption("DO THIS NEXT")
        st.header(card.step_text)
        st.write(f"{card.task_title} \u00b7 about {card.minutes} min")
        st.write(f"\U0001F499 {card.nudge}")
        if card.why:
            st.caption(card.why)
    st.write("**Did you finish this step?**")
    c1, c2, c3 = st.columns(3)
    for col, label, sig, kind in ((c1, "\u2705 Done", Signal.DONE, "primary"),
                                  (c2, "\U0001F914 Stuck", Signal.STUCK, "secondary"),
                                  (c3, "\u23F0 I'm behind", Signal.BEHIND, "secondary")):
        if col.button(label, type=kind, width="stretch", key=sig.value):
            _safe(pilot.respond, sig, now)
            st.rerun()

with st.expander("Today's schedule"):
    names = pilot.titles()
    for b in pilot.blocks():
        when = f"{b.start:%H:%M}\u2013{b.end:%H:%M}"
        st.write(f"\u2615 {when} Break" if b.kind == BlockKind.BREAK
                 else f"{when} \u00b7 **{names.get(b.task_id, '')}**: {b.label}")
if st.button("Start over"):
    st.session_state.pop("pilot", None)
    st.rerun()
