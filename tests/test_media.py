"""Real FFmpeg conversions of a generated sample."""
import tempfile
import unittest
from pathlib import Path

from bot import media
from tests.sample import make


class MediaTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.dir = Path(self.folder.name)

    async def convert(self, source, quality):
        target = self.dir / f"out{quality}{media.suffix(quality)}"
        await media.convert(source, target, quality)
        return await media.probe(target)

    async def test_360_480_mp3(self):
        source = make(self.dir / "input")
        for quality, size in {"360": (640, 360), "480": (854, 480)}.items():
            info = await self.convert(source, quality)
            self.assertEqual((info.width, info.height), size)
            self.assertTrue(info.has_video and info.has_audio)
            self.assertAlmostEqual(info.duration, 3, delta=0.2)
        with self.assertRaises(media.MediaError):
            # MP3 is not in the list of accepted upload containers
            await media.probe(await self._mp3(source))
        info = await self._probe_mp3()
        self.assertEqual(info, ("mp3", "audio"))

    async def _mp3(self, source):
        target = self.dir / "out.mp3"
        await media.convert(source, target, "mp3")
        return target

    async def _probe_mp3(self):
        out = await media._run(
            "ffprobe", "-v", "error", "-show_entries", "stream=codec_name,codec_type",
            "-of", "csv=p=0", str(self.dir / "out.mp3"), timeout=30)
        return tuple(out.decode().strip().split(","))

    async def test_vertical_small_odd_and_silent(self):
        info = await self.convert(make(self.dir / "v", "720x1280", 1), "360")
        self.assertEqual((info.width, info.height), (360, 640))
        info = await self.convert(make(self.dir / "o", "321x241", 1, audio=False), "480")
        self.assertEqual(info.height, 240)  # not upscaled, even number
        self.assertEqual(info.width % 2, 0)
        self.assertFalse(info.has_audio)

    async def test_rejects_non_video_and_playlists(self):
        secret = make(self.dir / "secret.ts.mp4", seconds=1)
        for name, content in {
            "text": "not a video",
            "hls": f"#EXTM3U\n#EXT-X-TARGETDURATION:1\n#EXTINF:1,\n{secret.as_posix()}\n#EXT-X-ENDLIST\n",
            "concat": f"ffconcat version 1.0\nfile '{secret.as_posix()}'\n",
        }.items():
            path = self.dir / name
            path.write_text(content)
            with self.subTest(name), self.assertRaises(media.MediaError):
                await media.probe(path)

    async def test_failed_conversion_leaves_no_file(self):
        bad = self.dir / "bad"
        bad.write_bytes(b"x" * 1000)
        target = self.dir / "t.mp4"
        with self.assertRaises(media.MediaError):
            await media.convert(bad, target, "360")
        self.assertFalse(target.exists())


if __name__ == "__main__":
    unittest.main()
