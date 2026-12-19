"""SQLite storage for tasks, steps, schedule blocks, prefs and check-ins."""
from __future__ import annotations

import sqlite3
from datetime import datetime

from focuspilot.models import Block, BlockKind, Prefs, Status, Step, Task

_SCHEMA = """
CREATE TABLE IF NOT EXISTS tasks(id INTEGER PRIMARY KEY, title TEXT NOT NULL, deadline TEXT,
  importance INTEGER, est_minutes INTEGER, status TEXT);
CREATE TABLE IF NOT EXISTS steps(id INTEGER PRIMARY KEY, task_id INTEGER NOT NULL
  REFERENCES tasks(id) ON DELETE CASCADE, idx INTEGER, text TEXT, minutes INTEGER, status TEXT);
CREATE TABLE IF NOT EXISTS blocks(id INTEGER PRIMARY KEY, start TEXT, end TEXT, kind TEXT,
  task_id INTEGER, step_index INTEGER, label TEXT);
CREATE TABLE IF NOT EXISTS prefs(id INTEGER PRIMARY KEY CHECK (id = 1), data TEXT);
CREATE TABLE IF NOT EXISTS checkins(id INTEGER PRIMARY KEY, ts TEXT, question TEXT,
  answer TEXT, task_id INTEGER);
"""


class Repo:
    """Thin repository over a SQLite connection (all queries parameterized)."""

    def __init__(self, path: str = ":memory:") -> None:
        self.conn = sqlite3.connect(path, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys = ON")
        self.conn.executescript(_SCHEMA)

    def reset(self) -> None:
        """Delete all data."""
        for table in ("steps", "tasks", "blocks", "prefs", "checkins"):
            self.conn.execute(f"DELETE FROM {table}")
        self.conn.commit()

    def add_task(self, task: Task) -> Task:
        cur = self.conn.execute(
            "INSERT INTO tasks(title, deadline, importance, est_minutes, status) VALUES(?,?,?,?,?)",
            (task.title, task.deadline.isoformat() if task.deadline else None,
             task.importance, task.est_minutes, task.status.value))
        saved = task.model_copy(update={"id": cur.lastrowid})
        self.conn.commit()
        return self.set_steps(saved.id, task.steps) if task.steps else saved

    def set_steps(self, task_id: int, steps: list[Step]) -> Task:
        self.conn.execute("DELETE FROM steps WHERE task_id=?", (task_id,))
        self.conn.executemany(
            "INSERT INTO steps(task_id, idx, text, minutes, status) VALUES(?,?,?,?,?)",
            [(task_id, i, s.text, s.minutes, s.status.value) for i, s in enumerate(steps)])
        self.conn.commit()
        return self.get_task(task_id)

    def get_task(self, task_id: int) -> Task:
        return next(t for t in self.get_tasks() if t.id == task_id)

    def get_tasks(self) -> list[Task]:
        tasks = []
        for r in self.conn.execute("SELECT * FROM tasks ORDER BY id"):
            steps = [Step(id=s["id"], text=s["text"], minutes=s["minutes"], status=s["status"])
                     for s in self.conn.execute(
                         "SELECT * FROM steps WHERE task_id=? ORDER BY idx", (r["id"],))]
            tasks.append(Task(
                id=r["id"], title=r["title"], importance=r["importance"],
                deadline=datetime.fromisoformat(r["deadline"]) if r["deadline"] else None,
                est_minutes=r["est_minutes"], status=r["status"], steps=steps))
        return tasks

    def set_task_status(self, task_id: int, status: Status) -> None:
        self.conn.execute("UPDATE tasks SET status=? WHERE id=?", (status.value, task_id))
        self.conn.commit()

    def set_step_status(self, task_id: int, step_index: int, status: Status) -> None:
        self.conn.execute("UPDATE steps SET status=? WHERE task_id=? AND idx=?",
                          (status.value, task_id, step_index))
        self.conn.commit()

    def replace_blocks(self, blocks: list[Block]) -> None:
        self.conn.execute("DELETE FROM blocks")
        self.conn.executemany(
            "INSERT INTO blocks(start, end, kind, task_id, step_index, label) VALUES(?,?,?,?,?,?)",
            [(b.start.isoformat(), b.end.isoformat(), b.kind.value, b.task_id,
              b.step_index, b.label) for b in blocks])
        self.conn.commit()

    def get_blocks(self) -> list[Block]:
        return [Block(start=r["start"], end=r["end"], kind=BlockKind(r["kind"]),
                      task_id=r["task_id"], step_index=r["step_index"], label=r["label"])
                for r in self.conn.execute("SELECT * FROM blocks ORDER BY start")]

    def save_prefs(self, prefs: Prefs) -> None:
        self.conn.execute("INSERT OR REPLACE INTO prefs(id, data) VALUES(1, ?)",
                          (prefs.model_dump_json(),))
        self.conn.commit()

    def get_prefs(self) -> Prefs:
        row = self.conn.execute("SELECT data FROM prefs WHERE id=1").fetchone()
        return Prefs.model_validate_json(row["data"]) if row else Prefs()

    def add_checkin(self, question: str, answer: str, task_id: int | None, ts: datetime) -> None:
        self.conn.execute("INSERT INTO checkins(ts, question, answer, task_id) VALUES(?,?,?,?)",
                          (ts.isoformat(), question, answer, task_id))
        self.conn.commit()

    def get_checkins(self) -> list[dict]:
        return [dict(r) for r in self.conn.execute("SELECT * FROM checkins ORDER BY id")]
