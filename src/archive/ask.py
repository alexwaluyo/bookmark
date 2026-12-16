"""Answer a question from bookmark passages, on the local model."""

from __future__ import annotations

import logging
from dataclasses import dataclass

from archive.config import Settings
from archive.heavy import heavy_job
from archive.karakeep import Karakeep, KarakeepError
from archive.ollama import Ollama, OllamaError
from archive.passages import (
    Passage,
    build_messages,
    passages_from_text,
    rank_passages,
    source_list,
)

log = logging.getLogger(__name__)

NO_MATCH = "Nothing in the library matched that question."
# One embed call with every chunk of a long transcript exceeds the 180s
# limit on this CPU. Rank a short sample, then drop the embedding model
# so the 7B answer model can load.
EMBED_CAP = 8
EMBED_BATCH = 4


@dataclass(frozen=True)
class Answer:
    text: str
    sources: list[dict[str, str | None]]


def collect_readable(karakeep: Karakeep, bookmark: dict, *, budget: int = 24_000) -> str:
    parts: list[str] = []
    note = (bookmark.get("note") or "").strip()
    if note:
        parts.append(note)
    bookmark_id = str(bookmark.get("id") or "")
    if not bookmark_id:
        return "\n\n".join(parts)
    cursor: str | None = None
    remaining = budget
    while remaining > 0:
        page = karakeep.readable(
            bookmark_id, max_chars=min(8_000, remaining), cursor=cursor
        )
        content = (page.get("content") or "").strip()
        if content:
            parts.append(content)
            remaining -= len(content)
        cursor = page.get("nextCursor")
        if not cursor or not page.get("truncated"):
            break
    return "\n\n".join(parts).strip()


def search_bookmarks(karakeep: Karakeep, question: str) -> list[dict]:
    try:
        hits = karakeep.search(question, mode="hybrid", limit=6)
    except KarakeepError:
        log.exception("Hybrid search failed; falling back to full text.")
        hits = karakeep.search(question, mode="fts", limit=6)
    return hits


def _sample_passages(passages: list[Passage], limit: int) -> list[Passage]:
    if len(passages) <= limit:
        return list(passages)
    step = len(passages) / limit
    last = len(passages) - 1
    return [passages[min(last, int(index * step))] for index in range(limit)]


def _embed_texts(ollama: Ollama, model: str, texts: list[str]) -> list[list[float]]:
    vectors: list[list[float]] = []
    for start in range(0, len(texts), EMBED_BATCH):
        vectors.extend(ollama.embed(model, texts[start : start + EMBED_BATCH]))
    return vectors


def choose_passages(
    ollama: Ollama, settings: Settings, question: str, candidates: list[Passage]
) -> list[Passage]:
    if len(candidates) <= 5:
        return candidates
    pool = _sample_passages(candidates, EMBED_CAP)
    try:
        vectors = _embed_texts(
            ollama,
            settings.embed_model,
            [question, *[passage.text for passage in pool]],
        )
    except OllamaError:
        log.exception("Embedding failed; using the opening passage of each bookmark.")
        return _first_of_each(candidates, limit=5)
    if len(vectors) != len(pool) + 1:
        log.error("Embedding returned %s vectors for %s passages.", len(vectors), len(pool))
        return _first_of_each(candidates, limit=5)
    query, *passage_vectors = vectors
    ranked = rank_passages(query, list(zip(pool, passage_vectors)), limit=5)
    return ranked or _first_of_each(candidates, limit=5)


def _first_of_each(passages: list[Passage], limit: int) -> list[Passage]:
    chosen: list[Passage] = []
    seen: set[str] = set()
    for passage in passages:
        if passage.bookmark_id in seen:
            continue
        seen.add(passage.bookmark_id)
        chosen.append(passage)
        if len(chosen) >= limit:
            break
    return chosen


def answer_question(
    settings: Settings,
    question: str,
    *,
    karakeep: Karakeep,
    ollama: Ollama,
) -> Answer:
    question = question.strip()
    if not question:
        raise ValueError("Ask a question first.")
    hits = search_bookmarks(karakeep, question)
    candidates: list[Passage] = []
    for bookmark in hits:
        text = collect_readable(karakeep, bookmark)
        candidates.extend(passages_from_text(bookmark, text))
    if not candidates:
        return Answer(text=NO_MATCH, sources=[])

    with heavy_job(settings.heavy_lock_path, wait_sec=settings.ask_lock_wait_sec):
        selected = choose_passages(ollama, settings, question, candidates)
        if not selected:
            return Answer(text=NO_MATCH, sources=[])
        ollama.unload(settings.embed_model)
        reply = ollama.chat(
            settings.answer_model,
            build_messages(question, selected),
            num_ctx=settings.answer_num_ctx,
        )
    return Answer(text=reply, sources=source_list(selected))


