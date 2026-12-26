"""Start with:  py -m bot   (or python3 -m bot)"""
import asyncio
import logging
import sys

from aiogram import Bot, Dispatcher
from aiogram.exceptions import TelegramNetworkError, TelegramUnauthorizedError
from aiogram.types import BotCommand
from aiogram.utils.token import TokenValidationError

from . import downloader, media, web
from .config import Config, ConfigError, RedactingFormatter, load_config
from .db import Database
from .handlers import App, create_router
from .storage import Jobs, Links, TempFiles
from .youtube import CACHE_SECONDS, YouTube

log = logging.getLogger("bot")
SWEEP_SECONDS = 10


async def sweeper(files: TempFiles, jobs: Jobs, links: Links) -> None:
    while True:
        await asyncio.sleep(SWEEP_SECONDS)
        try:
            jobs.sweep()
            links.sweep()
            files.retry()
        except Exception:
            log.exception("Clean-up failed; trying again later")


async def run(config: Config) -> None:
    bot = Bot(config.bot_token)
    files = TempFiles(config.tmp_dir)
    db = Database(config.data_dir / "bot.db")
    fallback = downloader.search_videos if downloader.available() else None
    youtube = YouTube(config.youtube_api_key, db, search_fallback=fallback)
    jobs, links = Jobs(files), Links(files, config.link_ttl_minutes * 60)
    runner = task = None
    try:
        me = await bot.get_me()  # fails early when the token is wrong
        files.clear()
        await db.open()
        await db.purge(CACHE_SECONDS)
        runner = await web.start(links, config.web_host, config.web_port, allowed_root=files.root)
        task = asyncio.create_task(sweeper(files, jobs, links))
        await bot.set_my_commands([
            BotCommand(command="start", description="شروع / Start"),
            BotCommand(command="saved", description="ویدیوهای ذخیره‌شده / Saved videos"),
            BotCommand(command="language", description="زبان / Language"),
        ])
        dispatcher = Dispatcher()
        dispatcher.include_router(create_router())
        log.info("Bot @%s is running. Press Ctrl+C to stop.", me.username)
        await dispatcher.start_polling(bot, app=App(config, db, youtube, jobs, links))
    finally:
        if task:
            task.cancel()
        if runner:
            await runner.cleanup()
            files.clear()
        await youtube.close()
        await db.close()
        await bot.session.close()


def main() -> int:
    try:
        config = load_config()
    except ConfigError as error:
        print(f"Settings problem: {error}", file=sys.stderr)
        return 1
    handler = logging.StreamHandler()
    handler.setFormatter(RedactingFormatter([config.bot_token, config.youtube_api_key]))
    logging.basicConfig(level=logging.INFO, handlers=[handler])
    if not config.bot_token:
        log.error("BOT_TOKEN is missing. Copy .env.example to .env and put your bot token there.")
        return 1
    if not config.youtube_api_key:
        if downloader.available():
            log.info("YOUTUBE_API_KEY is not set: using yt-dlp search fallback.")
        else:
            log.warning("YOUTUBE_API_KEY is missing and yt-dlp was not found: search is unavailable.")
    if not downloader.available():
        log.warning("yt-dlp was not found: YouTube downloading is switched off.")
    elif not downloader.has_js_runtime():
        log.warning("No JavaScript runtime (Deno/Node) found: some YouTube formats may be unavailable.")
    if not media.available():
        log.warning("FFmpeg was not found: MP3 conversion, upload processing and HD merging are off.")
    try:
        asyncio.run(run(config))
    except (TokenValidationError, TelegramUnauthorizedError):
        log.error("Telegram rejected BOT_TOKEN. Check the value in .env.")
        return 1
    except TelegramNetworkError as error:
        log.error("Cannot reach Telegram: %s", error)
        return 1
    except OSError as error:
        log.error("Could not start (is WEB_PORT %s already in use?): %s", config.web_port, error)
        return 1
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
