import asyncio
import os
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


# Install an event loop before importing Pyrogram/pyroaddon. Python 3.11 is
# pinned in .python-version; explicit setup also keeps plugin imports reliable.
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


health_server = None
if os.getenv("PBXBOT_HEALTH_SERVER_EXTERNAL") != "1":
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


async def shutdown():
    clients = [*Pbxbot.users, Pbxbot.bot]
    for client in clients:
        try:
            if client.is_connected:
                await client.stop()
        except Exception as error:
            print(f"Error stopping Telegram client: {error}", flush=True)

    try:
        db.client.close()
    except Exception as error:
        print(f"Error closing database client: {error}", flush=True)

    current = asyncio.current_task(loop=loop)
    pending = [task for task in asyncio.all_tasks(loop) if task is not current and not task.done()]
    for task in pending:
        task.cancel()
    if pending:
        await asyncio.gather(*pending, return_exceptions=True)


if __name__ == "__main__":
    try:
        loop.run_until_complete(main())
    finally:
        try:
            loop.run_until_complete(shutdown())
            loop.run_until_complete(loop.shutdown_asyncgens())
        finally:
            if health_server is not None:
                health_server.shutdown()
                health_server.server_close()
            loop.close()
            asyncio.set_event_loop(None)
