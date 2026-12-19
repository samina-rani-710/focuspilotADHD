"""Cached task data so Demo Mode works with no API key."""
from __future__ import annotations

from datetime import datetime, timedelta

from focuspilot.models import Step, Task

DEMO_STEPS: dict[str, list[tuple[str, int]]] = {
    "Finish assignment": [
        ("Open the document and write the title", 3), ("List the 3 main points you need to cover", 7),
        ("Write a rough first section, no editing", 25), ("Write the second section", 25),
        ("Write the third section", 20), ("Read it once and fix obvious typos", 10)],
    "Study for exam": [
        ("Put the syllabus and your notes on the desk", 3), ("Pick the 3 topics you feel least sure about", 7),
        ("Review topic 1 and write 5 quick flashcards", 30), ("Review topic 2 and write 5 flashcards", 30),
        ("Review topic 3 and write 5 flashcards", 30), ("Quiz yourself with the flashcards", 30)],
    "Prepare presentation": [
        ("Open a blank slide deck and type the title", 3), ("Write one line per slide as an outline", 10),
        ("Build slides 1 to 3", 30), ("Build the remaining slides", 30), ("Say it out loud once, start to end", 20)],
    "Clean room": [
        ("Put on music and pick up the trash", 4), ("Gather dishes and clothes into piles", 6),
        ("Put clothes away", 10), ("Wipe the desk and floor spots", 10)],
    "Book dentist appointment": [
        ("Find the dentist's number or website", 2), ("Check two times that work for you", 2),
        ("Call or book online", 4), ("Add the appointment to your calendar", 2)],
}


def demo_tasks(now: datetime) -> list[Task]:
    """The five golden-demo responsibilities, deadlines relative to ``now``."""
    def due(days: float) -> datetime:
        return (now + timedelta(days=days)).replace(second=0, microsecond=0)
    spec = [("Finish assignment", due(1), 5, 90), ("Study for exam", due(7), 5, 180),
            ("Prepare presentation", due(3), 4, 120), ("Clean room", None, 1, 30),
            ("Book dentist appointment", due(2), 3, 10)]
    return [Task(title=t, deadline=d, importance=i, est_minutes=e,
                 steps=[Step(text=s, minutes=m) for s, m in DEMO_STEPS[t]]) for t, d, i, e in spec]
