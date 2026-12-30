"""Build a task's witness database in memory from data/panel/witnesses.json (standard library only)."""
import json, sqlite3
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / "data" / "panel"


def load():
    return json.loads((DATA / "witnesses.json").read_text(encoding="utf-8"))["tasks"]


def connect(task, witnesses=None):
    """Return (sqlite3 connection, oracle count) for one task's witness."""
    w = (witnesses or load())[task]
    db = sqlite3.connect(":memory:")
    db.executescript(w["ddl"])
    for role, rows in w["witness"].items():
        m = w["mapping"].get(role)
        if not m or not rows:
            continue
        cols = list(rows[0])
        db.executemany(f"INSERT INTO {m['table']} ({', '.join(m['columns'][c] for c in cols)}) VALUES ({', '.join('?' * len(cols))})",
                       [tuple(r[c] for c in cols) for r in rows])
    return db, w["witness_intended_count"]
