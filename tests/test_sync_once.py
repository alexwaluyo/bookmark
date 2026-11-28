from archive.xsync import sync_once


class FakeX:
    def get(self, path, params=None):
        if path.endswith("/bookmarks"):
            return {
                "data": [
                    {
                        "id": "5",
                        "author_id": "1",
                        "text": "read this",
                        "entities": {
                            "urls": [
                                {"unwound_url": "https://example.com/story"}
                            ]
                        },
                    }
                ],
                "includes": {"users": [{"id": "1", "username": "ada"}]},
                "meta": {},
            }
        if path.endswith("/folders"):
            return {"data": []}
        raise AssertionError(path)


class FakeKarakeep:
    def __init__(self):
        self.links = []
        self.tags = []

    def create_link(self, url, note=None, title=None):
        self.links.append({"url": url, "note": note})
        return 201, {"id": "bm-1"}

    def attach_tag(self, bookmark_id, name):
        self.tags.append((bookmark_id, name))


def test_sync_saves_a_linked_article_once():
    karakeep = FakeKarakeep()
    remembered = []
    saved = sync_once(
        FakeX(),
        karakeep,
        "42",
        limit=20,
        seen=set(),
        on_saved=lambda tweet_id, bookmark_id: remembered.append((tweet_id, bookmark_id)),
    )
    assert saved == 1
    assert karakeep.links[0]["url"] == "https://example.com/story"
    assert "x-status:5" in karakeep.links[0]["note"]
    assert karakeep.tags == [("bm-1", "x")]
    assert remembered == [("5", "bm-1")]

    again = sync_once(
        FakeX(),
        karakeep,
        "42",
        limit=20,
        seen={"5"},
        on_saved=lambda tweet_id, bookmark_id: remembered.append((tweet_id, bookmark_id)),
    )
    assert again == 0
    assert len(karakeep.links) == 1
