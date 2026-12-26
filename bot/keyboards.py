"""Inline keyboards."""
from aiogram.types import InlineKeyboardButton as Button
from aiogram.types import InlineKeyboardMarkup as Markup

from .db import Video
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
    return Markup(inline_keyboard=[[
        Button(text=t(lang, "btn_watch"), url=video.url),
        _cb(t(lang, "btn_saved_done" if saved else "btn_save"), f"save:{video.video_id}"),
    ]])


def saved_list(lang: str, videos: list[Video], page: int, total: int) -> Markup:
    rows = [
        [Button(text=f"▶️ {number}", url=v.url), _cb(f"🗑 {number}", f"unsave:{page}:{v.video_id}")]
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


def _quality(lang: str, job_id: str, name: str) -> Button:
    label = t(lang, "btn_mp3") if name == "mp3" else f"🎞 {name}p"
    return _cb(label, f"q:{job_id}:{name}")


def qualities(lang: str, job_id: str) -> Markup:
    return Markup(inline_keyboard=[
        [_quality(lang, job_id, "360"), _quality(lang, job_id, "480")],
        [_quality(lang, job_id, "mp3")],
    ])


def delivery(lang: str, job_id: str) -> Markup:
    return Markup(inline_keyboard=[
        [_cb(t(lang, "btn_telegram"), f"d:{job_id}:tg")],
        [_cb(t(lang, "btn_link"), f"d:{job_id}:link")],
    ])


def too_large(lang: str, job_id: str, quality: str, has_audio: bool) -> Markup:
    lower = [q for q in LOWER[quality] if q != "mp3" or has_audio]
    rows = [[_quality(lang, job_id, q)] for q in lower]
    rows.append([_cb(t(lang, "btn_link"), f"d:{job_id}:link")])
    return Markup(inline_keyboard=rows)


def download(lang: str, url: str) -> Markup:
    return Markup(inline_keyboard=[[Button(text=t(lang, "btn_download"), url=url)]])
