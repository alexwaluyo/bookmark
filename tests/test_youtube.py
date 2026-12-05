from archive.youtube import video_id, vtt_to_text


def test_video_id_from_common_urls():
    assert video_id("https://www.youtube.com/watch?v=dQw4w9WgXcQ") == "dQw4w9WgXcQ"
    assert video_id("https://youtu.be/dQw4w9WgXcQ?t=10") == "dQw4w9WgXcQ"
    assert video_id("https://www.youtube.com/shorts/dQw4w9WgXcQ") == "dQw4w9WgXcQ"
    assert video_id("https://example.com/watch?v=dQw4w9WgXcQ") is None


def test_vtt_collapses_rolling_captions():
    vtt = """WEBVTT

00:00:00.000 --> 00:00:01.000
hello

00:00:01.000 --> 00:00:02.000
hello world

00:00:02.000 --> 00:00:03.000
hello world

00:00:03.000 --> 00:00:04.000
next line
"""
    assert vtt_to_text(vtt) == "hello world\nnext line"
