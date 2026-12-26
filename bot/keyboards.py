"""Inline keyboards."""
from aiogram.types import InlineKeyboardButton as Button
from aiogram.types import InlineKeyboardMarkup as Markup

from .config import MAX_TELEGRAM_BYTES
from .db import Video
from .downloader import YT_LOWER
from .i18n import t
from .media import LOWER

PAGE_SIZE = 5


def _cb(text: str, data: str) -> Button:
    return Button(text=text, callback_data=data)


def languages() -> Markup:
    return Markup(inline_keyboard=[[_cb("🇮🇷 فارسی", "lang:fa"), _cb("🇬🇧 English", "lang:en")]])


def menu(lang: str) -> Markup:
    return Markup(inline_keyboard=[
        [_cb(t(lang, "btn_search"), "menu:search")],
        [_cb(t(lang, "btn_saved"), "saved:0")],
        [_cb(t(lang, "btn_process"), "menu:process")],
        [_cb(t(lang, "btn_lang"), "menu:lang")],
    ])


def back(lang: str) -> Markup:
    return Markup(inline_keyboard=[[_cb(t(lang, "btn_menu"), "menu:home")]])


def result(lang: str, video: Video, saved: bool) -> Markup:
    return Markup(inline_keyboard=[
        [_cb(t(lang, "btn_download_pick"), f"dl:{video.video_id}")],
        [
            Button(text=t(lang, "btn_watch"), url=video.url),
            _cb(t(lang, "btn_saved_done" if saved else "btn_save"), f"save:{video.video_id}"),
        ],
    ])


def saved_list(lang: str, videos: list[Video], page: int, total: int) -> Markup:
    rows = [
        [
            _cb(f"⬇️ {number}", f"dl:{v.video_id}"),
            Button(text=f"▶️ {number}", url=v.url),
            _cb(f"🗑 {number}", f"unsave:{page}:{v.video_id}"),
        ]
        for number, v in enumerate(videos, page * PAGE_SIZE + 1)
    ]
    nav = []
    if page > 0:
        nav.append(_cb(t(lang, "btn_prev"), f"saved:{page - 1}"))
    if (page + 1) * PAGE_SIZE < total:
        nav.append(_cb(t(lang, "btn_next"), f"saved:{page + 1}"))
    if nav:
        rows.append(nav)
    rows.append([_cb(t(lang, "btn_menu"), "menu:home")])
    return Markup(inline_keyboard=rows)


def _format_size_tag(size: int | None, max_telegram_bytes: int) -> str:
    if not size or size <= 0:
        return ""
    mb = size / 1_000_000
    text = f"{mb:.0f} MB" if mb >= 10 else f"{mb:.1f} MB"
    mark = " 🔗" if size >= max_telegram_bytes else ""
    return f" (~{text}{mark})"


def _quality(
    lang: str,
    job_id: str,
    name: str,
    size: int | None = None,
    max_telegram_bytes: int = MAX_TELEGRAM_BYTES,
) -> Button:
    base = t(lang, "btn_mp3") if name == "mp3" else f"🎞 {name}p"
    label = base + _format_size_tag(size, max_telegram_bytes)
    return _cb(label, f"q:{job_id}:{name}")


def qualities(lang: str, job_id: str) -> Markup:
    """Qualities for user-uploaded videos processed with FFmpeg."""
    return Markup(inline_keyboard=[
        [_quality(lang, job_id, "360"), _quality(lang, job_id, "480")],
        [_quality(lang, job_id, "mp3")],
    ])


def yt_qualities(
    lang: str,
    job_id: str,
    sizes: dict[str, int] | None = None,
    max_telegram_bytes: int = MAX_TELEGRAM_BYTES,
) -> Markup:
    """Qualities for YouTube videos downloaded with yt-dlp."""
    table = sizes or {}
    return Markup(inline_keyboard=[
        [
            _quality(lang, job_id, "360", table.get("360"), max_telegram_bytes),
            _quality(lang, job_id, "480", table.get("480"), max_telegram_bytes),
        ],
        [
            _quality(lang, job_id, "720", table.get("720"), max_telegram_bytes),
            _quality(lang, job_id, "1080", table.get("1080"), max_telegram_bytes),
        ],
        [_quality(lang, job_id, "mp3", table.get("mp3"), max_telegram_bytes)],
        [_cb(t(lang, "btn_menu"), "menu:home")],
    ])


def delivery(lang: str, job_id: str) -> Markup:
    return Markup(inline_keyboard=[
        [_cb(t(lang, "btn_telegram"), f"d:{job_id}:tg")],
        [_cb(t(lang, "btn_link"), f"d:{job_id}:link")],
    ])


def too_large(
    lang: str,
    job_id: str,
    quality: str,
    has_audio: bool,
    origin: str = "upload",
    sizes: dict[str, int] | None = None,
    max_telegram_bytes: int = MAX_TELEGRAM_BYTES,
) -> Markup:
    table = sizes or {}
    if origin == "youtube":
        lower = list(YT_LOWER.get(quality, ()))
    else:
        lower = [q for q in LOWER[quality] if q != "mp3" or has_audio]
    rows = [[_quality(lang, job_id, q, table.get(q), max_telegram_bytes)] for q in lower]
    rows.append([_cb(t(lang, "btn_link"), f"d:{job_id}:link")])
    return Markup(inline_keyboard=rows)


def download(lang: str, url: str) -> Markup:
    return Markup(inline_keyboard=[[Button(text=t(lang, "btn_download"), url=url)]])
