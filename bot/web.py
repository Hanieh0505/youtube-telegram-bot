"""The only public endpoint: GET/HEAD /d/<token>."""
from pathlib import Path
from urllib.parse import quote

from aiohttp import web

from .storage import Links

LINKS = web.AppKey("links", Links)
ALLOWED_ROOT = web.AppKey("allowed_root", Path)
SAFE_HEADERS = {
    "Cache-Control": "private, no-store",
    "X-Content-Type-Options": "nosniff",
    "X-Download-Options": "noopen",
    "X-Robots-Tag": "noindex, nofollow",
    "Referrer-Policy": "no-referrer",
}


def attachment(filename: str) -> str:
    """Content-Disposition with a plain fallback name and the full UTF-8 name."""
    plain = "".join(c if c.isascii() and (c.isalnum() or c in "._- ") else "_" for c in filename)
    return f"attachment; filename=\"{plain}\"; filename*=UTF-8''{quote(filename, safe='')}"


def _is_inside(path: Path, root: Path) -> bool:
    try:
        resolved = path.resolve(strict=True)
        base = root.resolve(strict=False)
        return resolved.is_file() and resolved.is_relative_to(base)
    except OSError:
        return False


def _content_type(path: Path) -> str:
    ext = path.suffix.lower()
    if ext == ".mp3":
        return "audio/mpeg"
    if ext == ".webm":
        return "video/webm"
    if ext == ".mkv":
        return "video/x-matroska"
    return "video/mp4"


async def download(request: web.Request) -> web.StreamResponse:
    link = request.app[LINKS].resolve(request.match_info["token"])
    root = request.app[ALLOWED_ROOT]
    if link is None or not _is_inside(link.path, root):
        # Same answer for wrong and expired tokens, so nothing can be guessed from it.
        return web.Response(
            status=404,
            headers=SAFE_HEADERS,
            text="This link is invalid or has expired.\nاین لینک نامعتبر است یا منقضی شده است.",
        )
    return web.FileResponse(
        link.path,
        headers={
            **SAFE_HEADERS,
            "Content-Type": _content_type(link.path),
            "Content-Disposition": attachment(link.filename),
        },
    )


def create_app(links: Links, allowed_root: Path | None = None) -> web.Application:
    app = web.Application()
    app[LINKS] = links
    app[ALLOWED_ROOT] = allowed_root if allowed_root is not None else links.root
    app.router.add_get("/d/{token}", download)
    app.router.add_head("/d/{token}", download)
    return app


async def start(
    links: Links,
    host: str,
    port: int,
    allowed_root: Path | None = None,
) -> web.AppRunner:
    # No access log: it would write the private tokens to the console.
    runner = web.AppRunner(create_app(links, allowed_root=allowed_root), access_log=None)
    await runner.setup()
    try:
        await web.TCPSite(runner, host, port).start()
    except BaseException:
        await runner.cleanup()
        raise
    return runner
