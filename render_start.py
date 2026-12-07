import os
import runpy
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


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


# Bind Render's port before importing Pbxbot. Importing the package initializes
# Pyrogram and plugins and may fail before Pbxbot/__main__.py can execute.
port = int(os.getenv("PORT", "10000"))
server = ThreadingHTTPServer(("0.0.0.0", port), HealthCheckHandler)
threading.Thread(target=server.serve_forever, daemon=True).start()
print(f"Render health server listening on 0.0.0.0:{port}", flush=True)
os.environ["PBXBOT_HEALTH_SERVER_EXTERNAL"] = "1"

try:
    runpy.run_module("Pbxbot", run_name="__main__", alter_sys=True)
finally:
    server.shutdown()
    server.server_close()
