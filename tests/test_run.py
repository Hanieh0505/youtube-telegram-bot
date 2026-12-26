"""Starts the complete program against a fake Telegram server, then stops it."""
import asyncio
import logging
import socket
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import aiohttp
from aiogram import Bot
from aiogram.client.session.aiohttp import AiohttpSession
from aiogram.client.telegram import TelegramAPIServer
from aiohttp import web
from aiohttp.test_utils import TestServer

from bot import __main__ as program
from bot.config import Config


class RunTests(unittest.IsolatedAsyncioTestCase):
    async def test_start_answer_and_stop(self):
        logging.disable(logging.CRITICAL)
        answered, polled = asyncio.Event(), []
        user = {"id": 7, "is_bot": False, "first_name": "U"}
        chat = {"id": 7, "type": "private"}
        message = {"message_id": 1, "date": 1, "chat": chat, "from": user, "text": "/start"}

        async def api(request):
            method = request.match_info["method"]
            result = True
            if method == "getMe":
                result = {"id": 1, "is_bot": True, "first_name": "B", "username": "test_bot"}
            elif method == "getUpdates":
                result = [] if polled else [{"update_id": 1, "message": message}]
                polled.append(1)
                await asyncio.sleep(0.05)
            elif method == "sendMessage":
                answered.set()
                result = {**message, "message_id": 2}
            return web.json_response({"ok": True, "result": result})

        telegram = web.Application()
        telegram.router.add_post("/bot{token}/{method}", api)
        server = TestServer(telegram)
        await server.start_server()
        self.addAsyncCleanup(server.close)
        base = TelegramAPIServer.from_base(str(server.make_url("")).rstrip("/"))

        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            port = probe.getsockname()[1]
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(
            program, "Bot", lambda token: Bot(token, session=AiohttpSession(api=base))
        ):
            config = Config(bot_token="1:TEST", web_port=port, data_dir=Path(folder))
            task = asyncio.create_task(program.run(config))
            try:
                await asyncio.wait_for(answered.wait(), 20)
                async with aiohttp.ClientSession() as http:
                    async with http.get(f"http://localhost:{port}/d/wrong") as response:
                        self.assertEqual(response.status, 404)
            finally:
                task.cancel()
                await asyncio.gather(task, return_exceptions=True)
            self.assertTrue(Path(folder, "bot.db").exists())


if __name__ == "__main__":
    unittest.main()
