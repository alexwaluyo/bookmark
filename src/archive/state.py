"""Remember which videos and posts have already been saved."""

from __future__ import annotations

import os
import sqlite3
import time


class State:
    def __init__(self, path: str) -> None:
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        self.connection = sqlite3.connect(path)
        self.connection.execute(
            """
            CREATE TABLE IF NOT EXISTS videos (
                video_id TEXT PRIMARY KEY,
                bookmark_id TEXT,
                status TEXT NOT NULL,
                updated_at REAL NOT NULL
            )
            """
        )
        self.connection.execute(
            """
            CREATE TABLE IF NOT EXISTS tweets (
                tweet_id TEXT PRIMARY KEY,
                bookmark_id TEXT,
                updated_at REAL NOT NULL
            )
            """
        )
        self.connection.commit()

    def close(self) -> None:
        self.connection.close()

    def video_done(self, video_id: str) -> bool:
        row = self.connection.execute(
            "SELECT status FROM videos WHERE video_id = ?", (video_id,)
        ).fetchone()
        return bool(row and row[0] == "ok")

    def mark_video(self, video_id: str, status: str, bookmark_id: str = "") -> None:
        self.connection.execute(
            """
            INSERT INTO videos (video_id, bookmark_id, status, updated_at)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(video_id) DO UPDATE SET
                bookmark_id = excluded.bookmark_id,
                status = excluded.status,
                updated_at = excluded.updated_at
            """,
            (video_id, bookmark_id, status, time.time()),
        )
        self.connection.commit()

    def known_tweets(self) -> set[str]:
        rows = self.connection.execute("SELECT tweet_id FROM tweets").fetchall()
        return {row[0] for row in rows}

    def mark_tweet(self, tweet_id: str, bookmark_id: str = "") -> None:
        self.connection.execute(
            """
            INSERT INTO tweets (tweet_id, bookmark_id, updated_at)
            VALUES (?, ?, ?)
            ON CONFLICT(tweet_id) DO UPDATE SET
                bookmark_id = excluded.bookmark_id,
                updated_at = excluded.updated_at
            """,
            (tweet_id, bookmark_id, time.time()),
        )
        self.connection.commit()
