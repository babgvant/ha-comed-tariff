import asyncio
import hashlib
from unittest.mock import AsyncMock

import aiohttp
import pytest

from custom_components.comed_tariff.engine import ValidationError
from custom_components.comed_tariff.source import (
    RetrievalError,
    SourceClient,
    discover_ratebook,
    official_url,
)

URL = "https://www.comed.com/cdn/assets/test/2026_Ratebook.pdf"


class Content:
    def __init__(self, body):
        self.body = body

    async def iter_chunked(self, size):
        yield self.body


class Response:
    def __init__(self, status=200, body=b"%PDF-test", headers=None):
        self.status = status
        self.content = Content(body)
        self.headers = headers or {}

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        return False


class Session:
    def __init__(self, responses):
        self.responses = iter(responses)
        self.calls = []

    def get(self, url, **kwargs):
        self.calls.append((url, kwargs))
        response = next(self.responses)
        if isinstance(response, Exception):
            raise response
        return response


async def test_conditional_get_and_hash():
    session = Session(
        [Response(headers={"ETag": "test", "Last-Modified": "yesterday"}), Response(304)]
    )
    client = SourceClient(session)
    first = await client.fetch(URL)
    second = await client.fetch(URL, first.metadata)
    assert first.body == b"%PDF-test"
    assert second.body is None
    assert session.calls[1][1]["headers"]["If-None-Match"] == "test"
    assert session.calls[1][1]["headers"]["If-Modified-Since"] == "yesterday"


async def test_same_content_without_304():
    checksum = hashlib.sha256(b"%PDF-test").hexdigest()
    result = await SourceClient(Session([Response()])).fetch(
        URL, {"checksum": checksum, "pages": ["cached"]}
    )
    assert result.body is None
    assert result.metadata["pages"] == ["cached"]


@pytest.mark.parametrize(
    "error", [TimeoutError(), aiohttp.ClientConnectionError(), RetrievalError("500")]
)
async def test_bounded_retries(monkeypatch, error):
    monkeypatch.setattr(asyncio, "sleep", AsyncMock())
    session = Session([error, error, error])
    with pytest.raises(RetrievalError):
        await SourceClient(session).fetch(URL)
    assert len(session.calls) == 3
    assert asyncio.sleep.await_count == 2


@pytest.mark.parametrize(
    "response", [Response(404), Response(304), Response(302), Response(body=b"x" * 50)]
)
async def test_bad_responses(response):
    with pytest.raises((ValidationError, RetrievalError)):
        await SourceClient(Session([response] * 3)).fetch(URL, maximum=20)


def test_official_link_discovery():
    assert discover_ratebook('"' + URL + '"') == URL
    with pytest.raises(ValidationError):
        discover_ratebook('"' + URL + '" "' + URL.replace("2026", "2027") + '"')
    for url in (
        "http://www.comed.com/a",
        "https://www.comed.com.evil.test/a",
        "https://user@www.comed.com/a",
    ):
        with pytest.raises(ValidationError):
            official_url(url)
