from archive.xsync import article_url, bookmark_note, is_status_url, tweet_text


def test_article_url_skips_the_post_itself():
    tweet = {
        "id": "1",
        "text": "worth reading https://t.co/abc",
        "entities": {
            "urls": [
                {
                    "expanded_url": "https://x.com/someone/status/1",
                },
                {
                    "expanded_url": "https://t.co/abc",
                    "unwound_url": "https://example.com/post",
                },
            ]
        },
    }
    assert article_url(tweet) == "https://example.com/post"
    assert is_status_url("https://twitter.com/someone/status/1")
    assert not is_status_url("https://example.com/post")


def test_long_post_text_and_note():
    tweet = {
        "id": "99",
        "author_id": "7",
        "text": "short",
        "note_tweet": {"text": "the full post"},
    }
    users = {"7": {"id": "7", "username": "ada"}}
    assert tweet_text(tweet) == "the full post"
    note = bookmark_note(tweet, users)
    assert note.startswith("From @ada on X.")
    assert "the full post" in note
    assert note.endswith("x-status:99")
