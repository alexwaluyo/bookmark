"""Sync personal X bookmarks into Karakeep through the official API."""

from __future__ import annotations

import logging
from typing import Any
from urllib.parse import urlparse

from archive.karakeep import Karakeep

log = logging.getLogger(__name__)

X_API = "https://api.x.com"
_X_HOSTS = {
    "x.com",
    "www.x.com",
    "twitter.com",
    "www.twitter.com",
    "mobile.twitter.com",
    "mobile.x.com",
}


class XClient:
    """User-context client. OAuth 1.0a tokens belong to the app owner."""

    def __init__(self, session: Any) -> None:
        self.session = session

    def get(self, path: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        response = self.session.get(X_API + path, params=params or {}, timeout=60)
        response.raise_for_status()
        if response.status_code == 204 or not response.content:
            return {}
        return response.json()


def is_status_url(url: str) -> bool:
    parsed = urlparse(url)
    host = parsed.netloc.lower()
    if host in _X_HOSTS:
        return True
    return host.endswith(".twitter.com") or host.endswith(".x.com")


def tweet_text(tweet: dict[str, Any]) -> str:
    note = tweet.get("note_tweet") or {}
    if isinstance(note, dict) and note.get("text"):
        return str(note["text"]).strip()
    return str(tweet.get("text") or "").strip()


def article_url(tweet: dict[str, Any]) -> str | None:
    entities = tweet.get("entities") or {}
    for item in entities.get("urls") or []:
        candidate = item.get("unwound_url") or item.get("expanded_url") or ""
        if candidate and not is_status_url(candidate):
            return str(candidate)
    return None


def author_handle(tweet: dict[str, Any], users: dict[str, dict[str, Any]]) -> str:
    author = users.get(str(tweet.get("author_id") or ""))
    if not author:
        return ""
    return str(author.get("username") or "")


def bookmark_note(tweet: dict[str, Any], users: dict[str, dict[str, Any]]) -> str:
    handle = author_handle(tweet, users)
    who = f"@{handle}" if handle else "X"
    body = tweet_text(tweet)
    return f"From {who} on X.\n\n{body}\n\nx-status:{tweet.get('id')}"


def index_users(payload: dict[str, Any]) -> dict[str, dict[str, Any]]:
    includes = payload.get("includes") or {}
    users = includes.get("users") or []
    return {str(user.get("id")): user for user in users if user.get("id")}


TWEET_FIELDS = "created_at,text,entities,note_tweet,author_id"
EXPANSIONS = "author_id"
USER_FIELDS = "username,name"


def iter_bookmark_pages(client: XClient, user_id: str, limit: int):
    fetched = 0
    token: str | None = None
    while fetched < limit:
        params: dict[str, Any] = {
            "max_results": min(100, max(10, limit - fetched)),
            "tweet.fields": TWEET_FIELDS,
            "expansions": EXPANSIONS,
            "user.fields": USER_FIELDS,
        }
        if token:
            params["pagination_token"] = token
        payload = client.get(f"/2/users/{user_id}/bookmarks", params)
        batch = payload.get("data") or []
        yield payload
        fetched += len(batch)
        token = (payload.get("meta") or {}).get("next_token")
        if not token or not batch:
            return


def iter_folder_ids(client: XClient, user_id: str, limit: int):
    """Older bookmarks are often missing from the flat list and live in folders."""
    remaining = limit
    folders = client.get(f"/2/users/{user_id}/bookmarks/folders")
    for folder in folders.get("data") or []:
        folder_id = folder.get("id")
        if not folder_id or remaining <= 0:
            return
        token: str | None = None
        while remaining > 0:
            params: dict[str, Any] = {}
            if token:
                params["pagination_token"] = token
            payload = client.get(
                f"/2/users/{user_id}/bookmarks/folders/{folder_id}", params
            )
            ids = [item.get("id") for item in payload.get("data") or [] if item.get("id")]
            for start in range(0, len(ids), 100):
                chunk = ids[start : start + 100]
                if not chunk or remaining <= 0:
                    break
                hydrated = client.get(
                    "/2/tweets",
                    {
                        "ids": ",".join(chunk[:remaining]),
                        "tweet.fields": TWEET_FIELDS,
                        "expansions": EXPANSIONS,
                        "user.fields": USER_FIELDS,
                    },
                )
                yield hydrated
                remaining -= len(hydrated.get("data") or [])
            token = (payload.get("meta") or {}).get("next_token")
            if not token:
                break


def save_tweet(karakeep: Karakeep, tweet: dict[str, Any], users: dict[str, dict[str, Any]]) -> str | None:
    tweet_id = str(tweet.get("id") or "")
    if not tweet_id:
        return None
    note = bookmark_note(tweet, users)
    url = article_url(tweet)
    if url:
        status, bookmark = karakeep.create_link(url, note=note)
        if status == 201:
            karakeep.attach_tag(bookmark["id"], "x")
        return str(bookmark.get("id") or "")
    text = tweet_text(tweet)
    if not text:
        return None
    handle = author_handle(tweet, users)
    title = f"@{handle}: {text}" if handle else text
    bookmark = karakeep.create_text(
        text,
        title=title[:180],
        source_url=f"https://x.com/i/web/status/{tweet_id}",
        note=note,
    )
    karakeep.attach_tag(bookmark["id"], "x")
    return str(bookmark.get("id") or "")


def sync_once(
    client: XClient,
    karakeep: Karakeep,
    user_id: str,
    *,
    limit: int,
    seen: set[str],
    on_saved=None,
) -> int:
    saved = 0

    def consume(payload: dict[str, Any]) -> None:
        nonlocal saved
        users = index_users(payload)
        for tweet in payload.get("data") or []:
            tweet_id = str(tweet.get("id") or "")
            if not tweet_id or tweet_id in seen:
                continue
            bookmark_id = save_tweet(karakeep, tweet, users) or ""
            seen.add(tweet_id)
            if on_saved is not None:
                on_saved(tweet_id, bookmark_id)
            if bookmark_id:
                saved += 1

    for page in iter_bookmark_pages(client, user_id, limit):
        consume(page)
    try:
        for page in iter_folder_ids(client, user_id, limit):
            consume(page)
    except Exception:
        log.exception("Folder bookmark lookup failed; the flat list was still saved.")
    return saved


def resolve_user_id(client: XClient, configured: str) -> str:
    if configured:
        return configured
    me = client.get("/2/users/me")
    data = me.get("data") or {}
    user_id = str(data.get("id") or "")
    if not user_id:
        raise RuntimeError("X did not return the authenticated user id.")
    return user_id
