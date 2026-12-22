"""/mcp never keeps a request open after its answer (each open second is billed on Cloud Run)."""
import time

import anyio

from web.mcp_servidor import close_when_done


async def _run(app, limit):
    sent = []

    async def receive():
        await anyio.sleep_forever()

    async def send(message):
        sent.append(message)

    started = time.monotonic()
    await close_when_done(app, limit)({"type": "http"}, receive, send)
    return sent, time.monotonic() - started


def test_returns_as_soon_as_the_last_body_chunk_is_sent():
    async def answers_then_hangs(scope, receive, send):
        await send({"type": "http.response.start", "status": 200, "headers": []})
        await send({"type": "http.response.body", "body": b"{}", "more_body": False})
        await anyio.sleep_forever()

    sent, seconds = anyio.run(_run, answers_then_hangs, 5)
    assert seconds < 1
    assert sent[-1] == {"type": "http.response.body", "body": b"{}", "more_body": False}


def test_a_request_that_never_answers_gets_a_504_at_the_limit():
    async def never_answers(scope, receive, send):
        await anyio.sleep_forever()

    sent, seconds = anyio.run(_run, never_answers, 0.2)
    assert seconds < 1
    assert sent[0]["status"] == 504
    assert sent[-1]["more_body"] is False


def test_a_started_answer_is_closed_at_the_limit():
    async def headers_only(scope, receive, send):
        await send({"type": "http.response.start", "status": 200, "headers": []})
        await anyio.sleep_forever()

    sent, seconds = anyio.run(_run, headers_only, 0.2)
    assert seconds < 1
    assert [m["type"] for m in sent] == ["http.response.start", "http.response.body"]
    assert sent[-1]["more_body"] is False


def test_a_normal_answer_passes_untouched():
    async def normal(scope, receive, send):
        await send({"type": "http.response.start", "status": 200, "headers": []})
        await send({"type": "http.response.body", "body": b"a", "more_body": True})
        await send({"type": "http.response.body", "body": b"b"})

    sent, _ = anyio.run(_run, normal, 5)
    assert [m.get("body") for m in sent] == [None, b"a", b"b"]
