# FocusPilot: Slides (10 slides, ~4 minutes)

## Slide 1: Title
**FocusPilot: an agent that gets you from "knowing" to "doing"**
Team: [names] · Agentic AI Hackathon
*Notes:* "Hi, we're [team]. FocusPilot is an AI agent for people with ADHD that doesn't just remind you. It plans, checks in, and replans for you." (15s)

## Slide 2: The problem
- People with ADHD know *what* to do but struggle to *start*.
- To-do lists and reminders are static; one bad day breaks the whole plan.
- Falling behind feels like failure, so people abandon the tool.
*Notes:* Ask the audience who has abandoned a planner after a bad week. The gap is not information, it's initiation and recovery. (25s)

## Slide 3: The solution
**One next action. A plan that bends instead of breaking.**
- Breaks big tasks into tiny steps (first one under 5 minutes)
- Prioritizes and schedules with breaks
- Checks in, then replans automatically
*Notes:* Emphasize it takes actions. The user never rebuilds the plan by hand. (20s)

## Slide 4: How the agent works
Input → **Plan** → **Act** → **Monitor** → **Replan** → repeat
- Planning: parse, break down, prioritize
- Action: schedule, status, next card
- Monitoring: Done / Stuck / I'm behind
- Replanning: new schedule plus "what changed and why"
*Notes:* Four agents, one loop. Late blocks trigger replanning without the user asking. (30s)

## Slide 5: Live demo flow
1. Load five responsibilities, 3 hours, medium energy
2. See ONE "Do this next" card and the schedule
3. Finish one task
4. Tap "I'm behind"
5. Watch the plan rebuild with an explanation
*Notes:* Switch to the live app now. Use Demo Mode so it works with no network surprises. (90s)

## Slide 6: Architecture
LLM layer (parse, steps, nudges; Pydantic-validated, retried, fallback) → Deterministic core (prioritizer, scheduler, replanner; unit-tested) → SQLite → Streamlit.
*Notes:* The key design choice: the LLM never makes scheduling decisions. That makes the plan predictable, testable, and safe when the API fails. (30s)

## Slide 7: Tech stack
Python 3.11 · Streamlit · SQLite · Pydantic · Claude API · pytest (54 tests) · hand-written state machine
*Notes:* We chose a simple state machine over LangGraph: linear loop, fewer failure points. (15s)

## Slide 8: Impact
- Lowers the barrier to starting: first step under 5 minutes
- Makes recovery automatic and guilt-free
- Works with no API key (Demo Mode), and degrades gracefully
*Notes:* Success metrics: time to first action under 2 minutes, zero overlapping schedules, zero visible crashes. (20s)

## Slide 9: Ethics and scope
- Productivity tool, **not** diagnosis or treatment
- Visible disclaimer; no medical claims
- Warm, non-judgmental language; session-only data
*Notes:* Say this plainly. We are not replacing professional care. (15s)

## Slide 10: Roadmap and team
Next: focus timer, weekly insights, saved profiles, calendar import. Later: mobile app, coach sharing, user studies.
Team: [names and roles] · Links: [GitHub] [Live app]
*Notes:* Close with the one-line pitch: "A plan that bends instead of breaking." Thank the judges. (15s)
