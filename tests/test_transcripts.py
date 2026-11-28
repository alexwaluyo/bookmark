from archive.state import State
from archive.transcripts import pending_video, store_transcript


def test_pending_video_skips_one_that_already_has_a_transcript(tmp_path):
    state = State(str(tmp_path / "state.sqlite"))
    bookmarks = [
        {
            "id": "link",
            "content": {
                "type": "link",
                "url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
            },
        },
        {
            "id": "text",
            "content": {
                "type": "text",
                "text": "hello",
                "sourceUrl": "https://youtu.be/dQw4w9WgXcQ",
            },
        },
    ]
    assert pending_video(bookmarks, state) is None
    state.close()


def test_pending_video_returns_a_new_save(tmp_path):
    state = State(str(tmp_path / "state.sqlite"))
    bookmarks = [
        {
            "id": "link",
            "content": {
                "type": "link",
                "url": "https://youtu.be/abcdefghijk",
            },
        }
    ]
    assert pending_video(bookmarks, state) == (
        "abcdefghijk",
        "https://youtu.be/abcdefghijk",
    )
    state.close()


def test_store_transcript_writes_a_searchable_note():
    class FakeKarakeep:
        def __init__(self):
            self.created = None
            self.tag = None

        def create_text(self, text, title=None, source_url=None, note=None):
            self.created = {
                "text": text,
                "title": title,
                "source_url": source_url,
                "note": note,
            }
            return {"id": "bm"}

        def attach_tag(self, bookmark_id, name):
            self.tag = (bookmark_id, name)

        def summarize(self, bookmark_id):
            self.summarized = bookmark_id

    karakeep = FakeKarakeep()
    bookmark_id = store_transcript(
        karakeep,
        video_id_value="abcdefghijk",
        page_url="https://youtu.be/abcdefghijk",
        transcript="spoken words",
    )
    assert bookmark_id == "bm"
    assert karakeep.created["text"] == "spoken words"
    assert karakeep.created["note"] == "youtube:abcdefghijk"
    assert karakeep.tag == ("bm", "transcript")
    assert karakeep.summarized == "bm"
