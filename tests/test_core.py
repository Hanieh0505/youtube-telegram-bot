"""Settings, texts, database and YouTube search (against a fake local API)."""
import logging
import string
import tempfile
import unittest
from pathlib import Path

from aiohttp import web
from aiohttp.test_utils import TestServer

from bot import youtube as yt
from bot.config import ConfigError, RedactingFormatter, load_config
from bot.db import Database, Video
from bot.i18n import TEXTS

A = Video("aaaaaaaaaaa", "Title <A>", "Channel", "1:00", "https://i.ytimg.com/a.jpg")
B = Video("bbbbbbbbbbb", "ویدیو", "کانال", "2:00", "")


class ConfigTests(unittest.TestCase):
    def load(self, text, encoding="utf-8"):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder, ".env")
            path.write_text(text, encoding=encoding)
            return load_config(path)

    def test_values_and_defaults(self):
        config = self.load("BOT_TOKEN=abc\nPUBLIC_BASE_URL=https://x.example/\n", "utf-8-sig")
        self.assertEqual((config.bot_token, config.public_base_url), ("abc", "https://x.example"))
        self.assertEqual((config.max_youtube_mb, config.max_youtube_minutes), (500, 120))
        self.assertFalse(config.is_local)
        self.assertNotIn("abc", repr(config))
        config = self.load("WEB_PORT=9000\nMAX_YOUTUBE_MB=250\nMAX_YOUTUBE_MINUTES=45\n")
        self.assertEqual(config.public_base_url, "http://localhost:9000")
        self.assertEqual((config.max_youtube_mb, config.max_youtube_minutes), (250, 45))
        self.assertTrue(config.is_local)

    def test_bad_values(self):
        for text in (
            "WEB_PORT=abc",
            "LINK_TTL_MINUTES=0",
            "PUBLIC_BASE_URL=example.com",
            "MAX_YOUTUBE_MB=5",
            "MAX_YOUTUBE_MINUTES=0",
        ):
            with self.subTest(text), self.assertRaises(ConfigError):
                self.load(text)

    def test_logs_hide_secrets(self):
        record = logging.LogRecord("x", 20, "", 0, "url /bot%s/x", ("SECRET",), None)
        self.assertNotIn("SECRET", RedactingFormatter(["SECRET", ""]).format(record))


class TextTests(unittest.TestCase):
    def test_both_languages_complete(self):
        def fields(text):
            return {name for _, name, _, _ in string.Formatter().parse(text) if name}
        for key, texts in TEXTS.items():
            with self.subTest(key):
                self.assertEqual(set(texts), {"fa", "en"})
                self.assertTrue(texts["fa"] and texts["en"])
                self.assertEqual(fields(texts["fa"]), fields(texts["en"]))

    def test_no_internal_settings_shown_to_users(self):
        for key, texts in TEXTS.items():
            for text in texts.values():
                with self.subTest(key):
                    self.assertNotRegex(text, r"(?i)\bapi\b|\.env|_KEY|TOKEN|کلید")


class DatabaseTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.path = Path(self.folder.name, "sub", "bot.db")
        self.db = Database(self.path)
        await self.db.open()

    async def asyncTearDown(self):
        await self.db.close()
        self.folder.cleanup()

    async def test_saved_videos(self):
        await self.db.put_search("q", [A, B])
        self.assertTrue(await self.db.save(1, A.video_id))
        self.assertFalse(await self.db.save(1, A.video_id))
        self.assertTrue(await self.db.save(1, B.video_id))
        self.assertEqual(await self.db.list_saved(1, 5), [B, A])
        self.assertEqual(await self.db.list_saved(1, 1, 1), [A])
        self.assertEqual(await self.db.count_saved(2), 0)
        self.assertFalse(await self.db.unsave(2, A.video_id))
        self.assertTrue(await self.db.unsave(1, B.video_id))
        self.assertFalse(await self.db.is_saved(1, B.video_id))

    async def test_upsert_video(self):
        await self.db.upsert_video(A)
        self.assertEqual(await self.db.get_video(A.video_id), A)

    async def test_language_and_saved_survive_restart(self):
        await self.db.put_search("q", [A])
        await self.db.save(1, A.video_id)
        self.assertIsNone(await self.db.get_lang(1))
        await self.db.set_lang(1, "en")
        await self.db.set_lang(1, "fa")
        await self.db.close()
        await self.db.open()
        self.assertEqual(await self.db.get_lang(1), "fa")
        self.assertEqual(await self.db.list_saved(1, 5), [A])

    async def test_cache_expiry_keeps_saved(self):
        await self.db.put_search("q", [A, B])
        await self.db.save(1, A.video_id)
        self.assertEqual(await self.db.get_search("q", 60), [A, B])
        self.assertIsNone(await self.db.get_search("q", -1))
        await self.db.purge(-1)
        self.assertIsNone(await self.db.get_search("q", 60))
        self.assertIsNone(await self.db.get_video(B.video_id))
        self.assertEqual(await self.db.list_saved(1, 5), [A])


class YouTubeTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.calls = []
        self.failure = None
        app = web.Application()
        app.router.add_get("/{method}", self.reply)
        self.server = TestServer(app)
        await self.server.start_server()
        self.db = Database(":memory:")
        await self.db.open()
        self.client = yt.YouTube("KEY", self.db, str(self.server.make_url("")).rstrip("/"))

    async def asyncTearDown(self):
        await self.client.close()
        await self.db.close()
        await self.server.close()

    async def reply(self, request):
        self.calls.append(request)
        if self.failure:
            status, reason = self.failure
            return web.json_response({"error": {"errors": [{"reason": reason}]}}, status=status)
        ids = [f"video00000{n}" for n in range(5)]
        if request.match_info["method"] == "search":
            return web.json_response({"items": [{"id": {"videoId": i}} for i in ids]})
        return web.json_response({"items": [{
            "id": i,
            "snippet": {"title": i, "channelTitle": "C", "thumbnails": {"high": {"url": "https://t/x.jpg"}}},
            "contentDetails": {"duration": "PT4M5S"},
        } for i in reversed(ids)]})

    async def test_search_order_cache_and_key(self):
        first = await self.client.search("Hello  World")
        self.assertEqual([v.video_id for v in first], [f"video00000{n}" for n in range(5)])
        self.assertEqual(first[0].duration, "4:05")
        self.assertEqual(first[0].url, "https://www.youtube.com/watch?v=video000000")
        self.assertEqual(await self.client.search(" hello world "), first)
        self.assertEqual(len(self.calls), 2)
        for call in self.calls:
            self.assertEqual(call.headers["X-Goog-Api-Key"], "KEY")
            self.assertNotIn("KEY", str(call.url))

    async def test_fallback_used_when_key_missing(self):
        async def fallback(query, limit):
            return [A]

        client = yt.YouTube("", self.db, search_fallback=fallback)
        self.assertEqual(await client.search("fallback query"), [A])

    async def test_errors(self):
        cases = {
            (403, "quotaExceeded"): yt.QuotaExceeded,
            (400, "keyInvalid"): yt.KeyInvalid,
            (403, "accessNotConfigured"): yt.KeyInvalid,
            (500, "backendError"): yt.YouTubeError,
        }
        for failure, expected in cases.items():
            self.failure = failure
            with self.subTest(failure), self.assertRaises(yt.YouTubeError) as caught:
                await self.client.search("x y")
            self.assertIs(type(caught.exception), expected)
        self.failure = None
        self.assertEqual(len(await self.client.search("x y")), 5)

    async def test_missing_key_makes_no_request(self):
        client = yt.YouTube("", self.db)
        with self.assertRaises(yt.KeyMissing):
            await client.search("abc")

    def test_duration(self):
        for iso, text in {"PT1H2M3S": "1:02:03", "PT9S": "0:09", "P1DT1S": "24:00:01",
                          "P0D": "", "bad": ""}.items():
            self.assertEqual(yt.format_duration(iso), text)


if __name__ == "__main__":
    unittest.main()
