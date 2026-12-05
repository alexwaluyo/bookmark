import httpx

from archive.karakeep import Karakeep


def test_search_uses_hybrid_mode_and_the_v1_api():
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["path"] = request.url.path
        seen["mode"] = request.url.params["searchMode"]
        seen["limit"] = request.url.params["limit"]
        seen["auth"] = request.headers["authorization"]
        return httpx.Response(200, json={"bookmarks": [{"id": "1"}]})

    client = httpx.Client(transport=httpx.MockTransport(handler))
    karakeep = Karakeep("http://karakeep:3000", "secret", client=client)
    hits = karakeep.search("coffee", mode="hybrid", limit=4)
    assert hits == [{"id": "1"}]
    assert seen["path"] == "/api/v1/bookmarks/search"
    assert seen["mode"] == "hybrid"
    assert seen["auth"] == "Bearer secret"
    assert seen["limit"] == "4"


def test_create_link_reports_an_existing_bookmark():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"id": "existing", "content": {"type": "link"}})

    client = httpx.Client(transport=httpx.MockTransport(handler))
    karakeep = Karakeep("http://karakeep:3000/api/v1", "secret", client=client)
    status, body = karakeep.create_link("https://example.com")
    assert status == 200
    assert body["id"] == "existing"
