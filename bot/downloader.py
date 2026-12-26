"""YouTube metadata lookup, search fallback and downloading through yt-dlp."""
import asyncio
import importlib.util
import json
import re
import shutil
import sys
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from . import media
from .db import Video

ProgressCallback = Callable[[int, str], Awaitable[None]]
PROGRESS_RE = re.compile(r"(?:PROG:|\[download\])\s*(\d{1,3}(?:\.\d+)?)%")

TIMEOUT = 15 * 60
PROBE_TIMEOUT = 45
SEARCH_TIMEOUT = 45

YT_QUALITIES = ("360", "480", "720", "1080", "mp3")
YT_LOWER: dict[str, tuple[str, ...]] = {
    "1080": ("720", "480", "360", "mp3"),
    "720": ("480", "360", "mp3"),
    "480": ("360", "mp3"),
    "360": ("mp3",),
    "mp3": (),
}

VIDEO_ID_RE = re.compile(r"^[A-Za-z0-9_-]{11}$")
YOUTUBE_HOSTS = {
    "youtube.com",
    "www.youtube.com",
    "m.youtube.com",
    "music.youtube.com",
    "youtu.be",
}
YOUTUBE_HINT_RE = re.compile(r"(?:https?://|www\.)\S*youtu|youtu\.be/|youtube\.com/", re.I)

SAFE_FLAGS = (
    "--no-config",
    "--no-exec",
    "--no-playlist",
    "--no-warnings",
    "--socket-timeout", "20",
    "--retries", "2",
    "--fragment-retries", "2",
)


class DownloadError(Exception):
    """`key` names the text in i18n that explains the problem."""
    key = "yt_download_failed"


class ToolMissing(DownloadError):
    key = "ytdlp_missing"


class TooLarge(DownloadError):
    key = "yt_too_large"


class TooLong(DownloadError):
    key = "yt_too_long"


class LiveUnsupported(DownloadError):
    key = "yt_live_unsupported"


class Unavailable(DownloadError):
    key = "yt_unavailable"


class BotCheck(DownloadError):
    key = "yt_bot_check"


class FormatUnavailable(DownloadError):
    key = "yt_format_unavailable"


@dataclass(frozen=True)
class VideoDetails:
    video: Video
    duration_seconds: int = 0
    is_live: bool = False
    sizes: dict[str, int] = field(default_factory=dict)


def is_valid_video_id(video_id: str) -> bool:
    return bool(VIDEO_ID_RE.fullmatch(video_id or ""))


def looks_like_youtube_url(text: str) -> bool:
    return bool(YOUTUBE_HINT_RE.search(text or ""))


def extract_video_id(text: str) -> str | None:
    """Strictly parse a YouTube URL and return its 11-character video ID, or None."""
    raw = (text or "").strip()
    if not raw or any(ch.isspace() for ch in raw):
        return None
    candidate = raw if "://" in raw else f"https://{raw}"
    try:
        parts = urlsplit(candidate)
    except ValueError:
        return None
    if parts.scheme not in {"http", "https"}:
        return None
    host = (parts.hostname or "").lower()
    if host not in YOUTUBE_HOSTS:
        return None

    segments = [seg for seg in parts.path.split("/") if seg]
    vid: str | None = None
    if host == "youtu.be":
        vid = segments[0] if segments else None
    elif parts.path == "/watch":
        values = parse_qs(parts.query).get("v", [])
        vid = values[0] if values else None
    elif len(segments) >= 2 and segments[0] in {"shorts", "embed", "live", "v"}:
        vid = segments[1]

    return vid if vid and is_valid_video_id(vid) else None


def canonical_url(video_id: str) -> str:
    if not is_valid_video_id(video_id):
        raise Unavailable("invalid video id")
    return f"https://www.youtube.com/watch?v={video_id}"


def _ytdlp_cmd() -> list[str] | None:
    if importlib.util.find_spec("yt_dlp") is not None:
        return [sys.executable, "-m", "yt_dlp"]
    binary = shutil.which("yt-dlp")
    return [binary] if binary else None


def available() -> bool:
    return _ytdlp_cmd() is not None


def _js_runtime_args() -> tuple[str, ...]:
    """Enable an installed JavaScript runtime so yt-dlp can unlock all YouTube formats."""
    if shutil.which("deno"):
        return ()  # Deno is enabled by default in yt-dlp.
    for runtime in ("node", "bun"):
        if shutil.which(runtime):
            return ("--js-runtimes", runtime)
    if shutil.which("qjs"):
        return ("--js-runtimes", "quickjs")
    return ()


