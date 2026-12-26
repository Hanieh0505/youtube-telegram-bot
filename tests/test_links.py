"""Temporary download links over real HTTP, and file clean-up."""
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import aiohttp
from aiohttp.test_utils import TestServer

from bot import storage
from bot.storage import Jobs, Links, TempFiles
from bot.web import create_app


class LinkTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.files = TempFiles(Path(temp.name))
        self.links = Links(self.files, ttl=60)
        self.server = TestServer(create_app(self.links, allowed_root=self.files.root))
        await self.server.start_server()
        self.http = aiohttp.ClientSession()
        self.addAsyncCleanup(self.server.close)
        self.addAsyncCleanup(self.http.close)
        self.now = 1000.0
        clock = mock.patch.object(storage, "time", mock.Mock(monotonic=lambda: self.now))
        clock.start()
        self.addCleanup(clock.stop)

    def make_link(self):
        path = self.files.new_folder() / "output.mp4"
        path.write_bytes(b"video-data" * 1000)
        return path, self.links.create(path, "فیلم من_360p.mp4")

    async def get(self, path, **kwargs):
        async with self.http.get(self.server.make_url(path), **kwargs) as response:
            return response.status, response.headers, await response.read()

    async def test_valid_link_downloads(self):
        path, token = self.make_link()
        status, headers, body = await self.get(f"/d/{token}")
        self.assertEqual((status, body), (200, path.read_bytes()))
        self.assertTrue(headers["Content-Disposition"].startswith("attachment;"))
        self.assertIn("filename*=UTF-8''%D9%81", headers["Content-Disposition"])
        self.assertEqual(headers["Content-Type"], "video/mp4")
        self.assertIn("no-store", headers["Cache-Control"])
        self.assertEqual(headers["X-Download-Options"], "noopen")
        async with self.http.head(self.server.make_url(f"/d/{token}")) as response:
            self.assertEqual(response.status, 200)
        status, _, body = await self.get(f"/d/{token}", headers={"Range": "bytes=0-4"})
        self.assertEqual((status, body), (206, b"video"))

    async def test_wrong_tokens(self):
        path, token = self.make_link()
        for bad in (f"/d/{token[:-1]}", f"/d/{token}x", "/d/", "/d", "/", f"/{path.parent.name}/output.mp4",
                    "/d/..%2f..%2f.env", f"/d/{path.parent.name}"):
            with self.subTest(bad):
                status, _, body = await self.get(bad)
                self.assertEqual(status, 404)
                self.assertNotIn(b"video-data", body)

    async def test_blocks_path_outside_root(self):
        with tempfile.NamedTemporaryFile(suffix=".mp4") as outside:
            outside.write(b"secret")
            outside.flush()
            token = self.links.create(Path(outside.name), "outside.mp4")
            status, _, body = await self.get(f"/d/{token}")
            self.assertEqual(status, 404)
            self.assertNotIn(b"secret", body)

    async def test_expired_link(self):
        path, token = self.make_link()
        self.now += 59
        self.assertEqual((await self.get(f"/d/{token}"))[0], 200)
        self.now += 1
        status, _, body = await self.get(f"/d/{token}")
        self.assertEqual(status, 404)
        self.assertNotIn(b"video-data", body)
        self.links.sweep()
        self.files.retry()
        self.assertFalse(path.parent.exists())
        self.assertEqual((await self.get(f"/d/{token}"))[0], 404)

    async def test_tokens_are_long_and_unique(self):
        tokens = {self.make_link()[1] for _ in range(20)}
        self.assertEqual(len(tokens), 20)
        self.assertTrue(all(len(x) >= 43 for x in tokens))

    async def test_file_in_use_is_deleted_later(self):
        path, _ = self.make_link()
        with path.open("rb"):
            self.files.discard(path.parent)
        self.files.retry()
        self.assertFalse(path.parent.exists())

    async def test_jobs(self):
        jobs = Jobs(self.files, ttl=60)
        job = jobs.create(1, "a")
        self.assertIsNone(jobs.create(1, "b"))
        jobs.done(job)
        self.assertIsNone(jobs.get(job.id, 2))
        newer = jobs.create_youtube(1, "dQw4w9WgXcQ", "b", sizes={"360": 100})
        self.assertEqual(newer.origin, "youtube")
        self.assertFalse(job.folder.exists())
        self.now += 100
        jobs.sweep()
        self.assertTrue(newer.folder.exists())
        jobs.done(newer)
        self.now += 60
        self.assertIsNone(jobs.get(newer.id, 1))
        jobs.sweep()
        self.assertFalse(newer.folder.exists())

    async def test_startup_cleanup_only_touches_job_folders(self):
        old = self.files.new_folder()
        other = self.files.root / "keep-me"
        other.mkdir()
        self.files.clear()
        self.assertFalse(old.exists())
        self.assertTrue(other.exists())


if __name__ == "__main__":
    unittest.main()
