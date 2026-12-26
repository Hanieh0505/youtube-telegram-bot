"""Telegram conversation logic."""
import asyncio
import logging
import re
import time
from collections.abc import AsyncGenerator, Awaitable, Callable
from dataclasses import dataclass, field
from html import escape
from pathlib import Path, PurePath

from aiogram import Bot, F, Router
from aiogram.exceptions import TelegramAPIError, TelegramBadRequest, TelegramRetryAfter
from aiogram.filters import Command, CommandStart
from aiogram.types import (
    CallbackQuery, ErrorEvent, FSInputFile, LinkPreviewOptions, Message,
)
from aiohttp import ClientError

from . import downloader, keyboards as kb, media
from .config import MAX_INPUT_BYTES, MAX_TELEGRAM_BYTES, Config
from .db import Database, Video
from .i18n import LANGS, t
from .storage import Jobs, Links
from .youtube import YouTube, YouTubeError

log = logging.getLogger(__name__)

NO_PREVIEW = LinkPreviewOptions(is_disabled=True)
TRANSFER_TIMEOUT = 600
VIDEO_SUFFIXES = {
    ".mp4", ".m4v", ".mov", ".mkv", ".webm", ".avi", ".flv", ".ts", ".mpg", ".mpeg", ".wmv", ".3gp",
}


@dataclass
class App:
    config: Config
    db: Database
    youtube: YouTube
    jobs: Jobs
    links: Links
    max_telegram_bytes: int = MAX_TELEGRAM_BYTES
    # One conversion/download at a time keeps the computer responsive.
    slots: asyncio.Semaphore = field(default_factory=lambda: asyncio.Semaphore(1))


# --- helpers ---

async def user_lang(app: App, user) -> str:
    saved = await app.db.get_lang(user.id)
    return saved or ("fa" if (user.language_code or "").startswith("fa") else "en")


async def answer(callback: CallbackQuery, text: str | None = None, alert: bool = False) -> None:
    try:
        await callback.answer(text, show_alert=alert)
    except TelegramBadRequest:
        pass  # the button press is too old to answer


async def edit(message: Message, text: str, markup=None) -> None:
    try:
        await message.edit_text(
            text, reply_markup=markup, parse_mode="HTML", link_preview_options=NO_PREVIEW
        )
    except TelegramBadRequest as error:
        if "not modified" not in str(error):
            raise


def quality_label(quality: str) -> str:
    return "MP3" if quality == "mp3" else f"{quality}p"


def quality_suffix(quality: str) -> str:
    return ".mp3" if quality == "mp3" else ".mp4"


def output_name(title: str, quality: str, actual_suffix: str | None = None) -> str:
    stem = re.sub(r'[\x00-\x1f\x7f<>:"/\\|?*\u200e\u200f\u202a-\u202e\u2066-\u2069]+', "_", title)
    stem = stem.strip(" ._")[:80] or "video"
    ext = actual_suffix if actual_suffix else quality_suffix(quality)
    return f"{stem}_{quality_label(quality)}{ext}"


def megabytes(size: int) -> str:
    return f"{size / 1_000_000:.1f}"


def progress_bar(percent: int, width: int = 10) -> str:
    clamped = max(0, min(100, int(percent)))
    filled = round((clamped / 100) * width)
    return f"{'█' * filled}{'░' * (width - filled)} {clamped}%"


