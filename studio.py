"""Local single-user studio."""

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import base64, json, threading, webbrowser, sys, secrets, traceback
from convert import job, archive

root = Path(__file__).resolve().parent
lock = threading.Lock()
token = secrets.token_hex(24)


class Handler(BaseHTTPRequestHandler):
    def respond(self, body, kind="text/plain; charset=utf-8", status=200):
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.end_headers()
        try:
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def valid_host(self):
        return self.headers.get("Host") == f"127.0.0.1:{self.server.server_port}"

    def do_GET(self):
        if not self.valid_host():
            return self.send_error(403)
        if self.path == "/":
            return self.respond(
                (root / "index.html")
                .read_bytes()
                .replace(b"__TOKEN__", token.encode()),
                "text/html; charset=utf-8",
            )
        if self.path == "/example.png":
            return self.respond((root / "example/flower.png").read_bytes(), "image/png")
        return self.send_error(404)

    def do_POST(self):
        if (
            self.path != "/convert"
            or not self.valid_host()
            or self.headers.get("X-Studio-Token") != token
        ):
            return self.send_error(403)
        if not lock.acquire(False):
            return self.respond(b"A job is already running.", status=409)
        try:
            size = int(self.headers.get("Content-Length", 0))
            if not 0 < size <= 15 * 1024**2:
                raise ValueError("Maximum 15 MB.")
            opts = json.loads(self.headers["X-Settings"])
            if not isinstance(opts, dict):
                raise ValueError("Invalid settings")
            r = job(self.rfile.read(size), opts)
            r["zip"] = base64.b64encode(archive(r)).decode()
            self.respond(json.dumps(r).encode(), "application/json")
        except (ValueError, KeyError, TypeError, OSError) as e:
            self.respond(str(e).encode(), status=400)
        except Exception:
            traceback.print_exc()
            self.respond(
                b"Conversion failed. Try simpler, flat-colour artwork.", status=500
            )
        finally:
            lock.release()


if __name__ == "__main__":
    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        url = f"http://127.0.0.1:{server.server_port}/"
        print("Needlecraft   " + url + "   |   Ctrl+C to close", flush=True)
        if "--no-browser" not in sys.argv:
            webbrowser.open(url)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
