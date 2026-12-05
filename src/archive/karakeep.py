"""Small client for the Karakeep HTTP API."""

from __future__ import annotations

import json
from typing import Any

import httpx


class KarakeepError(RuntimeError):
    pass


class Karakeep:
    def __init__(
        self,
        base_url: str,
        api_key: str,
        client: httpx.Client | None = None,
    ) -> None:
        root = base_url.rstrip("/")
        if root.endswith("/api/v1"):
            self.base = root
        else:
            self.base = root + "/api/v1"
        self._owns_client = client is None
        self._headers = {
            "Authorization": f"Bearer {api_key}",
            "Accept": "application/json",
        }
        self.client = client or httpx.Client(headers=self._headers, timeout=60)

    def close(self) -> None:
        if self._owns_client:
            self.client.close()

    def _url(self, path: str) -> str:
        return self.base + path

    def _request(
        self,
        method: str,
        path: str,
        *,
        params: dict[str, Any] | None = None,
        json: dict[str, Any] | None = None,
        ok: tuple[int, ...] = (200,),
    ) -> httpx.Response:
        response = self.client.request(
            method,
            self._url(path),
            params=params,
            json=json,
            headers=self._headers,
        )
        if response.status_code not in ok:
            raise KarakeepError(
                f"{method} {path} returned {response.status_code}: {response.text[:300]}"
            )
        return response

    def search(self, query: str, mode: str = "hybrid", limit: int = 6) -> list[dict[str, Any]]:
        response = self._request(
            "GET",
            "/bookmarks/search",
            params={
                "q": query,
                "searchMode": mode,
                "limit": limit,
                "includeContent": "true",
            },
        )
        return list(response.json().get("bookmarks") or [])

    def readable(
        self,
        bookmark_id: str,
        *,
        max_chars: int = 8_000,
        cursor: str | None = None,
    ) -> dict[str, Any]:
        params: dict[str, Any] = {"format": "markdown", "maxChars": max_chars}
        if cursor:
            params["cursor"] = cursor
        response = self._request(
            "GET", f"/bookmarks/{bookmark_id}/content", params=params
        )
        return response.json()

    def list_bookmarks(
        self, cursor: str | None = None, limit: int = 50
    ) -> dict[str, Any]:
        params: dict[str, Any] = {"limit": limit, "includeContent": "true"}
        if isinstance(cursor, dict):
            params["cursor"] = json.dumps(cursor, separators=(",", ":"))
        elif cursor:
            params["cursor"] = cursor
        response = self._request("GET", "/bookmarks", params=params)
        return response.json()

    def create_link(
        self, url: str, *, note: str | None = None, title: str | None = None
    ) -> tuple[int, dict[str, Any]]:
        body: dict[str, Any] = {"type": "link", "url": url, "source": "api"}
        if note:
            body["note"] = note
        if title:
            body["title"] = title
        response = self._request("POST", "/bookmarks", json=body, ok=(200, 201))
        return response.status_code, response.json()

    def create_text(
        self,
        text: str,
        *,
        title: str | None = None,
        source_url: str | None = None,
        note: str | None = None,
    ) -> dict[str, Any]:
        body: dict[str, Any] = {"type": "text", "text": text, "source": "api"}
        if title:
            body["title"] = title
        if source_url:
            body["sourceUrl"] = source_url
        if note:
            body["note"] = note
        response = self._request("POST", "/bookmarks", json=body, ok=(201, 200))
        return response.json()

    def attach_tag(self, bookmark_id: str, name: str) -> None:
        self._request(
            "POST",
            f"/bookmarks/{bookmark_id}/tags",
            json={"tags": [{"tagName": name, "attachedBy": "human"}]},
        )

    def summarize(self, bookmark_id: str) -> None:
        self._request("POST", f"/bookmarks/{bookmark_id}/summarize")

    def iter_bookmarks(self, page_size: int = 50):
        cursor: str | None = None
        while True:
            page = self.list_bookmarks(cursor=cursor, limit=page_size)
            batch = page.get("bookmarks") or []
            yield from batch
            cursor = page.get("nextCursor")
            if not cursor or not batch:
                return
