"""SQLite storage: user language, saved videos and the search cache."""
import json
import time
from dataclasses import dataclass
from pathlib import Path

import aiosqlite

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    user_id INTEGER PRIMARY KEY,
    lang TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS videos (
    video_id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    channel TEXT NOT NULL,
    duration TEXT NOT NULL,
    thumbnail TEXT NOT NULL,
    updated_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS saved (
    user_id INTEGER NOT NULL,
    video_id TEXT NOT NULL REFERENCES videos(video_id),
    saved_at REAL NOT NULL,
    PRIMARY KEY (user_id, video_id)
);
CREATE TABLE IF NOT EXISTS search_cache (
    query TEXT PRIMARY KEY,
    video_ids TEXT NOT NULL,
    created_at REAL NOT NULL
);
"""


@dataclass(frozen=True)
class Video:
    video_id: str
    title: str
    channel: str
    duration: str
    thumbnail: str

    @property
    def url(self) -> str:
        return f"https://www.youtube.com/watch?v={self.video_id}"


class Database:
    def __init__(self, path: Path | str):
        self._path = path
        self._db: aiosqlite.Connection | None = None

    async def open(self) -> None:
        if self._path != ":memory:":
            Path(self._path).parent.mkdir(parents=True, exist_ok=True)
        self._db = await aiosqlite.connect(self._path)
        await self._db.execute("PRAGMA foreign_keys = ON")
        await self._db.executescript(SCHEMA)
        await self._db.commit()

    async def close(self) -> None:
        if self._db:
            await self._db.close()
            self._db = None

    async def _rows(self, sql: str, args: tuple = ()) -> list:
        return list(await self._db.execute_fetchall(sql, args))

    # --- language ---
    async def get_lang(self, user_id: int) -> str | None:
        rows = await self._rows("SELECT lang FROM users WHERE user_id = ?", (user_id,))
        return rows[0][0] if rows else None

    async def set_lang(self, user_id: int, lang: str) -> None:
        await self._db.execute(
            "INSERT INTO users VALUES (?, ?) ON CONFLICT(user_id) DO UPDATE SET lang = excluded.lang",
            (user_id, lang),
        )
        await self._db.commit()

    # --- videos & search cache ---
    async def upsert_video(self, video: Video) -> None:
        now = time.time()
        await self._db.execute(
            "INSERT INTO videos VALUES (?, ?, ?, ?, ?, ?) ON CONFLICT(video_id) DO UPDATE SET "
            "title = excluded.title, channel = excluded.channel, duration = excluded.duration, "
            "thumbnail = excluded.thumbnail, updated_at = excluded.updated_at",
            (video.video_id, video.title, video.channel, video.duration, video.thumbnail, now),
        )
        await self._db.commit()

    async def put_search(self, query: str, videos: list[Video]) -> None:
        now = time.time()
        await self._db.executemany(
            "INSERT INTO videos VALUES (?, ?, ?, ?, ?, ?) ON CONFLICT(video_id) DO UPDATE SET "
            "title = excluded.title, channel = excluded.channel, duration = excluded.duration, "
            "thumbnail = excluded.thumbnail, updated_at = excluded.updated_at",
            [(v.video_id, v.title, v.channel, v.duration, v.thumbnail, now) for v in videos],
        )
        await self._db.execute(
            "INSERT OR REPLACE INTO search_cache VALUES (?, ?, ?)",
            (query, json.dumps([v.video_id for v in videos]), now),
        )
        await self._db.commit()

    async def get_search(self, query: str, max_age: float) -> list[Video] | None:
        rows = await self._rows(
            "SELECT video_ids FROM search_cache WHERE query = ? AND created_at > ?",
            (query, time.time() - max_age),
        )
        if not rows:
            return None
        videos = [await self.get_video(video_id) for video_id in json.loads(rows[0][0])]
        return None if None in videos else videos

    async def get_video(self, video_id: str) -> Video | None:
        rows = await self._rows(
            "SELECT video_id, title, channel, duration, thumbnail FROM videos WHERE video_id = ?",
            (video_id,),
        )
        return Video(*rows[0]) if rows else None

    async def purge(self, max_age: float) -> None:
        """Drop old cached searches and videos nobody saved."""
        limit = time.time() - max_age
        await self._db.execute("DELETE FROM search_cache WHERE created_at <= ?", (limit,))
        await self._db.execute(
            "DELETE FROM videos WHERE updated_at <= ? AND video_id NOT IN (SELECT video_id FROM saved)",
            (limit,),
        )
        await self._db.commit()

    # --- saved videos ---
    async def save(self, user_id: int, video_id: str) -> bool:
        """Return True when newly saved, False when it was already in the list."""
        cursor = await self._db.execute(
            "INSERT INTO saved VALUES (?, ?, ?) ON CONFLICT DO NOTHING",
            (user_id, video_id, time.time()),
        )
        await self._db.commit()
        return cursor.rowcount == 1

    async def unsave(self, user_id: int, video_id: str) -> bool:
        cursor = await self._db.execute(
            "DELETE FROM saved WHERE user_id = ? AND video_id = ?", (user_id, video_id)
        )
        await self._db.commit()
        return cursor.rowcount == 1

    async def is_saved(self, user_id: int, video_id: str) -> bool:
        return bool(await self._rows(
            "SELECT 1 FROM saved WHERE user_id = ? AND video_id = ?", (user_id, video_id)
        ))

    async def count_saved(self, user_id: int) -> int:
        return (await self._rows("SELECT COUNT(*) FROM saved WHERE user_id = ?", (user_id,)))[0][0]

    async def list_saved(self, user_id: int, limit: int, offset: int = 0) -> list[Video]:
        rows = await self._rows(
            "SELECT v.video_id, v.title, v.channel, v.duration, v.thumbnail FROM saved s "
            "JOIN videos v USING (video_id) WHERE s.user_id = ? "
            "ORDER BY s.saved_at DESC, s.rowid DESC LIMIT ? OFFSET ?",
            (user_id, limit, offset),
        )
        return [Video(*row) for row in rows]
