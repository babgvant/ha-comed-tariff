"""Bounded HTTP retrieval with durable conditional-request metadata."""

from __future__ import annotations

import asyncio
import hashlib
import html
import re
from dataclasses import dataclass
from typing import Any
from urllib.parse import urlparse

import aiohttp

from .const import SOURCE_INDEX
from .engine import ValidationError

MAX_PDF_BYTES = 25 * 1024 * 1024
MAX_INDEX_BYTES = 2 * 1024 * 1024


class RetrievalError(Exception):
    """A bounded source request failed."""


def official_url(url: str) -> str:
    parsed = urlparse(url)
    if (
        parsed.scheme != "https"
        or parsed.hostname not in ("www.comed.com", "eudapi.comed.com")
        or parsed.port not in (None, 443)
        or parsed.username
        or parsed.password
    ):
        raise ValidationError("Only official HTTPS ComEd source URLs are allowed")
    return url


def discover_ratebook(text: str) -> str:
    """Read the public rates page CMS response, without running its JavaScript."""
    links = set(
        re.findall(
            r'https://www\.comed\.com/cdn/assets/[^\s"<>]+', html.unescape(text).replace("\\/", "/")
        )
    )
    links = {url for url in links if re.search(r"/\d{4}_Ratebook\.pdf(?:\?|$)", url)}
    if len(links) != 1:
        raise ValidationError("Current ratebook link is missing or ambiguous")
    return official_url(links.pop())


@dataclass(frozen=True)
class Document:
    url: str
    body: bytes | None
    metadata: dict[str, Any]


class SourceClient:
    def __init__(self, session: aiohttp.ClientSession):
        self.session = session

    async def fetch(
        self, url: str, cached: dict[str, Any] | None = None, *, maximum: int = MAX_PDF_BYTES
    ) -> Document:
        official_url(url)
        cached = cached or {}
        headers = {
            "User-Agent": "ha-comed-tariff/0.1 (+https://github.com/babgvant/ha-comed-tariff)"
        }
        if cached.get("etag"):
            headers["If-None-Match"] = cached["etag"]
        if cached.get("last_modified"):
            headers["If-Modified-Since"] = cached["last_modified"]
        for attempt in range(3):
            try:
                async with self.session.get(
                    url,
                    headers=headers,
                    allow_redirects=False,
                    timeout=aiohttp.ClientTimeout(total=90, connect=15, sock_read=45),
                ) as response:
                    if response.status == 304:
                        if not cached.get("checksum"):
                            raise RetrievalError("304 without a cached document")
                        return Document(url, None, dict(cached))
                    if response.status == 429 or response.status >= 500:
                        raise RetrievalError(f"Transient HTTP {response.status}")
                    if response.status != 200:
                        raise ValidationError(f"Source returned HTTP {response.status}")
                    chunks: list[bytes] = []
                    size = 0
                    async for chunk in response.content.iter_chunked(65536):
                        size += len(chunk)
                        if size > maximum:
                            raise ValidationError("Source exceeds document size limit")
                        chunks.append(chunk)
                    body = b"".join(chunks)
                    metadata = {
                        "etag": response.headers.get("ETag"),
                        "last_modified": response.headers.get("Last-Modified"),
                        "checksum": hashlib.sha256(body).hexdigest(),
                    }
                    if metadata["checksum"] == cached.get("checksum"):
                        return Document(url, None, {**cached, **metadata})
                    return Document(url, body, metadata)
            except (aiohttp.ClientError, TimeoutError, RetrievalError) as err:
                if attempt == 2:
                    raise RetrievalError(
                        f"Unable to retrieve {urlparse(url).path}: {type(err).__name__}"
                    ) from err
                await asyncio.sleep(2**attempt)
        raise AssertionError("Unreachable")

    async def ratebook(
        self, cache: dict[str, Any], override_url: str = ""
    ) -> tuple[Document, dict[str, Any]]:
        if override_url:
            return await self.fetch(override_url, cache.get(override_url)), dict(cache)
        index = await self.fetch(SOURCE_INDEX, cache.get(SOURCE_INDEX), maximum=MAX_INDEX_BYTES)
        metadata = dict(index.metadata)
        if index.body is not None:
            metadata["text"] = index.body.decode("utf-8")
        if "text" not in metadata:
            raise ValidationError("Missing cached source index")
        url = discover_ratebook(metadata["text"])
        new_cache = dict(cache)
        new_cache[SOURCE_INDEX] = metadata
        return await self.fetch(url, cache.get(url)), new_cache
