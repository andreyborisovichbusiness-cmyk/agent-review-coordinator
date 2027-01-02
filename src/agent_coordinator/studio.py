"""Single-user local workspace. Only deterministic checks are reachable over HTTP."""

import asyncio
import json
import time
import webbrowser
from dataclasses import asdict
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib.resources import files
from pathlib import Path

from .benchmark import benchmark
from .demo import run_demo
from .reviews import MAX_BYTES, QUESTIONS, validate
from .workflow import Step, run_workflow

ASSETS = {
    "/": ("index.html", "text/html"),
    "/app.js": ("app.js", "text/javascript"),
    "/activity.js": ("activity.js", "text/javascript"),
    "/app.css": ("app.css", "text/css"),
}
LAB_ASSETS = {
    "/lab/": ("index.html", "text/html"),
    "/lab/lab.css": ("lab.css", "text/css"),
    "/lab/lab.js": ("lab.js", "text/javascript"),
    "/lab/engine.js": ("engine.js", "text/javascript"),
    "/lab/workflow.js": ("workflow.js", "text/javascript"),
    "/lab/outcomes.json": ("outcomes.json", "application/json"),
}


class Handler(BaseHTTPRequestHandler):
    server: ThreadingHTTPServer
    server_version = "Coordinator"
    sys_version = ""

    def setup(self) -> None:
        super().setup()
        self.connection.settimeout(8)

    def log_message(self, format: str, *args: object) -> None:
        pass

    def _reply(self, status: int, data: bytes = b"", mime: str = "application/json") -> None:
        self.send_response(status)
        self.send_header("Content-Type", f"{mime}; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; base-uri 'none'; frame-ancestors 'none'; form-action 'none'; object-src 'none'",
        )
        self.end_headers()
        self.wfile.write(data)

    def _valid_host(self) -> bool:
        return self.headers.get_all("Host") == [f"127.0.0.1:{self.server.server_port}"]

    def do_GET(self) -> None:
        if not self._valid_host():
            self._reply(403)
            return
        path = self.path.partition("?")[0]
        if path in LAB_ASSETS:
            name, mime = LAB_ASSETS[path]
            asset_file = files("agent_coordinator").joinpath("static", "lab", name)
            if asset_file.is_file():
                self._reply(200, asset_file.read_bytes(), mime)
                return
            # A source checkout keeps the same assets in the Pages directory.
            source = Path(__file__).resolve().parent
            source_file = source.parents[1] / "docs" / "lab" / name
            if source.parent.name == "src" and source_file.is_file():
                self._reply(200, source_file.read_bytes(), mime)
            else:
                self._reply(404)
            return
        asset = ASSETS.get(path)
        if not asset:
            self._reply(404)
            return
        name, mime = asset
        self._reply(200, files("agent_coordinator").joinpath("static", name).read_bytes(), mime)

    def _body_size(self) -> int:
        lengths = self.headers.get_all("Content-Length") or []
        if len(lengths) != 1 or "Transfer-Encoding" in self.headers:
            return 0
        size = int(lengths[0])
        return size if 1 <= size <= 6 * MAX_BYTES + 1024 else 0

    def _reject_post(self, status: int) -> None:
        self.close_connection = True
        self._reply(status)
        # Windows can reset a connection closed with unread POST data. Send
        # the rejection first, then discard framed bytes without parsing them.
        try:
            remaining = self._body_size()
            deadline = time.monotonic() + 0.25
            while remaining and (wait := deadline - time.monotonic()) > 0:
                self.connection.settimeout(wait)
                chunk = self.rfile.read1(min(remaining, 8192))
                if not chunk:
                    break
                remaining -= len(chunk)
        except (OSError, ValueError):
            return

    def do_POST(self) -> None:
        if (
            not self._valid_host()
            or self.headers.get_all("Origin") != [f"http://{self.headers['Host']}"]
            or self.headers.get("X-Review") != "local"
        ):
            self._reject_post(403)
            return
        if self.path not in ("/api/review", "/api/demo", "/api/benchmark"):
            self._reject_post(404)
            return
        if (
            self.headers.get_content_type() != "application/json"
            or "Transfer-Encoding" in self.headers
        ):
            self._reject_post(415)
            return
        try:
            size = self._body_size()
            if not size:
                self._reply(413)
                return
            body = json.loads(self.rfile.read(size).decode("utf-8"))
            if not isinstance(body, dict):
                raise ValueError
            if self.path == "/api/benchmark":
                if body:
                    raise ValueError
                result = asyncio.run(benchmark())
            elif self.path == "/api/demo":
                result = asyncio.run(run_demo())
            else:
                if (
                    set(body) != {"text", "checks", "language", "revision", "editor"}
                    or not isinstance(body["checks"], list)
                    or type(body["editor"]) is not bool
                ):
                    raise ValueError
                names = validate(body["text"], body["checks"], body["language"])
                steps = [Step(name, name, QUESTIONS[name]) for name in names]
                if body["editor"]:
                    steps.append(
                        Step(
                            "summary",
                            "editor",
                            "Summarize the supplied reports and list unresolved findings.",
                            tuple(names),
                        )
                    )
                result = asyncio.run(
                    run_workflow(
                        body["text"],
                        steps,
                        revision=body["revision"],
                        language=body["language"],
                    )
                )
                result["provider"] = "local"
                result["plan"] = {"steps": [asdict(step) for step in steps]}
            self._reply(200, json.dumps(result, ensure_ascii=False).encode("utf-8"))
        except (ValueError, KeyError, TypeError, RecursionError):
            self._reply(400)


def make_server(port: int = 0) -> ThreadingHTTPServer:
    return ThreadingHTTPServer(("127.0.0.1", port), Handler)


def serve(port: int, language: str, launch: bool) -> None:
    with make_server(port) as server:
        url = f"http://127.0.0.1:{server.server_port}/?lang={language}"
        print(url, flush=True)
        if launch:
            webbrowser.open(url)
        server.serve_forever()
