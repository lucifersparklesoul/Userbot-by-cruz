import asyncio
import os
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


# Python 3.14 no longer creates a current loop for MainThread on demand.
# Create it before importing pyrogram/pyroaddon, as pyroaddon imports it eagerly.
loop = asyncio.new_event_loop()
asyncio.set_event_loop(loop)


class HealthCheckHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path not in ("/", "/health"):
            self.send_error(404)
            return
        self.send_response(200)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.end_headers()
        self.wfile.write(b"ok\n")

    def log_message(self, format, *args):
        pass


port = int(os.getenv("PORT", "10000"))
health_server = ThreadingHTTPServer(("0.0.0.0", port), HealthCheckHandler)
threading.Thread(target=health_server.serve_forever, daemon=True).start()
print(f"Health server listening on 0.0.0.0:{port}", flush=True)

from pyrogram import idle

from Pbxbot import __version__
from Pbxbot.core import (
    Config,
    GachaBotsSetup,
    TemplateSetup,
    UserSetup,
    db,
    Pbxbot,
)
from Pbxbot.functions.tools import initialize_git
from Pbxbot.functions.utility import BList, Flood, TGraph


async def main():
    await Pbxbot.startup()
    await db.connect()
    await UserSetup()
    await GachaBotsSetup()
    await TemplateSetup()
    await Flood.updateFromDB()
    await BList.updateBlacklists()
    await TGraph.setup()
    await initialize_git(Config.PLUGINS_REPO)
    await Pbxbot.start_message(__version__)
    await idle()


if __name__ == "__main__":
    try:
        loop.run_until_complete(main())
    finally:
        health_server.shutdown()
        loop.close()
        asyncio.set_event_loop(None)
