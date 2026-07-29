"""Gallery & Asset 本地应用服务。

提供单页应用入口和基于 SQLite 的状态读写接口，不依赖第三方包。
"""

from __future__ import annotations

import json
import os
import sqlite3
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import urlparse


PROJECT_ROOT = Path(__file__).resolve().parent
HTML_PATH = PROJECT_ROOT / "app" / "index.html"
DB_PATH = Path(
    os.environ.get("ASSET_DB_PATH", PROJECT_ROOT / "data" / "asset_management.db")
)
HOST = os.environ.get("ASSET_HOST", "127.0.0.1")
PORT = int(os.environ.get("ASSET_PORT", "3000"))
MAX_REQUEST_BYTES = 10 * 1024 * 1024


def connect_db() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    return sqlite3.connect(DB_PATH, timeout=10)


def init_db() -> None:
    with connect_db() as connection:
        connection.execute(
            "CREATE TABLE IF NOT EXISTS state (id INTEGER PRIMARY KEY, data TEXT NOT NULL)"
        )


def load_state() -> Any:
    with connect_db() as connection:
        row = connection.execute("SELECT data FROM state WHERE id = 1").fetchone()
    return json.loads(row[0]) if row else None


def save_state(data: Any) -> None:
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    with connect_db() as connection:
        connection.execute(
            "INSERT OR REPLACE INTO state (id, data) VALUES (1, ?)", (payload,)
        )


class Handler(BaseHTTPRequestHandler):
    def send_json(self, status: int, data: Any) -> None:
        payload = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def do_GET(self) -> None:
        path = urlparse(self.path).path

        if path == "/api/state":
            try:
                self.send_json(200, load_state())
            except (json.JSONDecodeError, sqlite3.Error) as error:
                self.send_json(500, {"error": f"读取数据失败：{error}"})
            return

        if path == "/health":
            self.send_json(200, {"status": "ok"})
            return

        if path == "/":
            try:
                payload = HTML_PATH.read_bytes()
            except FileNotFoundError:
                self.send_json(404, {"error": "应用入口文件不存在"})
                return

            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)
            return

        self.send_json(404, {"error": "资源不存在"})

    def do_HEAD(self) -> None:
        if urlparse(self.path).path != "/":
            self.send_response(404)
            self.end_headers()
            return

        try:
            content_length = HTML_PATH.stat().st_size
        except FileNotFoundError:
            self.send_response(404)
            self.end_headers()
            return

        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(content_length))
        self.end_headers()

    def do_PUT(self) -> None:
        if urlparse(self.path).path != "/api/state":
            self.send_json(404, {"error": "资源不存在"})
            return

        try:
            content_length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            self.send_json(400, {"error": "Content-Length 无效"})
            return

        if content_length <= 0 or content_length > MAX_REQUEST_BYTES:
            self.send_json(413, {"error": "请求内容为空或超过 10 MB"})
            return

        try:
            data = json.loads(self.rfile.read(content_length).decode("utf-8"))
            save_state(data)
        except (UnicodeDecodeError, json.JSONDecodeError):
            self.send_json(400, {"error": "请求内容不是有效的 JSON"})
            return
        except sqlite3.Error as error:
            self.send_json(500, {"error": f"保存数据失败：{error}"})
            return

        self.send_json(200, {"ok": True})

    def log_message(self, message_format: str, *args: object) -> None:
        print(f"{self.address_string()} - {message_format % args}")


def main() -> None:
    init_db()
    server = ThreadingHTTPServer((HOST, PORT), Handler)
    print(f"Gallery & Asset 已启动：http://{HOST}:{PORT}")
    print(f"数据文件：{DB_PATH}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n服务已停止")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
