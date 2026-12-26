"""Settings. Secrets are read only from the local .env file."""
import logging
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urlsplit

from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parent.parent

# Telegram Bot API limits (cloud API).
MAX_INPUT_BYTES = 20 * 1000 * 1000  # bots cannot download bigger files
MAX_TELEGRAM_BYTES = 50 * 1000 * 1000  # bots cannot send bigger files


class ConfigError(Exception):
    pass


@dataclass(frozen=True)
class Config:
    bot_token: str = field(default="", repr=False)
    youtube_api_key: str = field(default="", repr=False)
    public_base_url: str = "http://localhost:8080"
    web_host: str = "127.0.0.1"
    web_port: int = 8080
    link_ttl_minutes: int = 30
    data_dir: Path = ROOT / "data"

    @property
    def tmp_dir(self) -> Path:
        return self.data_dir / "tmp"

    @property
    def is_local(self) -> bool:
        return urlsplit(self.public_base_url).hostname in {"localhost", "127.0.0.1", "::1"}


def load_config(env_file: Path = ROOT / ".env") -> Config:
    # utf-8-sig also accepts files saved by Notepad with a BOM.
    raw = dotenv_values(env_file, encoding="utf-8-sig") if env_file.exists() else {}

    def text(name: str, default: str = "") -> str:
        return (raw.get(name) or "").strip() or default

    def number(name: str, default: int, low: int, high: int) -> int:
        value = text(name, str(default))
        if not value.isascii() or not value.isdigit() or not low <= int(value) <= high:
            raise ConfigError(f"{name} in .env must be a number from {low} to {high}.")
        return int(value)

    port = number("WEB_PORT", 8080, 1, 65535)
    base = text("PUBLIC_BASE_URL", f"http://localhost:{port}").rstrip("/")
    parts = urlsplit(base)
    if parts.scheme not in {"http", "https"} or not parts.hostname:
        raise ConfigError("PUBLIC_BASE_URL in .env must start with http:// or https://")
    return Config(
        bot_token=text("BOT_TOKEN"),
        youtube_api_key=text("YOUTUBE_API_KEY"),
        public_base_url=base,
        web_host=text("WEB_HOST", "127.0.0.1"),
        web_port=port,
        link_ttl_minutes=number("LINK_TTL_MINUTES", 30, 1, 1440),
    )


class RedactingFormatter(logging.Formatter):
    """Removes secrets from every log line, including tracebacks."""

    def __init__(self, secrets: list[str]):
        super().__init__("%(asctime)s %(levelname)s %(name)s: %(message)s")
        self._secrets = [s for s in secrets if s]

    def format(self, record: logging.LogRecord) -> str:
        line = super().format(record)
        for secret in self._secrets:
            line = line.replace(secret, "[hidden]")
        return line