def has_js_runtime() -> bool:
    return any(shutil.which(name) for name in ("deno", "node", "bun", "qjs"))


def parse_progress_percent(line: str) -> int | None:
    """Extract a 0..100 integer percentage from a yt-dlp progress output line."""
    match = PROGRESS_RE.search(line or "")
    if not match:
        return None
    try:
        value = float(match.group(1))
    except ValueError:
        return None
    return max(0, min(100, int(round(value))))


def suffix(quality: str) -> str:
    return ".mp3" if quality == "mp3" else ".mp4"


def label(quality: str) -> str:
    return "MP3" if quality == "mp3" else f"{quality}p"


def format_duration_seconds(seconds: int | float | None) -> str:
    if not seconds or seconds <= 0:
        return ""
    total = int(round(seconds))
    hours, rem = divmod(total, 3600)
    minutes, secs = divmod(rem, 60)
    return f"{hours}:{minutes:02}:{secs:02}" if hours else f"{minutes}:{secs:02}"


def _format_bytes(fmt: dict, duration: float) -> int:
    size = fmt.get("filesize") or fmt.get("filesize_approx") or 0
    if size and size > 0:
        return int(size)
    tbr = fmt.get("tbr") or 0
    if tbr and duration > 0:
        return int((float(tbr) * 1000 / 8) * duration)
    return 0


def estimate_sizes(info: dict) -> dict[str, int]:
    """Estimate output file sizes (bytes) per quality option from yt-dlp metadata."""
    formats = info.get("formats") or []
    duration = float(info.get("duration") or 0)
    if not formats:
        return {}

    audio_only = [
        f for f in formats
        if f.get("acodec") not in (None, "none") and f.get("vcodec") in (None, "none")
    ]
    best_audio = max(
        audio_only,
        key=lambda f: (1 if f.get("ext") == "m4a" else 0, float(f.get("abr") or f.get("tbr") or 0)),
        default=None,
    )
    best_audio_bytes = _format_bytes(best_audio, duration) if best_audio else 0

    sizes: dict[str, int] = {}
    if duration > 0:
        # 128 kbps MP3 ~ 16,000 bytes/sec plus light container overhead.
        sizes["mp3"] = int(duration * 16_000)
    elif best_audio_bytes:
        sizes["mp3"] = best_audio_bytes

    for q in ("360", "480", "720", "1080"):
        target_h = int(q)
        # Prefer progressive MP4 at or below target height, else video-only + audio.
        prog = [
            f for f in formats
            if (f.get("height") or 0) <= target_h
            and f.get("vcodec") not in (None, "none")
            and f.get("acodec") not in (None, "none")
            and (f.get("height") or 0) > 0
        ]
        v_only = [
            f for f in formats
            if (f.get("height") or 0) <= target_h
            and f.get("vcodec") not in (None, "none")
            and f.get("acodec") in (None, "none")
            and (f.get("height") or 0) > 0
        ]
        best_v = max(
            v_only,
            key=lambda f: (
                int(f.get("height") or 0),
                1 if str(f.get("vcodec") or "").startswith("avc1") else 0,
                float(f.get("tbr") or 0),
            ),
            default=None,
        )
        best_p = max(
            prog,
            key=lambda f: (
                int(f.get("height") or 0),
                1 if f.get("ext") == "mp4" else 0,
                float(f.get("tbr") or 0),
            ),
            default=None,
        )
        chosen = 0
        if best_v and (not best_p or (best_v.get("height") or 0) >= (best_p.get("height") or 0)):
            vb = _format_bytes(best_v, duration)
            if vb:
                chosen = vb + best_audio_bytes
        elif best_p:
            chosen = _format_bytes(best_p, duration)
        if chosen > 0:
            sizes[q] = chosen
    return sizes


def format_selector(quality: str, allow_merge: bool = True) -> str:
    if quality == "mp3":
        return "bestaudio/best"
    height = int(quality)
    if not allow_merge:
        return f"best[height<={height}][ext=mp4]/best[height<={height}]"
    return (
        f"bestvideo[height<={height}][vcodec^=avc1]+bestaudio[acodec^=mp4a]/"
        f"bestvideo[height<={height}][ext=mp4]+bestaudio[ext=m4a]/"
        f"best[height<={height}][ext=mp4]/"
        f"bestvideo[height<={height}]+bestaudio/"
        f"best[height<={height}]"
    )


