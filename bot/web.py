"""The only public endpoint: GET /d/<token>."""
from urllib.parse import quote

from aiohttp import web

from .storage import Links

LINKS = web.AppKey("links", Links)
SAFE_HEADERS = {
    "Cache-Control": "private, no-store",
    "X-Content-Type-Options": "nosniff",
    "X-Robots-Tag": "noindex, nofollow",
    "Referrer-Policy": "no-referrer",
}


def attachment(filename: str) -> str:
    """Content-Disposition with a plain fallback name and the full UTF-8 name."""
    plain = "".join(c if c.isascii() and (c.isalnum() or c in "._- ") else "_" for c in filename)
    return f"attachment; filename=\"{plain}\"; filename*=UTF-8''{quote(filename, safe='')}"


async def download(request: web.Request) -> web.StreamResponse:
    link = request.app[LINKS].resolve(request.match_info["token"])
    if link is None or not link.path.is_file():
        # Same answer for wrong and expired tokens, so nothing can be guessed from it.
        return web.Response(
            status=404, headers=SAFE_HEADERS,
            text="This link is invalid or has expired.\nاین لینک نامعتبر است یا منقضی شده است.",
        )
    kind = "audio/mpeg" if link.path.suffix == ".mp3" else "video/mp4"
    return web.FileResponse(link.path, headers={
        **SAFE_HEADERS, "Content-Type": kind, "Content-Disposition": attachment(link.filename),
    })


def create_app(links: Links) -> web.Application:
    app = web.Application()
    app[LINKS] = links
    app.router.add_get("/d/{token}", download)
    return app


async def start(links: Links, host: str, port: int) -> web.AppRunner:
    # No access log: it would write the private tokens to the console.
    runner = web.AppRunner(create_app(links), access_log=None)
    await runner.setup()
    try:
        await web.TCPSite(runner, host, port).start()
    except BaseException:
        await runner.cleanup()
        raise
    return runner
