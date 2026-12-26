"""Whole conversations through aiogram against a fake local Telegram server."""
import json
import logging
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import aiohttp
from aiogram import Bot, Dispatcher
from aiogram.client.session.aiohttp import AiohttpSession
from aiogram.client.telegram import TelegramAPIServer
from aiohttp import web
from aiohttp.test_utils import TestServer
from aiogram.types import Update

from bot import downloader
from bot.config import Config
from bot.db import Database, Video
from bot.handlers import App, create_router, output_name
from bot.i18n import t
from bot.storage import Jobs, Links, TempFiles
from bot.web import create_app
from bot.youtube import YouTube
from tests.sample import make

TOKEN = "123456:TEST-not-a-real-token"
CHAT = {"id": 7, "type": "private", "first_name": "U"}
USER = {"id": 7, "is_bot": False, "first_name": "U", "language_code": "en"}


class BotTests(unittest.IsolatedAsyncioTestCase):
    @classmethod
    def setUpClass(cls):
        logging.disable(logging.CRITICAL)
        cls.samples = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.samples.cleanup)
        cls.video = make(Path(cls.samples.name, "a"), seconds=2).read_bytes()
        cls.silent = make(Path(cls.samples.name, "b"), seconds=1, audio=False).read_bytes()

    async def asyncSetUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.calls, self.fail, self.upload, self.updates = [], set(), self.video, 0
        telegram = web.Application(client_max_size=100_000_000)
        telegram.router.add_post("/bot{token}/{method}", self.api)
        telegram.router.add_get("/file/bot{token}/{path:.*}", self.file)
        server = TestServer(telegram)
        await server.start_server()
        self.addAsyncCleanup(server.close)
        session = AiohttpSession(api=TelegramAPIServer.from_base(str(server.make_url("")).rstrip("/")))
        self.bot = Bot(TOKEN, session=session)
        self.addAsyncCleanup(session.close)
        self.db = Database(":memory:")
        await self.db.open()
        self.addAsyncCleanup(self.db.close)
        self.files = TempFiles(Path(temp.name))
        links = Links(self.files, 60)
        self.server = TestServer(create_app(links, allowed_root=self.files.root))
        await self.server.start_server()
        self.addAsyncCleanup(self.server.close)
        config = Config(public_base_url=str(self.server.make_url("")).rstrip("/"))
        self.app = App(config, self.db, YouTube("", self.db), Jobs(self.files), links)
        self.dispatcher = Dispatcher()
        self.dispatcher.include_router(create_router())

    # --- fake Telegram ---
    async def api(self, request):
        method, data = request.match_info["method"], {}
        for key, value in (await request.post()).items():
            data[key] = (value.filename, value.file.read()) if hasattr(value, "file") else value
        self.calls.append((method, data))
        if method in self.fail:
            return web.json_response(
                {"ok": False, "error_code": 400, "description": "Bad Request: failed"}, status=400)
        if method == "getFile":
            result = {"file_id": "f", "file_unique_id": "u", "file_path": "videos/f.mp4"}
        elif method == "answerCallbackQuery":
            result = True
        else:
            result = {"message_id": 50, "date": 1, "chat": CHAT, "text": "x"}
        return web.json_response({"ok": True, "result": result})

    async def file(self, request):
        return web.Response(body=self.upload)

    # --- user actions ---
    async def feed(self, **event):
        self.updates += 1
        self.calls.clear()
        update = Update.model_validate({"update_id": self.updates, **event}, context={"bot": self.bot})
        await self.dispatcher.feed_update(self.bot, update, app=self.app)

    async def send(self, **content):
        await self.feed(message={"message_id": 1, "date": 1, "chat": CHAT, "from": USER, **content})

    async def press(self, data, user=USER):
        await self.feed(callback_query={
            "id": "1", "from": user, "chat_instance": "1", "data": data,
            "message": {"message_id": 50, "date": 1, "chat": CHAT, "text": "x"}})

    async def send_video(self, size=1000, name="My: film.mp4"):
        await self.send(video={"file_id": "f", "file_unique_id": "u", "width": 1, "height": 1,
                               "duration": 1, "file_size": size, "file_name": name})

    # --- what the user sees ---
    def texts(self):
        return [d.get("text") or d.get("caption") for _, d in self.calls if "text" in d or "caption" in d]

    def buttons(self):
        markups = [json.loads(d["reply_markup"]) for _, d in self.calls if d.get("reply_markup")]
        return [b.get("callback_data") or b.get("url") for b in sum(markups[-1]["inline_keyboard"], [])]

    def sent(self, method):
        return [d for m, d in self.calls if m == method]

    def folders(self):
        return list(self.files.root.iterdir())

    async def ready(self, quality="360"):
        await self.send_video()
        choice = next(b for b in self.buttons() if b.endswith(quality))
        await self.press(choice)
        return choice.split(":")[1]

    # --- tests ---
    async def test_start_and_language(self):
        await self.send(text="/start")
        self.assertEqual(self.buttons(), ["lang:fa", "lang:en"])
        await self.press("lang:fa")
        self.assertIn(t("fa", "menu"), self.texts())
        self.assertEqual(self.buttons(), ["menu:search", "saved:0", "menu:process", "menu:lang"])
        for action in ("search", "process", "lang", "home"):
            await self.press(f"menu:{action}")
            self.assertTrue(self.buttons())

    async def test_search_save_and_download_button(self):
        videos = [Video(f"video00000{n}", f"T<{n}>", "C&C", "1:00", "https://t/x.jpg") for n in range(6)]
        await self.db.put_search("cats", videos[:5])
        await self.send(text="Cats")
        photos = self.sent("sendPhoto")
        self.assertEqual(len(photos), 5)
        for part in ("T&lt;0&gt;", "C&amp;C", "1:00", "https://www.youtube.com/watch?v=video000000"):
            self.assertIn(part, photos[0]["caption"])
        self.assertIn("dl:video000000", photos[0]["reply_markup"])
        self.assertIn("save:video000000", photos[0]["reply_markup"])
        self.fail = {"sendPhoto"}  # a broken thumbnail still gives five results
        await self.send(text="Cats")
        self.assertEqual(sum("watch?v=" in d["text"] for d in self.sent("sendMessage")), 5)
        self.fail = set()
        await self.db.put_search("more", videos)
        for video in videos:
            await self.press(f"save:{video.video_id}")
        await self.press("save:video000000")
        self.assertIn(t("en", "saved_already"), self.texts())
        await self.send(text="/saved")
        self.assertIn("(6)", self.texts()[0])
        self.assertIn("dl:video000005", self.buttons())
        self.assertIn("saved:1", self.buttons())
        await self.press("saved:1")
        self.assertIn("saved:0", self.buttons())
        await self.press("unsave:1:video000000")
        self.assertIn("(5)", self.texts()[0])
        self.assertNotIn("saved:1", self.buttons())

    async def test_youtube_search_pick_quality_and_direct_link(self):
        video = Video("dQw4w9WgXcQ", "Demo Clip", "Test Channel", "0:02", "")
        details = downloader.VideoDetails(
            video=video, duration_seconds=2, is_live=False, sizes={"360": 500_000, "720": 2_000_000}
        )

        async def fake_probe(vid):
            return details

        async def fake_download(vid, quality, folder, max_bytes, max_seconds, on_progress=None):
            if on_progress is not None:
                await on_progress(50, "downloading")
            out = folder / "output.mp4"
            out.write_bytes(self.video)
            return out

        with (
            mock.patch.object(downloader, "available", return_value=True),
            mock.patch.object(downloader, "probe_video", fake_probe),
            mock.patch.object(downloader, "download_video", fake_download),
        ):
            await self.send(text=video.url)
            choices = self.buttons()
            self.assertTrue(any(b.endswith(":360") for b in choices))
            self.assertTrue(any(b.endswith(":720") for b in choices))
            self.assertTrue(any(b.endswith(":1080") for b in choices))
            self.assertTrue(any(b.endswith(":mp3") for b in choices))
            pick = next(b for b in choices if b.endswith(":720"))
            job_id = pick.split(":")[1]
            await self.press(pick)
            self.assertEqual(self.buttons(), [f"d:{job_id}:tg", f"d:{job_id}:link"])
            await self.press(f"d:{job_id}:link")
            text = self.texts()[-1]
            url = next(line for line in text.splitlines() if line.startswith("http"))
            async with aiohttp.ClientSession() as http, http.get(url) as response:
                self.assertEqual(response.status, 200)
                self.assertIn("Demo Clip_720p.mp4", response.headers["Content-Disposition"])

    async def test_missing_key_and_invalid_youtube_link(self):
        await self.send(text="something new")
        self.assertIn(t("en", "key_missing"), self.texts())
        await self.send(text="https://www.youtube.com/playlist?list=PL123")
        self.assertEqual(self.texts(), [t("en", "yt_invalid_link")])

    async def test_telegram_delivery(self):
        for quality, method, field, name in (
            ("360", "sendVideo", "video", "My_ film_360p.mp4"),
            ("480", "sendVideo", "video", "My_ film_480p.mp4"),
            ("mp3", "sendAudio", "audio", "My_ film_MP3.mp3"),
        ):
            with self.subTest(quality):
                job_id = await self.ready(quality)
                self.assertEqual(self.buttons(), [f"d:{job_id}:tg", f"d:{job_id}:link"])
                await self.press(f"d:{job_id}:tg")
                [call] = self.sent(method)
                files = [v for v in call.values() if isinstance(v, tuple)]
                self.assertEqual(files[0][0], name)
                self.assertGreater(len(files[0][1]), 5000)
                self.assertIn(t("en", "sent"), self.texts())
                self.assertEqual(self.folders(), [])

    async def test_failed_send_keeps_file(self):
        job_id = await self.ready()
        self.fail = {"sendVideo"}
        await self.press(f"d:{job_id}:tg")
        self.assertIn(t("en", "send_failed"), self.texts()[-1])
        self.fail = set()
        await self.press(f"d:{job_id}:tg")
        self.assertIn(t("en", "sent"), self.texts())

    async def test_link_delivery(self):
        job_id = await self.ready()
        await self.press(f"d:{job_id}:link")
        text = self.texts()[-1]
        self.assertIn(t("en", "link_local_note").strip(), text)
        url = next(line for line in text.splitlines() if line.startswith("http"))
        [folder] = self.folders()
        self.assertEqual([p.name for p in folder.iterdir()], ["output.mp4"])  # the upload is gone
        async with aiohttp.ClientSession() as http, http.get(url) as response:
            self.assertEqual(response.status, 200)
            self.assertIn('attachment; filename="My_ film_360p.mp4"', response.headers["Content-Disposition"])
            self.assertEqual(await response.read(), (folder / "output.mp4").read_bytes())

    async def test_output_too_large(self):
        self.app.max_telegram_bytes = 1000
        job_id = await self.ready("480")
        self.assertIn("50 MB limit", self.texts()[-1])
        self.assertEqual(self.buttons(), [f"q:{job_id}:360", f"q:{job_id}:mp3", f"d:{job_id}:link"])
        await self.press(f"d:{job_id}:tg")  # a forged press cannot get around the limit
        self.assertFalse(self.sent("sendVideo"))
        await self.press(f"q:{job_id}:360")
        self.assertEqual(self.buttons(), [f"q:{job_id}:mp3", f"d:{job_id}:link"])

    async def test_rejected_uploads(self):
        await self.send_video(size=21_000_000)
        self.assertEqual(self.texts(), [t("en", "input_too_large")])
        await self.send(document={"file_id": "f", "file_unique_id": "u", "file_name": "a.pdf"})
        self.assertEqual(self.texts(), [t("en", "unsupported")])
        await self.send(sticker={"file_id": "f", "file_unique_id": "u", "type": "regular", "width": 1,
                                 "height": 1, "is_animated": False, "is_video": False})
        self.assertEqual(self.texts(), [t("en", "unsupported")])
        self.upload = b"this is not a video"
        await self.send_video()
        self.assertIn(t("en", "unsupported"), self.texts())
        self.assertFalse(self.files.root.exists() and self.folders())

    async def test_silent_video_and_foreign_or_old_jobs(self):
        self.upload = self.silent
        await self.send_video()
        mp3 = next(b for b in self.buttons() if b.endswith("mp3"))
        await self.press(mp3)
        self.assertIn(t("en", "no_audio"), self.texts())
        await self.press(mp3, user={**USER, "id": 8})
        self.assertIn(t("en", "expired_job"), self.texts())
        await self.press("d:000000000000:tg")
        self.assertIn(t("en", "expired_job"), self.texts())

    def test_file_names(self):
        self.assertEqual(output_name("../../x", "360"), "x_360p.mp4")
        self.assertEqual(output_name("???", "mp3"), "video_MP3.mp3")
        self.assertEqual(output_name("فیلم", "480"), "فیلم_480p.mp4")


if __name__ == "__main__":
    unittest.main()
