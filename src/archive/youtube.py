"""Captions first, then a local Whisper transcript for a saved video."""

from __future__ import annotations

import glob
import os
import re
import subprocess
from collections.abc import Callable

YOUTUBE_HOSTS = {
    "youtube.com",
    "www.youtube.com",
    "m.youtube.com",
    "music.youtube.com",
    "youtu.be",
    "www.youtu.be",
}

_VIDEO_ID = re.compile(r"^[A-Za-z0-9_-]{11}$")
_TAG = re.compile(r"<[^>]+>")


def video_id(url: str) -> str | None:
    from urllib.parse import parse_qs, urlparse

    parsed = urlparse(url.strip())
    host = parsed.netloc.lower()
    if host not in YOUTUBE_HOSTS:
        return None
    if host.endswith("youtu.be"):
        candidate = parsed.path.strip("/").split("/")[0]
    elif "/shorts/" in parsed.path or "/embed/" in parsed.path or "/live/" in parsed.path:
        candidate = parsed.path.rstrip("/").split("/")[-1]
    else:
        candidate = parse_qs(parsed.query).get("v", [""])[0]
    if _VIDEO_ID.match(candidate):
        return candidate
    return None


def vtt_to_text(vtt: str) -> str:
    """Collapse YouTube's rolling auto-captions into one line per phrase."""
    kept: list[str] = []
    for raw in vtt.splitlines():
        line = _TAG.sub("", raw).strip()
        if not line or line == "WEBVTT" or line.startswith(("NOTE", "Kind:", "Language:")):
            continue
        if "-->" in line or line.isdigit():
            continue
        if kept:
            previous = kept[-1]
            if line == previous:
                continue
            if line.startswith(previous) or previous.startswith(line):
                if len(line) > len(previous):
                    kept[-1] = line
                continue
        kept.append(line)
    return "\n".join(kept).strip()


def _run(command: list[str], workdir: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        command,
        cwd=workdir,
        text=True,
        capture_output=True,
        check=False,
    )


def fetch_captions(url: str, workdir: str, runner: Callable[..., subprocess.CompletedProcess[str]] | None = None) -> str | None:
    os.makedirs(workdir, exist_ok=True)
    execute = runner or _run
    result = execute(
        [
            "yt-dlp",
            "--skip-download",
            "--write-subs",
            "--write-auto-subs",
            "--sub-langs",
            "en.*,en",
            "--sub-format",
            "vtt",
            "--no-playlist",
            "-o",
            "captions.%(ext)s",
            url,
        ],
        workdir,
    )
    if result.returncode != 0 and not glob.glob(os.path.join(workdir, "*.vtt")):
        return None
    texts = []
    for path in sorted(glob.glob(os.path.join(workdir, "*.vtt"))):
        with open(path, encoding="utf-8", errors="replace") as handle:
            text = vtt_to_text(handle.read())
        if text:
            texts.append(text)
    if not texts:
        return None
    return max(texts, key=len)


def download_audio(url: str, workdir: str, runner: Callable[..., subprocess.CompletedProcess[str]] | None = None) -> str | None:
    os.makedirs(workdir, exist_ok=True)
    execute = runner or _run
    target = os.path.join(workdir, "audio.m4a")
    result = execute(
        [
            "yt-dlp",
            "-f",
            "bestaudio/best",
            "-x",
            "--audio-format",
            "m4a",
            "--no-playlist",
            "-o",
            target,
            url,
        ],
        workdir,
    )
    if result.returncode != 0 or not os.path.exists(target):
        matches = glob.glob(os.path.join(workdir, "audio.*"))
        return matches[0] if matches else None
    return target


def transcribe_file(path: str, *, model_size: str, compute_type: str, language: str, download_root: str) -> str:
    from faster_whisper import WhisperModel

    os.makedirs(download_root, exist_ok=True)
    model = WhisperModel(
        model_size,
        device="cpu",
        compute_type=compute_type,
        download_root=download_root,
    )
    segments, _info = model.transcribe(
        path,
        language=language or None,
        vad_filter=True,
    )
    lines = [segment.text.strip() for segment in segments if segment.text.strip()]
    return "\n".join(lines).strip()
