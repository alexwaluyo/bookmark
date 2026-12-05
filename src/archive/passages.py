"""Turn saved text into the passages an answer is allowed to use."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Passage:
    bookmark_id: str
    title: str
    url: str | None
    text: str


def chunk_text(text: str, size: int = 1_200, overlap: int = 200) -> list[str]:
    body = " ".join(text.split())
    if not body:
        return []
    if len(body) <= size:
        return [body]
    chunks: list[str] = []
    start = 0
    while start < len(body):
        end = min(len(body), start + size)
        if end < len(body):
            space = body.rfind(" ", start + size // 2, end)
            if space != -1:
                end = space
        piece = body[start:end].strip()
        if piece:
            chunks.append(piece)
        if end >= len(body):
            break
        next_start = max(end - overlap, start + 1)
        start = next_start
    return chunks


def cosine(left: list[float], right: list[float]) -> float:
    if len(left) != len(right) or not left:
        return 0.0
    dot = 0.0
    left_norm = 0.0
    right_norm = 0.0
    for a, b in zip(left, right):
        dot += a * b
        left_norm += a * a
        right_norm += b * b
    if left_norm == 0 or right_norm == 0:
        return 0.0
    return dot / ((left_norm ** 0.5) * (right_norm ** 0.5))


def rank_passages(
    query: list[float], passages: list[tuple[Passage, list[float]]], limit: int
) -> list[Passage]:
    scored = [(cosine(query, vector), passage) for passage, vector in passages]
    scored.sort(key=lambda item: item[0], reverse=True)
    return [passage for _score, passage in scored[:limit]]


def bookmark_title(bookmark: dict) -> str:
    title = (bookmark.get("title") or "").strip()
    if title:
        return title
    content = bookmark.get("content") or {}
    return (content.get("url") or content.get("sourceUrl") or "Untitled").strip()


def bookmark_url(bookmark: dict) -> str | None:
    content = bookmark.get("content") or {}
    url = content.get("url") or content.get("sourceUrl")
    if isinstance(url, str) and url.strip():
        return url.strip()
    return None


def passages_from_text(bookmark: dict, text: str, *, chunk_size: int = 1_200) -> list[Passage]:
    pieces = chunk_text(text, size=chunk_size)
    title = bookmark_title(bookmark)
    url = bookmark_url(bookmark)
    bookmark_id = str(bookmark.get("id") or "")
    return [
        Passage(bookmark_id=bookmark_id, title=title, url=url, text=piece)
        for piece in pieces
    ]


def build_messages(question: str, passages: list[Passage]) -> list[dict[str, str]]:
    blocks: list[str] = []
    for index, passage in enumerate(passages, start=1):
        location = passage.url or "no url"
        blocks.append(
            f"[{index}] {passage.title}\nURL: {location}\n{passage.text}"
        )
    system = (
        "You answer questions about a private reading library. "
        "Use only the passages in the user message. "
        "When the passages do not contain the answer, say that the library "
        "does not contain it. Write plain prose. "
        "Finish with a Sources list, one line per passage you used, "
        "in the form '- title (url)'."
    )
    user = "Passages:\n\n" + "\n\n".join(blocks) + f"\n\nQuestion: {question}"
    return [
        {"role": "system", "content": system},
        {"role": "user", "content": user},
    ]


def source_list(passages: list[Passage]) -> list[dict[str, str | None]]:
    seen: set[str] = set()
    sources: list[dict[str, str | None]] = []
    for passage in passages:
        if passage.bookmark_id in seen:
            continue
        seen.add(passage.bookmark_id)
        sources.append(
            {
                "bookmarkId": passage.bookmark_id,
                "title": passage.title,
                "url": passage.url,
            }
        )
    return sources
