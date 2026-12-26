"""YouTube search through the official Data API v3, with optional yt-dlp fallback."""
import asyncio
import logging
import re
import unicodedata
from collections.abc import Awaitable, Callable

import aiohttp

from .db import Database, Video

log = logging.getLogger(__name__)

API = "https://www.googleapis.com/youtube/v3"
RESULTS = 5
CACHE_SECONDS = 24 * 3600

SearchFallback = Callable[[str, int], Awaitable[list[Video]]]


class YouTubeError(Exception):
    """`key` names the text in i18n that explains the problem."""
    key = "youtube_down"


class KeyMissing(YouTubeError):
    key = "key_missing"


class KeyInvalid(YouTubeError):
    key = "key_invalid"


class QuotaExceeded(YouTubeError):
    key = "quota"


def normalize(query: str) -> str:
    return " ".join(unicodedata.normalize("NFKC", query).casefold().split())


def format_duration(iso: str) -> str:
    """PT1H2M3S -> 1:02:03. Live streams report P0D and give an empty string."""
    match = re.fullmatch(r"P(?:(\d+)D)?(?:T(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?)?", iso or "")
    if not match:
        return ""
    days, hours, minutes, seconds = (int(x or 0) for x in match.groups())
    hours += days * 24
    if not (hours or minutes or seconds):
        return ""
    return f"{hours}:{minutes:02}:{seconds:02}" if hours else f"{minutes}:{seconds:02}"


class YouTube:
    def __init__(
        self,
        api_key: str,
        db: Database,
        api: str = API,
        search_fallback: SearchFallback | None = None,
    ):
        self._key = api_key
        self._db = db
        self._api = api
        self._search_fallback = search_fallback
        self._session: aiohttp.ClientSession | None = None

    async def close(self) -> None:
        if self._session:
            await self._session.close()

    async def search(self, query: str) -> list[Video]:
        query = normalize(query)
        cached = await self._db.get_search(query, CACHE_SECONDS)
        if cached is not None:
            return cached
        try:
            if not self._key:
                raise KeyMissing
            found = await self._get(
                "search", part="id", type="video", maxResults=str(RESULTS), q=query
            )
            ids = [item["id"]["videoId"] for item in found.get("items", [])]
            videos: list[Video] = []
            if ids:
                details = await self._get("videos", part="snippet,contentDetails", id=",".join(ids))
                by_id = {item["id"]: item for item in details.get("items", [])}
                videos = [self._video(by_id[i]) for i in ids if i in by_id]
        except (KeyMissing, KeyInvalid, QuotaExceeded) as error:
            if self._search_fallback is None:
                raise
            log.info("YouTube API unavailable (%s); trying fallback search", type(error).__name__)
            try:
                videos = await self._search_fallback(query, RESULTS)
            except Exception as fallback_error:
                log.warning("Fallback search failed: %s", fallback_error)
                raise error from None
        await self._db.put_search(query, videos)
        return videos

    @staticmethod
    def _video(item: dict) -> Video:
        snippet = item["snippet"]
        thumbs = snippet.get("thumbnails", {})
        thumb = next((thumbs[s]["url"] for s in ("high", "medium", "default") if s in thumbs), "")
        return Video(
            item["id"], snippet["title"], snippet["channelTitle"],
            format_duration(item.get("contentDetails", {}).get("duration", "")), thumb,
        )

    async def _get(self, method: str, **params: str) -> dict:
        if self._session is None:
            self._session = aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=20))
        try:
            # The key goes in a header, so it never shows up in a URL or a log.
            async with self._session.get(
                f"{self._api}/{method}", params=params, headers={"X-Goog-Api-Key": self._key}
            ) as response:
                if response.status == 200:
                    return await response.json()
                try:
                    error = (await response.json(content_type=None))["error"]
                    reasons = {e.get("reason", "") for e in error.get("errors", [])}
                    reasons |= {d.get("reason", "") for d in error.get("details", [])}
                except (ValueError, KeyError, TypeError, AttributeError):
                    reasons = set()
                status = response.status
        except (aiohttp.ClientError, asyncio.TimeoutError, ValueError) as error:
            raise YouTubeError(type(error).__name__) from None
        if reasons & {"quotaExceeded", "dailyLimitExceeded"}:
            raise QuotaExceeded
        if reasons & {"keyInvalid", "API_KEY_INVALID", "accessNotConfigured", "SERVICE_DISABLED",
                      "API_KEY_SERVICE_BLOCKED", "ipRefererBlocked"}:
            raise KeyInvalid
        raise YouTubeError(f"HTTP {status}")
