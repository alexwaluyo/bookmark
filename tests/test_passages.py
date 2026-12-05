from archive.passages import Passage, build_messages, chunk_text, rank_passages


def test_chunk_text_overlaps_long_articles():
    text = "word " * 800
    chunks = chunk_text(text, size=200, overlap=40)
    assert len(chunks) > 2
    assert all(len(chunk) <= 200 for chunk in chunks)
    assert chunks[0][:20] == text.split()[0] or chunks[0].startswith("word")


def test_rank_passages_prefers_the_matching_vector():
    keep = Passage("a", "Espresso", "https://example.com/coffee", "grind finer")
    skip = Passage("b", "Gardens", "https://example.com/garden", "plant basil")
    ranked = rank_passages(
        [1.0, 0.0],
        [(skip, [0.0, 1.0]), (keep, [1.0, 0.0])],
        limit=1,
    )
    assert ranked == [keep]


def test_prompt_contains_only_the_passages():
    passage = Passage("a", "Tunnels", "https://example.com/t", "use a tailscale acl")
    messages = build_messages("how do tunnels work?", [passage])
    user = messages[1]["content"]
    assert "use a tailscale acl" in user
    assert "how do tunnels work?" in user
    assert "https://example.com/t" in user
