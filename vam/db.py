"""SQLite storage. One file, WAL mode, safe for a single machine.

Postgres is the plan once several workers run; the schema is kept portable.
"""
from __future__ import annotations

import json
import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS videos (
    id TEXT PRIMARY KEY,
    state TEXT NOT NULL,
    title TEXT,
    data TEXT NOT NULL DEFAULT '{}',
    error TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS videos_state ON videos(state);

-- Every paid call: a reservation row first, then settled with the actual cost.
CREATE TABLE IF NOT EXISTS ledger (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts TEXT NOT NULL,
    video_id TEXT,
    stage TEXT NOT NULL,
    provider TEXT NOT NULL,
    estimate_usd REAL NOT NULL,
    actual_usd REAL,
    status TEXT NOT NULL,          -- reserved | settled
    meta TEXT NOT NULL DEFAULT '{}'
);
CREATE INDEX IF NOT EXISTS ledger_ts ON ledger(ts);

CREATE TABLE IF NOT EXISTS settings (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);

-- Append-only log of decisions and events, shown later on the dashboard.
CREATE TABLE IF NOT EXISTS events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts TEXT NOT NULL,
    video_id TEXT,
    kind TEXT NOT NULL,
    message TEXT NOT NULL,
    meta TEXT NOT NULL DEFAULT '{}'
);
"""


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class DB:
    def __init__(self, path: Path | str):
        self.path = str(path)
        self.conn = sqlite3.connect(self.path, isolation_level=None, timeout=30)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA journal_mode=WAL")
        self.conn.executescript(SCHEMA)

    # --- settings -------------------------------------------------------
    def get_setting(self, key: str, default: str | None = None) -> str | None:
        row = self.conn.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
        return row["value"] if row else default

    def set_setting(self, key: str, value: str) -> None:
        self.conn.execute(
            "INSERT INTO settings(key, value) VALUES(?, ?) "
            "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
            (key, value),
        )

    def delete_setting(self, key: str) -> None:
        self.conn.execute("DELETE FROM settings WHERE key=?", (key,))

    # --- events ---------------------------------------------------------
    def log_event(self, kind: str, message: str, video_id: str | None = None, **meta) -> None:
        self.conn.execute(
            "INSERT INTO events(ts, video_id, kind, message, meta) VALUES(?,?,?,?,?)",
            (now_iso(), video_id, kind, message, json.dumps(meta)),
        )

    # --- videos ---------------------------------------------------------
    def create_video(self, state: str = "new", data: dict | None = None) -> str:
        vid = uuid.uuid4().hex[:12]
        ts = now_iso()
        self.conn.execute(
            "INSERT INTO videos(id, state, data, created_at, updated_at) VALUES(?,?,?,?,?)",
            (vid, state, json.dumps(data or {}), ts, ts),
        )
        return vid

    def get_video(self, vid: str) -> dict:
        row = self.conn.execute("SELECT * FROM videos WHERE id=?", (vid,)).fetchone()
        if row is None:
            raise KeyError(vid)
        video = dict(row)
        video["data"] = json.loads(video["data"])
        return video

    def update_video(self, vid: str, *, state: str | None = None, data: dict | None = None,
                     title: str | None = None, error: str | None = "__keep__") -> None:
        video = self.get_video(vid)
        merged = {**video["data"], **(data or {})}
        self.conn.execute(
            "UPDATE videos SET state=?, data=?, title=?, error=?, updated_at=? WHERE id=?",
            (
                state or video["state"],
                json.dumps(merged),
                title if title is not None else video["title"],
                video["error"] if error == "__keep__" else error,
                now_iso(),
                vid,
            ),
        )

    def list_videos(self, limit: int = 50) -> list[dict]:
        rows = self.conn.execute(
            "SELECT id, state, title, error, created_at, updated_at FROM videos "
            "ORDER BY created_at DESC LIMIT ?",
            (limit,),
        ).fetchall()
        return [dict(r) for r in rows]

    def past_scripts(self, exclude: str | None = None, limit: int = 200) -> list[str]:
        rows = self.conn.execute(
            "SELECT id, data FROM videos ORDER BY created_at DESC LIMIT ?", (limit,)
        ).fetchall()
        out = []
        for r in rows:
            if r["id"] == exclude:
                continue
            text = json.loads(r["data"]).get("script_text")
            if text:
                out.append(text)
        return out

    def past_titles(self, limit: int = 100) -> list[str]:
        rows = self.conn.execute(
            "SELECT title FROM videos WHERE title IS NOT NULL ORDER BY created_at DESC LIMIT ?",
            (limit,),
        ).fetchall()
        return [r["title"] for r in rows]

    def videos_created_since(self, since_iso: str) -> int:
        return self.conn.execute(
            "SELECT COUNT(*) FROM videos WHERE created_at >= ?", (since_iso,)
        ).fetchone()[0]