def _classify_error(stderr: str) -> DownloadError:
    low = (stderr or "").lower()
    if any(m in low for m in ("file is larger than max-filesize", "max-filesize")):
        return TooLarge()
    if any(m in low for m in ("sign in to confirm you're not a bot", "confirm you’re not a bot")):
        return BotCheck(stderr[-400:])
    if any(m in low for m in ("requested format is not available", "no video formats found")):
        return FormatUnavailable(stderr[-400:])
    if any(m in low for m in (
        "video unavailable",
        "private video",
        "this video has been removed",
        "members-only",
        "sign in to confirm your age",
        "copyright",
    )):
        return Unavailable()
    if "live event" in low or "is live" in low:
        return LiveUnsupported()
    return DownloadError(stderr[-400:])


async def _run(*args: str, timeout: float) -> bytes:
    cmd = _ytdlp_cmd()
    if cmd is None:
        raise ToolMissing()
    process = await asyncio.create_subprocess_exec(
        *cmd,
        *_js_runtime_args(),
        *args,
        stdin=asyncio.subprocess.DEVNULL,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    try:
        out, err = await asyncio.wait_for(process.communicate(), timeout)
    except asyncio.TimeoutError:
        raise DownloadError("timeout") from None
    finally:
        if process.returncode is None:
            process.kill()
            await process.wait()
    if process.returncode:
        err_text = err.decode("utf-8", "replace").strip()
        out_text = out.decode("utf-8", "replace").strip()
        detail = err_text or out_text or f"exit code {process.returncode}"
        raise _classify_error(detail)
    return out


async def _run_with_progress(
    *args: str,
    timeout: float,
    on_progress: ProgressCallback | None,
) -> None:
    cmd = _ytdlp_cmd()
    if cmd is None:
        raise ToolMissing()
    process = await asyncio.create_subprocess_exec(
        *cmd,
        *_js_runtime_args(),
        *args,
        stdin=asyncio.subprocess.DEVNULL,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    tail_out: list[str] = []
    stream_index = 0
    last_raw = 0

    async def read_stdout() -> None:
        nonlocal stream_index, last_raw
        assert process.stdout is not None
        while True:
            raw = await process.stdout.readline()
            if not raw:
                break
            line = raw.decode("utf-8", "replace").strip()
            if not line:
                continue
            if on_progress is not None:
                if line.startswith("[download] Destination:"):
                    stream_index += 1
                    last_raw = 0
                    continue
                if line.startswith("[Merger]"):
                    await on_progress(96, "merging")
                    continue
                if line.startswith("[ExtractAudio]"):
                    await on_progress(95, "converting")
                    continue
                pct = parse_progress_percent(line)
                if pct is not None:
                    if stream_index <= 1 and pct < last_raw:
                        # Fallback detection when stream switches without Destination line.
                        stream_index = 2
                    last_raw = pct
                    if stream_index >= 2:
                        overall = 50 + int(pct * 0.45)
                    else:
                        overall = int(pct * 0.90) if stream_index == 0 else int(pct * 0.50)
                    await on_progress(min(95, overall), "downloading")
                    continue
            tail_out.append(line)
            if len(tail_out) > 20:
                tail_out.pop(0)

    stderr_task = asyncio.create_task(process.stderr.read()) if process.stderr else None
    try:
        await asyncio.wait_for(asyncio.gather(read_stdout(), process.wait()), timeout)
    except asyncio.TimeoutError:
        raise DownloadError("timeout") from None
    finally:
        if process.returncode is None:
            process.kill()
            await process.wait()
        if stderr_task is not None and not stderr_task.done():
            stderr_task.cancel()
    err_bytes = await stderr_task if stderr_task is not None else b""
    if process.returncode:
        err_text = err_bytes.decode("utf-8", "replace").strip()
        out_text = "\n".join(tail_out).strip()
        detail = err_text or out_text or f"exit code {process.returncode}"
        raise _classify_error(detail)


def _video_from_info(info: dict, fallback_id: str = "") -> Video:
    video_id = str(info.get("id") or fallback_id)
    thumb = str(info.get("thumbnail") or "")
    if not thumb:
        thumbs = info.get("thumbnails") or []
        if thumbs:
            thumb = str(thumbs[-1].get("url") or "")
    duration_sec = info.get("duration")
    is_live = bool(info.get("is_live") or info.get("live_status") == "is_live")
    duration = "" if is_live else format_duration_seconds(duration_sec)
    channel = str(info.get("channel") or info.get("uploader") or "YouTube")
    return Video(video_id, str(info.get("title") or video_id), channel, duration, thumb)


async def probe_video(video_id: str) -> VideoDetails:
    url = canonical_url(video_id)
    out = await _run(*SAFE_FLAGS, "--dump-single-json", "--skip-download", "--", url, timeout=PROBE_TIMEOUT)
    try:
        info = json.loads(out)
    except ValueError as error:
        raise DownloadError("invalid metadata") from error
    if not isinstance(info, dict):
        raise Unavailable("missing metadata")
    is_live = bool(info.get("is_live") or info.get("live_status") == "is_live")
    duration = int(round(float(info.get("duration") or 0))) if not is_live else 0
    return VideoDetails(
        video=_video_from_info(info, fallback_id=video_id),
        duration_seconds=duration,
        is_live=is_live,
        sizes=estimate_sizes(info),
    )


async def search_videos(query: str, limit: int = 5) -> list[Video]:
    clean = re.sub(r"[\x00-\x1f\x7f]+", " ", query).strip()
    if not clean:
        return []
    out = await _run(
        "--no-config",
        "--no-exec",
        "--no-warnings",
        "--flat-playlist",
        "--dump-single-json",
        "--skip-download",
        "--socket-timeout", "20",
        "--",
        f"ytsearch{max(1, min(limit, 10))}:{clean}",
        timeout=SEARCH_TIMEOUT,
    )
    try:
        data = json.loads(out)
    except ValueError:
        return []
    entries = data.get("entries") or []
    videos: list[Video] = []
    for entry in entries:
        if not isinstance(entry, dict):
            continue
        vid = str(entry.get("id") or "")
        if not is_valid_video_id(vid):
            continue
        videos.append(_video_from_info(entry, fallback_id=vid))
    return videos[:limit]


async def download_video(
    video_id: str,
    quality: str,
    folder: Path,
    max_bytes: int,
    max_seconds: int,
    on_progress: ProgressCallback | None = None,
) -> Path:
    if quality not in YT_QUALITIES:
        raise DownloadError("invalid quality")
    url = canonical_url(video_id)
    has_ffmpeg = media.available()
    if quality == "mp3" and not has_ffmpeg:
        raise DownloadError("ffmpeg missing")

    folder.mkdir(parents=True, exist_ok=True)
    # Clean any stale output inside this job folder before starting.
    for existing in folder.glob("output.*"):
        existing.unlink(missing_ok=True)

    template = str(folder / "output.%(ext)s")
    args = [
        *SAFE_FLAGS,
        "--max-filesize", str(max_bytes),
        "-f", format_selector(quality, allow_merge=has_ffmpeg),
        "-o", template,
    ]
    if on_progress is not None:
        args += ["--newline", "--progress", "--progress-template", "download:PROG:%(progress._percent_str)s"]
    ffmpeg_bin = shutil.which("ffmpeg")
    if ffmpeg_bin:
        args += ["--ffmpeg-location", str(Path(ffmpeg_bin).parent)]
    if quality == "mp3":
        args += ["-x", "--audio-format", "mp3", "--audio-quality", "128K"]
    elif has_ffmpeg:
        args += ["--merge-output-format", "mp4"]
    args += ["--", url]

    target = folder / f"output{suffix(quality)}"
    try:
        if on_progress is not None:
            await on_progress(0, "downloading")
            await _run_with_progress(*args, timeout=TIMEOUT, on_progress=on_progress)
            await on_progress(100, "downloading")
        else:
            await _run(*args, timeout=TIMEOUT)
        resolved_folder = folder.resolve()
        if not target.exists():
            # Fallback if yt-dlp produced a different container when FFmpeg is absent.
            candidates = [
                p for p in folder.iterdir()
                if p.is_file() and p.name.startswith("output.") and p.stat().st_size > 0
            ]
            if not candidates:
                raise TooLarge("download skipped or empty")
            chosen = candidates[0]
            if chosen.resolve().parent != resolved_folder:
                raise DownloadError("unsafe output path")
            target = chosen
        if target.resolve().parent != resolved_folder:
            raise DownloadError("unsafe output path")
        size = target.stat().st_size
        if size == 0:
            raise DownloadError("empty output")
        if size > max_bytes:
            raise TooLarge("exceeds limit")
        return target
    except BaseException:
        for leftover in folder.glob("output.*"):
            leftover.unlink(missing_ok=True)
        raise
