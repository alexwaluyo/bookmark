"""Find saved YouTube links and store a transcript Karakeep can search."""

from __future__ import annotations

import logging
import shutil
import tempfile

from archive.config import Settings
from archive.heavy import heavy_job
from archive.karakeep import Karakeep
from archive.ollama import Ollama
from archive.state import State
from archive.youtube import download_audio, fetch_captions, transcribe_file, video_id

log = logging.getLogger(__name__)


def known_video_ids(bookmarks: list[dict], state: State) -> set[str]:
    known = {video_id for video_id in _ids_marked_done(state)}
    for bookmark in bookmarks:
        content = bookmark.get("content") or {}
        source = content.get("sourceUrl") or ""
        found = video_id(source) if source else None
        if content.get("type") == "text" and found:
            known.add(found)
        note = bookmark.get("note") or ""
        if note.startswith("youtube:"):
            known.add(note.split(":", 1)[1].strip())
    return known


def _ids_marked_done(state: State) -> list[str]:
    rows = state.connection.execute(
        "SELECT video_id FROM videos WHERE status = 'ok'"
    ).fetchall()
    return [row[0] for row in rows]


def pending_video(bookmarks: list[dict], state: State) -> tuple[str, str] | None:
    known = known_video_ids(bookmarks, state)
    for bookmark in bookmarks:
        content = bookmark.get("content") or {}
        if content.get("type") != "link":
            continue
        found = video_id(content.get("url") or "")
        if found and found not in known:
            return found, content["url"]
    return None


def store_transcript(
    karakeep: Karakeep, *, video_id_value: str, page_url: str, transcript: str
) -> str:
    title = f"Transcript {video_id_value}"
    bookmark = karakeep.create_text(
        transcript,
        title=title,
        source_url=page_url,
        note=f"youtube:{video_id_value}",
    )
    bookmark_id = str(bookmark["id"])
    karakeep.attach_tag(bookmark_id, "transcript")
    try:
        karakeep.summarize(bookmark_id)
    except Exception:
        log.exception("Summary request failed for %s", bookmark_id)
    return bookmark_id


def transcribe_url(settings: Settings, url: str, ollama: Ollama) -> str | None:
    workdir = tempfile.mkdtemp(prefix="yt-")
    try:
        captions = fetch_captions(url, workdir)
        if captions:
            return captions
        with heavy_job(settings.heavy_lock_path, wait_sec=15 * 60):
            ollama.unload(settings.answer_model)
            audio = download_audio(url, workdir)
            if not audio:
                return None
            return transcribe_file(
                audio,
                model_size=settings.whisper_model,
                compute_type=settings.whisper_compute,
                language=settings.whisper_language,
                download_root=settings.whisper_dir,
            ) or None
    finally:
        shutil.rmtree(workdir, ignore_errors=True)


def run_once(settings: Settings, karakeep: Karakeep, state: State, ollama: Ollama) -> int:
    bookmarks = list(karakeep.iter_bookmarks())
    pending = pending_video(bookmarks, state)
    if pending is None:
        return 0
    video, url = pending
    log.info("Transcribing %s", video)
    try:
        transcript = transcribe_url(settings, url, ollama)
    except Exception:
        log.exception("Transcript failed for %s", video)
        state.mark_video(video, "error")
        return 0
    if not transcript:
        state.mark_video(video, "error")
        return 0
    bookmark_id = store_transcript(
        karakeep, video_id_value=video, page_url=url, transcript=transcript
    )
    state.mark_video(video, "ok", bookmark_id)
    return 1


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    import time

    from archive.config import load_settings

    while True:
        settings = load_settings()
        if not settings.karakeep_api_key:
            log.warning("KARAKEEP_API_KEY is empty. Create one in Karakeep, then restart.")
        if settings.karakeep_api_key:
            karakeep = Karakeep(settings.karakeep_base_url, settings.karakeep_api_key)
            ollama = Ollama(settings.ollama_base_url)
            state = State(settings.state_path)
            try:
                run_once(settings, karakeep, state, ollama)
            except Exception:
                log.exception("Transcript loop failed.")
            finally:
                karakeep.close()
                ollama.close()
                state.close()
        time.sleep(settings.transcript_interval_sec)


if __name__ == "__main__":
    main()