class ProgressUpdater:
    """Throttles message edits so Telegram never rate-limits live progress updates."""

    def __init__(
        self,
        message: Message,
        render: Callable[[int, str], str],
        min_interval: float = 1.5,
    ):
        self._message = message
        self._render = render
        self._min_interval = min_interval
        self._last_edit = 0.0
        self._last_pct = -1
        self._last_stage = ""
        self._task: asyncio.Task | None = None

    async def update(self, percent: int, stage: str = "") -> None:
        now = time.monotonic()
        stage_changed = stage != self._last_stage
        force = percent in (0, 100) or stage_changed
        if not force and (percent == self._last_pct or now - self._last_edit < self._min_interval):
            return
        self._last_edit = now
        self._last_pct = percent
        self._last_stage = stage
        try:
            await self._message.edit_text(
                self._render(percent, stage),
                parse_mode="HTML",
                link_preview_options=NO_PREVIEW,
            )
        except TelegramRetryAfter as error:
            self._last_edit = now + error.retry_after
        except TelegramBadRequest:
            pass

    def schedule(self, percent: int, stage: str = "") -> None:
        """Non-blocking variant used while streaming upload chunks to Telegram."""
        if self._task is not None and not self._task.done():
            return
        now = time.monotonic()
        if percent < 100 and (percent == self._last_pct or now - self._last_edit < self._min_interval):
            return
        self._task = asyncio.create_task(self.update(percent, stage))

    async def wait(self) -> None:
        if self._task is not None and not self._task.done():
            await asyncio.gather(self._task, return_exceptions=True)


class ProgressInputFile(FSInputFile):
    """Streams a local file to Telegram while reporting exact upload percentage."""

    def __init__(
        self,
        path: Path,
        filename: str,
        on_progress: Callable[[int], None],
    ):
        super().__init__(path, filename=filename)
        self._total = path.stat().st_size if path.exists() else 0
        self._on_progress = on_progress

    async def read(self, bot: Bot) -> AsyncGenerator[bytes, None]:
        sent = 0
        async for chunk in super().read(bot):
            sent += len(chunk)
            if self._total > 0:
                self._on_progress(min(100, int((sent / self._total) * 100)))
            yield chunk


# --- start, language, menu ---

async def cmd_start(message: Message) -> None:
    await message.answer(t("en", "choose_lang"), reply_markup=kb.languages())


async def set_language(callback: CallbackQuery, app: App) -> None:
    lang = callback.data.split(":")[1]
    if lang in LANGS:
        await app.db.set_lang(callback.from_user.id, lang)
        await edit(callback.message, t(lang, "menu"), kb.menu(lang))
    await answer(callback)


async def open_menu(callback: CallbackQuery, app: App) -> None:
    lang = await user_lang(app, callback.from_user)
    action = callback.data.split(":")[1]
    if action == "lang":
        await edit(callback.message, t(lang, "choose_lang"), kb.languages())
    elif action == "search":
        await edit(callback.message, t(lang, "ask_query"), kb.back(lang))
    elif action == "process":
        await edit(callback.message, t(lang, "ask_video"), kb.back(lang))
    else:
        await edit(callback.message, t(lang, "menu"), kb.menu(lang))
    await answer(callback)


# --- YouTube search & direct link ---

async def search(message: Message, app: App) -> None:
    lang = await user_lang(app, message.from_user)
    query = message.text.strip()
    video_id = downloader.extract_video_id(query)
    if video_id:
        await open_youtube_picker(message, message.from_user.id, app, lang, video_id)
        return
    if downloader.looks_like_youtube_url(query):
        await message.answer(t(lang, "yt_invalid_link"))
        return
    if not 2 <= len(query) <= 100:
        await message.answer(t(lang, "query_length"))
        return
    status = await message.answer(t(lang, "searching"))
    try:
        videos = await app.youtube.search(query)
    except YouTubeError as error:
        log.warning("YouTube search failed: %s %s", type(error).__name__, error)
        await edit(status, t(lang, error.key), kb.back(lang))
        return
    if not videos:
        await edit(status, t(lang, "no_results"), kb.back(lang))
        return
    for video in videos:
        await send_result(message, app, lang, video)
    await edit(status, t(lang, "results_done", count=len(videos)), kb.back(lang))


async def send_result(message: Message, app: App, lang: str, video: Video) -> None:
    text = (
        f"<b>{escape(video.title)}</b>\n📺 {escape(video.channel)}\n"
        f"⏱ {video.duration or t(lang, 'live')}\n{video.url}"
    )
    markup = kb.result(lang, video, await app.db.is_saved(message.from_user.id, video.video_id))
    if video.thumbnail:
        try:
            await message.answer_photo(
                video.thumbnail, caption=text, parse_mode="HTML", reply_markup=markup
            )
            return
        except TelegramBadRequest:
            log.info("Telegram could not load a thumbnail; sending text instead")
    await message.answer(text, parse_mode="HTML", reply_markup=markup)


