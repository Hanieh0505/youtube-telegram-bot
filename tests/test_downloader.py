"""Unit tests for URL validation, quality selectors and size estimation (no network)."""
import unittest

from bot import downloader as dl
from bot.i18n import TEXTS
import string


class DownloaderUnitTests(unittest.TestCase):
    def test_extract_video_id_valid_urls(self):
        vid = "dQw4w9WgXcQ"
        cases = [
            f"https://www.youtube.com/watch?v={vid}",
            f"https://youtube.com/watch?list=PL123&v={vid}&t=30",
            f"https://m.youtube.com/watch?v={vid}",
            f"https://music.youtube.com/watch?v={vid}",
            f"https://youtu.be/{vid}?si=abc",
            f"https://www.youtube.com/shorts/{vid}",
            f"https://www.youtube.com/embed/{vid}",
            f"https://www.youtube.com/live/{vid}",
            f"youtu.be/{vid}",
        ]
        for url in cases:
            with self.subTest(url=url):
                self.assertEqual(dl.extract_video_id(url), vid)
                self.assertEqual(dl.canonical_url(vid), f"https://www.youtube.com/watch?v={vid}")

    def test_extract_video_id_rejects_unsafe_or_invalid_inputs(self):
        bad = [
            "",
            "how to cook pasta",
            "https://evil-youtube.com/watch?v=dQw4w9WgXcQ",
            "https://youtube.com.evil.test/watch?v=dQw4w9WgXcQ",
            "javascript:alert(1)",
            "file:///etc/passwd",
            "https://www.youtube.com/watch?v=short",
            "https://www.youtube.com/playlist?list=PL1234567890",
            "https://youtu.be/dQw4w9WgXcQ extra",
            "https://www.youtube.com/watch?v=bad!id$here",
        ]
        for text in bad:
            with self.subTest(text=text):
                self.assertIsNone(dl.extract_video_id(text))

    def test_format_duration_seconds(self):
        self.assertEqual(dl.format_duration_seconds(0), "")
        self.assertEqual(dl.format_duration_seconds(9), "0:09")
        self.assertEqual(dl.format_duration_seconds(245), "4:05")
        self.assertEqual(dl.format_duration_seconds(3723), "1:02:03")

    def test_estimate_sizes(self):
        sample = {
            "duration": 100,
            "formats": [
                {"height": 360, "vcodec": "avc1", "acodec": "mp4a", "ext": "mp4", "filesize": 6_000_000},
                {"height": 720, "vcodec": "avc1", "acodec": "none", "ext": "mp4", "filesize": 20_000_000},
                {"height": 1080, "vcodec": "avc1", "acodec": "none", "ext": "mp4", "filesize": 55_000_000},
                {"vcodec": "none", "acodec": "mp4a", "ext": "m4a", "abr": 128, "filesize": 1_600_000},
            ],
        }
        sizes = dl.estimate_sizes(sample)
        self.assertEqual(sizes["360"], 6_000_000)
        self.assertEqual(sizes["720"], 21_600_000)
        self.assertEqual(sizes["1080"], 56_600_000)
        self.assertEqual(sizes["mp3"], 1_600_000)

    def test_format_selector_respects_merge(self):
        self.assertIn("bestvideo[height<=720]", dl.format_selector("720", allow_merge=True))
        self.assertNotIn("+", dl.format_selector("720", allow_merge=False))
        self.assertEqual(dl.format_selector("mp3"), "bestaudio/best")

    def test_parse_progress_percent(self):
        self.assertEqual(dl.parse_progress_percent("PROG: 42.6%"), 43)
        self.assertEqual(dl.parse_progress_percent("[download]  100% of   8.3MiB"), 100)
        self.assertEqual(dl.parse_progress_percent("[download]   0.4% of  10.0MiB"), 0)
        self.assertIsNone(dl.parse_progress_percent("[Merger] Merging formats into output.mp4"))
        self.assertIsNone(dl.parse_progress_percent(""))

    def test_i18n_complete_and_clean(self):
        def fields(text):
            return {name for _, name, _, _ in string.Formatter().parse(text) if name}

        for key, texts in TEXTS.items():
            with self.subTest(key=key):
                self.assertEqual(set(texts), {"fa", "en"})
                self.assertTrue(texts["fa"] and texts["en"])
                self.assertEqual(fields(texts["fa"]), fields(texts["en"]))
                for value in texts.values():
                    self.assertNotRegex(value, r"(?i)\bapi\b|\.env|_KEY|TOKEN|کلید")


if __name__ == "__main__":
    unittest.main()
