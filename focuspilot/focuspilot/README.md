# 🧭 FocusPilot

An adaptive executive-function support **agent** for people with ADHD. It doesn't just remind you:
it breaks tasks into tiny steps, prioritizes, builds a realistic schedule with breaks, checks in,
and **automatically replans** when you fall behind.

> **Disclaimer:** FocusPilot is a productivity and self-management tool. It does not diagnose or
> treat ADHD and is not a replacement for professional care.

## Problem
People with ADHD often know *what* to do but struggle to *start* and to recover when a plan slips.
Most tools are static lists that make falling behind feel like failure.

## Features
- **Task breakdown**: one task becomes 4–8 concrete steps; the first takes under 5 minutes.
- **Smart prioritization**: deadline urgency, importance, size vs. energy, overdue status, with a one-sentence "why".
- **Adaptive scheduling**: 25/5 focus/break (15-minute sprints at low energy); never overlaps or exceeds your time.
- **Progress monitoring**: Done / Stuck / I'm behind check-ins update task status.
- **Automatic replanning**: late, skipped or "I'm behind" triggers a new plan plus a "what changed and why" note.
- **Demo Mode**: loads the golden scenario instantly, no API key needed.

## Architecture
```mermaid
flowchart LR
  U[User input] --> P[Planning Agent]
  P --> A[Action Agent]
  A --> M[Monitoring Agent]
  M -->|late / skipped / behind| R[Replanning Agent]
  R --> A
  P -. parse, steps, nudges .-> L[(LLM layer: Claude + Pydantic + fallback)]
  P & A & M & R --> C[Deterministic core: prioritizer, scheduler, replanner]
  P & A & M & R --> S[(SQLite)]
  A --> UI[Streamlit UI]
```
- **LLM layer** (`focuspilot/llm`): only parsing, step breakdown and nudge wording. Output is JSON validated by Pydantic, retried, then falls back to rule-based behavior.
- **Deterministic core** (`focuspilot/core`): plain Python, no LLM calls, fully unit-tested.
- **Orchestrator**: a small hand-written state machine (Input → Plan → Act → Monitor → Replan). Chosen over LangGraph because the loop is linear and this has fewer dependencies and failure points.

## Setup
```bash
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
streamlit run app.py
```
Click **Try Demo Mode** to run with no API key. For the real AI helper, set `ANTHROPIC_API_KEY`
(environment variable, or `.streamlit/secrets.toml`: `ANTHROPIC_API_KEY = "..."`). Never commit keys.

Run tests: `pip install -r requirements-dev.txt && python -m pytest`

## Demo steps
1. Click **Try Demo Mode**: five responsibilities, 3 hours, medium energy.
2. See the single "Do this next" card and today's schedule.
3. Press **Done** through the first task's steps.
4. Press **I'm behind**: FocusPilot replans and shows *What changed and why*.

## Screenshots
_Add screenshots to `docs/` and link them here._

## Notes
Data is stored in an in-memory SQLite database per session (nothing persists on shared hosting).

## Team
_Add team names here._ License: MIT.