async def open_youtube_picker(
    target_message: Message,
    user_id: int,
    app: App,
    lang: str,
    video_id: str,
) -> None:
    if not downloader.is_valid_video_id(video_id):
        await target_message.answer(t(lang, "yt_invalid_link"))
        return
    if not downloader.available():
        await target_message.answer(t(lang, "ytdlp_missing"))
        return
    status = await target_message.answer(t(lang, "yt_loading"))
    sizes: dict[str, int] = {}
    video: Video | None = None
    try:
        details = await downloader.probe_video(video_id)
        if details.is_live:
            await edit(status, t(lang, "yt_live_unsupported"), kb.back(lang))
            return
        if details.duration_seconds > app.config.max_youtube_seconds:
            await edit(
                status,
                t(lang, "yt_too_long", minutes=app.config.max_youtube_minutes),
                kb.back(lang),
            )
            return
        video = details.video
        sizes = details.sizes
        await app.db.upsert_video(video)
    except downloader.DownloadError as error:
        log.warning("YouTube probe failed: %s %s", type(error).__name__, error)
        if isinstance(error, (downloader.ToolMissing, downloader.Unavailable, downloader.LiveUnsupported)):
            await edit(status, t(lang, error.key), kb.back(lang))
            return
        # Fallback to cached metadata if probe had a transient glitch.
        video = await app.db.get_video(video_id)
        if video is None:
            await edit(status, t(lang, error.key), kb.back(lang))
            return

    job = app.jobs.create_youtube(user_id, video.video_id, video.title, sizes=sizes)
    if job is None:
        await edit(status, t(lang, "busy"), kb.back(lang))
        return
    text = t(
        lang,
        "choose_yt_quality",
        title=escape(video.title),
        channel=escape(video.channel),
        duration=video.duration or t(lang, "live"),
    )
    await edit(
        status,
        text,
        kb.yt_qualities(lang, job.id, sizes=sizes, max_telegram_bytes=app.max_telegram_bytes),
    )


async def pick_youtube_video(callback: CallbackQuery, app: App) -> None:
    lang = await user_lang(app, callback.from_user)
    video_id = callback.data.split(":", 1)[1]
    await answer(callback)
    # Reply with a new message so the search result card stays usable.
    await open_youtube_picker(callback.message, callback.from_user.id, app, lang, video_id)


async def save_video(callback: CallbackQuery, app: App) -> None:
    lang = await user_lang(app, callback.from_user)
    video = await app.db.get_video(callback.data.split(":")[1])
    if video is None:
        await answer(callback, t(lang, "video_unknown"), alert=True)
        return
    new = await app.db.save(callback.from_user.id, video.video_id)
    await answer(callback, t(lang, "saved_ok" if new else "saved_already"))
    try:
        await callback.message.edit_reply_markup(reply_markup=kb.result(lang, video, True))
    except TelegramBadRequest:
        pass  # the button already says "Saved"


# --- saved videos ---

