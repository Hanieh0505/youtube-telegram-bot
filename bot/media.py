"""FFmpeg processing of files uploaded by the user."""
import asyncio
import json
import shutil
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from pathlib import Path

ProgressCallback = Callable[[int], Awaitable[None]]

TIMEOUT = 15 * 60
LOWER = {"480": ("360", "mp3"), "360": ("mp3",), "mp3": ()}

# Only real container formats, only local files. This stops a playlist disguised
# as a video from making FFmpeg read other files or open network addresses.
SAFE_INPUT = [
    "-protocol_whitelist", "file",
    "-format_whitelist", "mov,matroska,webm,avi,flv,mpegts,mpeg,asf,ogg",
]


class MediaError(Exception):
    pass


@dataclass(frozen=True)
class MediaInfo:
    duration: float
    has_video: bool
    has_audio: bool
    width: int = 0
    height: int = 0


def available() -> bool:
    return bool(shutil.which("ffmpeg") and shutil.which("ffprobe"))


def suffix(quality: str) -> str:
    return ".mp3" if quality == "mp3" else ".mp4"


def label(quality: str) -> str:
    return "MP3" if quality == "mp3" else f"{quality}p"


async def _run(*command: str, timeout: float) -> bytes:
    process = await asyncio.create_subprocess_exec(
        *command,
        stdin=asyncio.subprocess.DEVNULL,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    try:
        out, err = await asyncio.wait_for(process.communicate(), timeout)
    except asyncio.TimeoutError:
        raise MediaError("timeout") from None
    finally:
        if process.returncode is None:
            process.kill()
            await process.wait()
    if process.returncode:
        raise MediaError(err.decode("utf-8", "replace")[-500:])
    return out


async def probe(path: Path) -> MediaInfo:
    out = await _run(
        "ffprobe", "-v", "error", *SAFE_INPUT, "-show_streams", "-show_format",
        "-of", "json", str(path), timeout=60,
    )
    data = json.loads(out)
    streams = data.get("streams", [])
    # Cover art counts as a video stream in FFmpeg, but it is not a video.
    video = next((
        s for s in streams
        if s.get("codec_type") == "video" and not s.get("disposition", {}).get("attached_pic")
    ), None)
    return MediaInfo(
        duration=float(data.get("format", {}).get("duration") or 0),
        has_video=video is not None,
        has_audio=any(s.get("codec_type") == "audio" for s in streams),
        width=int(video.get("width", 0)) if video else 0,
        height=int(video.get("height", 0)) if video else 0,
    )


async def convert(
    source: Path,
    target: Path,
    quality: str,
    duration: float = 0,
    on_progress: ProgressCallback | None = None,
) -> None:
    if quality == "mp3":
        options = ["-map", "0:a:0", "-vn", "-c:a", "libmp3lame", "-b:a", "128k"]
    else:
        # The short side becomes 360/480 (also for vertical videos), never upscaled,
        # and always an even number because H.264 needs that.
        side = f"trunc(min({int(quality)},min(iw,ih))/2)*2"
        scale = f"scale=w='if(gt(iw,ih),-2,{side})':h='if(gt(iw,ih),{side},-2)'"
        options = [
            "-map", "0:V:0", "-map", "0:a:0?", "-vf", f"{scale},format=yuv420p",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "26",
            "-c:a", "aac", "-b:a", "128k", "-ac", "2", "-movflags", "+faststart",
        ]
    try:
        if on_progress is not None and duration > 0:
            process = await asyncio.create_subprocess_exec(
                "ffmpeg", "-hide_banner", "-nostdin", "-v", "error", "-y", *SAFE_INPUT,
                "-i", str(source), *options, "-map_metadata", "-1",
                "-progress", "pipe:1", "-nostats", str(target),
                stdin=asyncio.subprocess.DEVNULL,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )

            async def read_progress() -> None:
                assert process.stdout is not None
                await on_progress(0)
                while True:
                    raw = await process.stdout.readline()
                    if not raw:
                        break
                    line = raw.decode("utf-8", "replace").strip()
                    if line.startswith(("out_time_us=", "out_time_ms=")):
                        raw_val = line.split("=", 1)[1].strip()
                        if raw_val.isdigit():
                            secs = int(raw_val) / 1_000_000
                            pct = min(99, max(0, int(round((secs / duration) * 100))))
                            await on_progress(pct)
                    elif line == "progress=end":
                        await on_progress(100)

            stderr_task = asyncio.create_task(process.stderr.read()) if process.stderr else None
            try:
                await asyncio.wait_for(asyncio.gather(read_progress(), process.wait()), TIMEOUT)
            except asyncio.TimeoutError:
                raise MediaError("timeout") from None
            finally:
                if process.returncode is None:
                    process.kill()
                    await process.wait()
                if stderr_task is not None and not stderr_task.done():
                    stderr_task.cancel()
            err = await stderr_task if stderr_task is not None else b""
            if process.returncode:
                raise MediaError(err.decode("utf-8", "replace")[-500:])
        else:
            await _run(
                "ffmpeg", "-hide_banner", "-nostdin", "-v", "error", "-y", *SAFE_INPUT,
                "-i", str(source), *options, "-map_metadata", "-1", str(target), timeout=TIMEOUT,
            )
        if not target.exists() or target.stat().st_size == 0:
            raise MediaError("empty output")
    except BaseException:
        target.unlink(missing_ok=True)
        raise