async def saved_page(app: App, user_id: int, lang: str, page: int):
    total = await app.db.count_saved(user_id)
    if not total:
        return t(lang, "saved_empty"), kb.back(lang)
    page = max(0, min(page, (total - 1) // kb.PAGE_SIZE))
    videos = await app.db.list_saved(user_id, kb.PAGE_SIZE, page * kb.PAGE_SIZE)
    lines = [t(lang, "saved_title", count=total)]
    for number, v in enumerate(videos, page * kb.PAGE_SIZE + 1):
        lines.append(
            f'{number}. <a href="{v.url}">{escape(v.title)}</a>\n'
            f"{escape(v.channel)} | {v.duration or t(lang, 'live')}"
        )
    return "\n\n".join(lines), kb.saved_list(lang, videos, page, total)


async def cmd_saved(message: Message, app: App) -> None:
    lang = await user_lang(app, message.from_user)
    text, markup = await saved_page(app, message.from_user.id, lang, 0)
    await message.answer(
        text, reply_markup=markup, parse_mode="HTML", link_preview_options=NO_PREVIEW
    )


async def show_saved(callback: CallbackQuery, app: App) -> None:
    lang = await user_lang(app, callback.from_user)
    page = int(callback.data.split(":")[1])
    await edit(callback.message, *await saved_page(app, callback.from_user.id, lang, page))
    await answer(callback)


async def unsave_video(callback: CallbackQuery, app: App) -> None:
    lang = await user_lang(app, callback.from_user)
    _, page, video_id = callback.data.split(":")
    await app.db.unsave(callback.from_user.id, video_id)
    await edit(callback.message, *await saved_page(app, callback.from_user.id, lang, int(page)))
    await answer(callback, t(lang, "saved_removed"))


# --- processing uploaded videos ---

async def receive_video(message: Message, app: App, bot: Bot) -> None:
    lang = await user_lang(app, message.from_user)
    upload = message.video or message.document or message.animation or message.video_note
    name = getattr(upload, "file_name", None) or "video"
    mime = getattr(upload, "mime_type", None) or ""
    if message.document and not (
        mime.startswith("video/") or PurePath(name).suffix.lower() in VIDEO_SUFFIXES
    ):
        await message.answer(t(lang, "unsupported"))
        return
    if (upload.file_size or 0) > MAX_INPUT_BYTES:
        await message.answer(t(lang, "input_too_large"))
        return
    if not media.available():
        await message.answer(t(lang, "ffmpeg_missing"))
        return
    job = app.jobs.create(message.from_user.id, PurePath(name).stem)
    if job is None:
        await message.answer(t(lang, "busy"))
        return
    ok = False
    try:
        status = await message.answer(t(lang, "receiving"))
        try:
            await bot.download(upload, destination=job.source, timeout=TRANSFER_TIMEOUT)
        except (TelegramAPIError, ClientError, asyncio.TimeoutError) as error:
            log.warning("Download from Telegram failed: %s", error)
            too_big = "too big" in str(error)
            await edit(status, t(lang, "input_too_large" if too_big else "receive_failed"))
            return
        try:
            job.info = await media.probe(job.source)
        except media.MediaError as error:
            log.info("Rejected upload: %s", error)
        if not job.info or not job.info.has_video:
            await edit(status, t(lang, "unsupported"))
            return
        await edit(status, t(lang, "choose_quality"), kb.qualities(lang, job.id))
        ok = True
    finally:
        app.jobs.done(job)
        if not ok:
            app.jobs.drop(job)


async def find_job(callback: CallbackQuery, app: App, lang: str):
    """The caller's idle job, or None after telling the user why not."""
    job = app.jobs.get(callback.data.split(":")[1], callback.from_user.id)
    if job is None:
        await answer(callback, t(lang, "expired_job"), alert=True)
    elif job.busy:
        await answer(callback, t(lang, "busy"))
        job = None
    return job


async def choose_quality(callback: CallbackQuery, app: App) -> None:
    lang = await user_lang(app, callback.from_user)
    quality = callback.data.split(":")[2]
    job = await find_job(callback, app, lang)
    if job is None:
        return
    if job.origin == "youtube":
        await _prepare_youtube(callback, app, lang, job, quality)
        return
    await _prepare_upload(callback, app, lang, job, quality)


async def _prepare_youtube(callback: CallbackQuery, app: App, lang: str, job, quality: str) -> None:
    if quality not in downloader.YT_QUALITIES:
        return
    if not downloader.available():
        await answer(callback, t(lang, "ytdlp_missing"), alert=True)
        return
    if quality == "mp3" and not media.available():
        await answer(callback, t(lang, "yt_mp3_needs_ffmpeg"), alert=True)
        return
    job.busy = True  # set before first await so double taps cannot start duplicate downloads
    try:
        await answer(callback)
        q_label = quality_label(quality)
        stage_keys = {
            "downloading": "stage_download",
            "merging": "stage_merge",
            "converting": "stage_convert",
        }
        updater = ProgressUpdater(
            callback.message,
            lambda pct, stage: t(
                lang,
                "downloading_progress",
                quality=q_label,
                stage=t(lang, stage_keys.get(stage, "stage_download")),
                bar=progress_bar(pct),
            ),
        )
        await updater.update(0, "downloading")
        if job.output:
            job.output.unlink(missing_ok=True)
            job.output = None
        try:
            async with app.slots:
                target = await downloader.download_video(
                    job.video_id,
                    quality,
                    job.folder,
                    max_bytes=app.config.max_youtube_bytes,
                    max_seconds=app.config.max_youtube_seconds,
                    on_progress=updater.update,
                )
        except downloader.TooLarge:
            await edit(
                callback.message,
                t(lang, "yt_too_large", mb=app.config.max_youtube_mb),
                kb.yt_qualities(lang, job.id, job.sizes, app.max_telegram_bytes),
            )
            return
        except downloader.TooLong:
            await edit(
                callback.message,
                t(lang, "yt_too_long", minutes=app.config.max_youtube_minutes),
                kb.back(lang),
            )
            return
        except downloader.DownloadError as error:
            log.warning("YouTube download failed: %s %s", type(error).__name__, error)
            await edit(
                callback.message,
                t(lang, error.key),
                kb.yt_qualities(lang, job.id, job.sizes, app.max_telegram_bytes),
            )
            return
        job.output, job.quality = target, quality
        await offer_delivery(callback.message, app, lang, job)
    finally:
        app.jobs.done(job)


async def _prepare_upload(callback: CallbackQuery, app: App, lang: str, job, quality: str) -> None:
    if quality not in media.LOWER:
        return
    if quality == "mp3" and not job.info.has_audio:
        await answer(callback, t(lang, "no_audio"), alert=True)
        return
    job.busy = True  # set before the first await, so a double tap cannot start two jobs
    try:
        await answer(callback)
        q_label = media.label(quality)
        updater = ProgressUpdater(
            callback.message,
            lambda pct, _stage: t(lang, "processing_progress", quality=q_label, bar=progress_bar(pct)),
        )
        await updater.update(0)
        if job.output:
            job.output.unlink(missing_ok=True)
            job.output = None
        target = job.folder / f"output{media.suffix(quality)}"
        try:
            async with app.slots:
                await media.convert(
                    job.source,
                    target,
                    quality,
                    duration=job.info.duration if job.info else 0,
                    on_progress=updater.update,
                )
        except media.MediaError as error:
            log.warning("FFmpeg failed: %s", error)
            await edit(callback.message, t(lang, "process_failed"), kb.qualities(lang, job.id))
            return
        job.output, job.quality = target, quality
        await offer_delivery(callback.message, app, lang, job)
    finally:
        app.jobs.done(job)


async def offer_delivery(message: Message, app: App, lang: str, job, prefix: str = "") -> None:
    size = job.output.stat().st_size
    values = {"quality": quality_label(job.quality), "size": megabytes(size)}
    if size >= app.max_telegram_bytes:
        text = t(lang, "output_too_large", **values)
        has_audio = job.info.has_audio if job.info else True
        markup = kb.too_large(
            lang,
            job.id,
            job.quality,
            has_audio,
            origin=job.origin,
            sizes=job.sizes,
            max_telegram_bytes=app.max_telegram_bytes,
        )
    else:
        text = t(lang, "ready", **values)
        markup = kb.delivery(lang, job.id)
    await edit(message, prefix + text, markup)


# --- delivery ---

async def deliver(callback: CallbackQuery, app: App, bot: Bot) -> None:
    lang = await user_lang(app, callback.from_user)
    job = await find_job(callback, app, lang)
    if job is None:
        return
    if job.output is None:
        await answer(callback, t(lang, "expired_job"), alert=True)
        return
    job.busy = True
    try:
        await answer(callback)
        if callback.data.endswith(":link"):
            await deliver_link(callback.message, app, lang, job)
        else:
            await deliver_telegram(callback.message, app, bot, lang, job)
    finally:
        app.jobs.done(job)


async def deliver_telegram(message: Message, app: App, bot: Bot, lang: str, job) -> None:
    if job.output.stat().st_size >= app.max_telegram_bytes:
        await offer_delivery(message, app, lang, job)
        return
    updater = ProgressUpdater(
        message,
        lambda pct, _stage: t(lang, "sending_progress", bar=progress_bar(pct)),
    )
    await updater.update(0)
    filename = output_name(job.title, job.quality, actual_suffix=job.output.suffix)
    file = ProgressInputFile(job.output, filename=filename, on_progress=updater.schedule)
    try:
        if job.quality == "mp3":
            await bot.send_audio(message.chat.id, file, request_timeout=TRANSFER_TIMEOUT)
        else:
            await bot.send_video(
                message.chat.id, file, supports_streaming=True, request_timeout=TRANSFER_TIMEOUT
            )
    except TelegramAPIError as error:
        await updater.wait()
        log.warning("Sending the file failed: %s", error)
        await offer_delivery(message, app, lang, job, t(lang, "send_failed") + "\n\n")
        return
    await updater.wait()
    app.jobs.drop(job)
    await edit(message, t(lang, "sent"))


async def deliver_link(message: Message, app: App, lang: str, job) -> None:
    # The link takes over the folder; any uploaded original is no longer needed.
    filename = output_name(job.title, job.quality, actual_suffix=job.output.suffix)
    token = app.links.create(job.output, filename)
    app.jobs.release(job)
    job.source.unlink(missing_ok=True)
    url = f"{app.config.public_base_url}/d/{token}"
    text = t(lang, "link_ready", url=escape(url), minutes=app.config.link_ttl_minutes)
    if app.config.is_local:
        # Telegram refuses localhost addresses on buttons, so the link is plain text.
        await edit(message, text + t(lang, "link_local_note"))
    else:
        await edit(message, text, kb.download(lang, url))


# --- everything else ---

async def unsupported(message: Message, app: App) -> None:
    await message.answer(t(await user_lang(app, message.from_user), "unsupported"))


async def on_error(event: ErrorEvent, app: App) -> None:
    log.error("Unhandled error", exc_info=event.exception)
    source = event.update.message or event.update.callback_query
    if source is None or source.from_user is None:
        return
    try:
        text = t(await user_lang(app, source.from_user), "error")
        if isinstance(source, CallbackQuery):
            await answer(source, text, alert=True)
        else:
            await source.answer(text)
    except TelegramAPIError:
        pass


def create_router() -> Router:
    router = Router()
    router.message.filter(F.chat.type == "private")
    # Presses on messages Telegram no longer gives access to have no usable text.
    router.callback_query.filter(lambda callback: isinstance(callback.message, Message))
    router.message.register(cmd_start, CommandStart())
    router.message.register(cmd_start, Command("language"))
    router.message.register(cmd_saved, Command("saved"))
    router.message.register(search, F.text, ~F.text.startswith("/"))
    router.message.register(receive_video, F.video | F.document | F.animation | F.video_note)
    router.message.register(unsupported, ~F.text)
    router.callback_query.register(set_language, F.data.startswith("lang:"))
    router.callback_query.register(open_menu, F.data.startswith("menu:"))
    router.callback_query.register(pick_youtube_video, F.data.startswith("dl:"))
    router.callback_query.register(save_video, F.data.startswith("save:"))
    router.callback_query.register(show_saved, F.data.startswith("saved:"))
    router.callback_query.register(unsave_video, F.data.startswith("unsave:"))
    router.callback_query.register(choose_quality, F.data.startswith("q:"))
    router.callback_query.register(deliver, F.data.startswith("d:"))
    router.errors.register(on_error)
    return router
