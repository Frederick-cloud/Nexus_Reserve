"""Gallery & Asset 本地应用服务。

提供单页应用入口和基于 SQLite 的状态读写接口，不依赖第三方包。
"""

from __future__ import annotations

import json
import os
import re
import sqlite3
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import oidc_auth


PROJECT_ROOT = Path(__file__).resolve().parent
HTML_PATH = PROJECT_ROOT / "app" / "index.html"
DB_PATH = Path(
    os.environ.get("ASSET_DB_PATH", PROJECT_ROOT / "data" / "asset_management.db")
)
# 默认监听所有 IPv4 网卡，允许同一局域网内的设备通过本机 IP 访问。
# 如需限制为仅本机访问，可设置 ASSET_HOST=127.0.0.1。
HOST = os.environ.get("ASSET_HOST", "0.0.0.0")
PORT = int(os.environ.get("ASSET_PORT", "3000"))
MAX_REQUEST_BYTES = 32 * 1024 * 1024


def safe_display_path(path: Path) -> str:
    """返回适合日志显示的路径，避免暴露项目目录之外的完整地址。"""
    try:
        return path.resolve().relative_to(PROJECT_ROOT).as_posix()
    except ValueError:
        return path.name


@contextmanager
def connect_db():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(DB_PATH, timeout=10)
    connection.execute("PRAGMA foreign_keys=ON")
    try:
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def init_db() -> None:
    with connect_db() as connection:
        connection.execute(
            "CREATE TABLE IF NOT EXISTS state (id INTEGER PRIMARY KEY, data TEXT NOT NULL)"
        )
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT NOT NULL UNIQUE COLLATE NOCASE,
                display_name TEXT NOT NULL,
                password_hash TEXT NOT NULL,
                password_salt TEXT NOT NULL,
                role TEXT NOT NULL CHECK (role IN ('borrower', 'approver')),
                created_at INTEGER NOT NULL
            )
            """
        )
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS sessions (
                token_hash TEXT PRIMARY KEY,
                user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                expires_at INTEGER NOT NULL
            )
            """
        )
        connection.execute(
            "CREATE INDEX IF NOT EXISTS sessions_user_id_idx ON sessions(user_id)"
        )
    oidc_auth.init_schema(DB_PATH)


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


# 仅审批人可修改的顶层字段；借用人提交时保留服务端版本。
PROTECTED_KEYS = (
    "assets",
    "kits",
    "rules",
    "commentators",
    "galleryServices",
    "missingReports",
    "liabilities",
)
def _sanitize_borrower_item(
    incoming: Any, current: Any, owner_field: str, app_user_id: str
) -> Any:
    """限制借用人对自身记录的改动，禁止状态抬升。"""
    if not isinstance(incoming, dict):
        return current
    if not isinstance(current, dict):
        # 借用人新建的记录只允许 pending 起步。
        created = dict(incoming)
        created[owner_field] = app_user_id
        created["status"] = "pending"
        return created
    if current.get(owner_field) != app_user_id:
        return current
    merged = dict(incoming)
    for immutable in ("id", owner_field, "targetType", "targetId"):
        if immutable in current:
            merged[immutable] = current[immutable]
    incoming_status = merged.get("status")
    current_status = current.get("status")
    allowed_cancellation = incoming_status == "cancelled" and current_status in {
        "pending", "approved"
    }
    if incoming_status != current_status and not allowed_cancellation:
        merged["status"] = current_status
    return merged


def _restore_booking_inventory(merged: dict, booking: dict) -> None:
    """借用人取消已通过的预约时，服务端回补对应库存。"""
    target = booking.get("targetId")
    if booking.get("targetType") == "kit":
        if isinstance(merged.get("kits"), list):
            merged["kits"] = [
                {**k, "status": "available", "currentHolderId": None}
                if k.get("id") == target
                else k
                for k in merged["kits"]
            ]
        if isinstance(merged.get("assets"), list):
            merged["assets"] = [
                {**a, "status": "available", "currentHolderId": None}
                if a.get("kitId") == target and a.get("status") == "borrowed"
                else a
                for a in merged["assets"]
            ]
    else:
        if isinstance(merged.get("assets"), list):
            restored = []
            for a in merged["assets"]:
                if a.get("id") == target:
                    new = dict(a)
                    new["availQty"] = min(new.get("totalQty", 1), new.get("availQty", 0) + 1)
                    if new.get("status") == "borrowed":
                        new["status"] = "available"
                    new["currentHolderId"] = None
                    restored.append(new)
                else:
                    restored.append(a)
            merged["assets"] = restored


def merge_borrower_state(current: Any, incoming: Any, app_user_id: str) -> dict:
    """借用人只能写入自己的预约/场地记录；其余一律以服务端为准。"""
    if not isinstance(current, dict):
        current = {}
    if not isinstance(incoming, dict):
        return dict(current)
    merged = dict(current)
    for key in PROTECTED_KEYS:
        if key in current:
            merged[key] = current[key]

    current_bookings = {}
    for item in current.get("bookings", []) or []:
        if isinstance(item, dict) and "id" in item:
            current_bookings[item["id"]] = item

    def merge_collection(field: str, owner_field: str) -> None:
        current_items = {}
        for item in current.get(field, []) or []:
            if isinstance(item, dict) and "id" in item:
                current_items[item["id"]] = item
        merged_items = dict(current_items)
        for item in incoming.get(field, []) or []:
            if not isinstance(item, dict) or "id" not in item:
                continue
            previous = current_items.get(item["id"])
            if previous is None or previous.get(owner_field) == app_user_id:
                merged_items[item["id"]] = _sanitize_borrower_item(
                    item, previous, owner_field, app_user_id
                )
        merged[field] = list(merged_items.values())

    merge_collection("bookings", "borrowerId")
    merge_collection("reservations", "applicantId")

    # 借用人把自己的“已通过”预约取消时，服务端回补库存（客户端的库存改动不被信任）。
    for booking in merged.get("bookings", []) or []:
        if not isinstance(booking, dict):
            continue
        if booking.get("borrowerId") != app_user_id:
            continue
        prev = current_bookings.get(booking.get("id"))
        if prev and prev.get("status") == "approved" and booking.get("status") == "cancelled":
            _restore_booking_inventory(merged, booking)
    return merged


def filter_state_for_user(state: Any, app_user_id: str) -> Any:
    """user 只获取自己的预约、场地申请和追责记录。"""
    if not isinstance(state, dict):
        return state
    filtered = dict(state)
    ownership = {
        "bookings": "borrowerId",
        "reservations": "applicantId",
        "missingReports": "borrowerId",
        "liabilities": "borrowerId",
    }
    for collection, owner_field in ownership.items():
        value = state.get(collection)
        if isinstance(value, list):
            filtered[collection] = [
                item for item in value
                if isinstance(item, dict) and item.get(owner_field) == app_user_id
            ]
    return filtered


class Handler(BaseHTTPRequestHandler):
    def log_request(self, code="-", size="-") -> None:
        # callback query 包含一次性 code/state，访问日志只记录 path。
        oidc_auth.LOGGER.info("%s %s -> %s", self.command, urlparse(self.path).path, code)

    def send_security_headers(self) -> None:
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "same-origin")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; script-src 'self' 'unsafe-inline'; "
            "style-src 'self' 'unsafe-inline'; img-src 'self' data:; connect-src 'self'",
        )

    def send_json(
        self, status: int, data: Any, headers: dict[str, str] | None = None
    ) -> None:
        payload = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "no-store")
        self.send_security_headers()
        for name, value in (headers or {}).items():
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(payload)

    def send_redirect(
        self, location: str, headers: dict[str, str] | None = None
    ) -> None:
        self.send_response(302)
        self.send_header("Location", location)
        self.send_header("Cache-Control", "no-store")
        self.send_security_headers()
        for name, value in (headers or {}).items():
            self.send_header(name, value)
        self.end_headers()

    def read_json_body(self) -> dict[str, Any]:
        try:
            content_length = int(self.headers.get("Content-Length", "0"))
        except ValueError as error:
            raise ValueError("Content-Length 无效") from error
        if content_length <= 0 or content_length > MAX_REQUEST_BYTES:
            raise ValueError("请求内容为空或超过 10 MB")
        try:
            payload = json.loads(self.rfile.read(content_length).decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as error:
            raise ValueError("请求内容不是有效的 JSON") from error
        if not isinstance(payload, dict):
            raise ValueError("请求内容必须是 JSON 对象")
        return payload

    def current_user(self) -> dict[str, Any] | None:
        return oidc_auth.current_user(self, DB_PATH)

    def require_user(self) -> dict[str, Any] | None:
        user = self.current_user()
        if user is None:
            self.send_json(401, {"error": "请先登录"})
        return user

    def do_GET(self) -> None:
        path = urlparse(self.path).path

        if path == "/api/auth/login":
            oidc_auth.start_login(self, DB_PATH)
            return

        if path == "/api/auth/callback":
            oidc_auth.finish_login(self, DB_PATH)
            return

        if path == "/api/auth/me":
            user = self.current_user()
            if user is None:
                self.send_json(401, {"error": "未登录"})
            else:
                self.send_json(200, {"user": user})
            return

        if path == "/api/users":
            user = self.require_user()
            if user is None:
                return
            if user.get("role") != "super":
                self.send_json(403, {"error": "禁止访问账号列表"})
                return
            with connect_db() as connection:
                rows = connection.execute(
                    """SELECT central_user_id,email,display_name,legacy_principal_key
                       FROM identity_links ORDER BY email"""
                ).fetchall()
            users = [
                {
                    "id": row[0], "email": row[1], "displayName": row[2],
                    "appUserId": row[3],
                }
                for row in rows
            ]
            self.send_json(200, {"users": users})
            return

        if path == "/api/state":
            user = self.require_user()
            if user is None:
                return
            try:
                state = load_state()
                if user.get("role") == "user":
                    state = filter_state_for_user(state, user.get("appUserId", ""))
                self.send_json(200, state)
            except (json.JSONDecodeError, sqlite3.Error):
                self.send_json(500, {"error": "读取数据失败"})
            return

        if path == "/health":
            self.send_json(200, {"status": "ok"})
            return

        if path == "/":
            try:
                payload = HTML_PATH.read_text("utf-8")
            except FileNotFoundError:
                self.send_json(404, {"error": "应用入口文件不存在"})
                return

            # 只注入当前 user 本人；pmo/super 可获取业务追责所需的姓名，不含邮箱和权限信息。
            all_extra: list[dict[str, Any]] = []
            known_ids = set(re.findall(r'"id":"([^"]+)"', payload))
            current = self.current_user()
            if current:
                if current.get("role") in {"pmo", "super"}:
                    with connect_db() as connection:
                        rows = connection.execute(
                            "SELECT legacy_principal_key,display_name FROM identity_links ORDER BY display_name"
                        ).fetchall()
                else:
                    rows = [(current["appUserId"], current["displayName"])]
                for principal, display_name in rows:
                    if principal not in known_ids:
                        known_ids.add(principal)
                        all_extra.append(
                            {
                                "id": principal, "name": display_name, "role": "内部用户",
                                "department": "", "avatar": "🧑‍💼", "appUserId": principal,
                            }
                        )

            # state 中配置的评论员（带 isGuide 标记）
            try:
                state = load_state()
                if state and isinstance(state, dict):
                    for commentator in (state.get("commentators") or []):
                        cid = commentator.get("id", "")
                        if cid and cid not in known_ids:
                            known_ids.add(cid)
                            langs_json = json.dumps(
                                commentator.get("languages", ["中文"]),
                                ensure_ascii=False,
                            )
                            all_extra.append(
                                {
                                    "id": cid, "name": commentator.get("name", ""),
                                    "role": commentator.get("role", "展览讲解员"),
                                    "department": commentator.get("department", "品牌部"),
                                    "avatar": commentator.get("avatar", "🧑‍💼"),
                                    "isGuide": True,
                                    "languages": json.loads(langs_json),
                                }
                            )
            except Exception:
                pass

            if all_extra:
                encoded = json.dumps(all_extra, ensure_ascii=False, separators=(",", ":"))[1:-1]
                payload = payload.replace(
                    "}],mw=Qi.filter",
                    "}," + encoded + "],mw=Qi.filter",
                    1,
                )

            payload_bytes = payload.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(payload_bytes)))
            self.send_header("Cache-Control", "no-store")
            self.send_security_headers()
            self.end_headers()
            self.wfile.write(payload_bytes)
            return

        self.send_json(404, {"error": "资源不存在"})

    def do_POST(self) -> None:
        path = urlparse(self.path).path

        if path in {"/api/auth/register", "/api/auth/login"}:
            self.send_json(410, {"error": "本地账号登录与注册已停用，请使用统一账号登录"})
            return

        if path == "/api/auth/logout":
            oidc_auth.logout(self, DB_PATH)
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
        self.send_header("Cache-Control", "no-store")
        self.send_security_headers()
        self.end_headers()

    def do_PUT(self) -> None:
        if urlparse(self.path).path != "/api/state":
            self.send_json(404, {"error": "资源不存在"})
            return

        user = self.require_user()
        if user is None:
            return

        try:
            data = self.read_json_body()
        except ValueError as error:
            self.send_json(400, {"error": str(error)})
            return

        try:
            with connect_db() as connection:
                connection.execute("BEGIN IMMEDIATE")
                row = connection.execute("SELECT data FROM state WHERE id=1").fetchone()
                current = json.loads(row[0]) if row else {}
                if user.get("role") in {"pmo", "super"}:
                    updated = data
                elif user.get("role") == "user":
                    updated = merge_borrower_state(current, data, user.get("appUserId", ""))
                else:
                    raise PermissionError("未授权角色")
                payload = json.dumps(updated, ensure_ascii=False, separators=(",", ":"))
                connection.execute(
                    "INSERT INTO state(id,data) VALUES(1,?) ON CONFLICT(id) DO UPDATE SET data=excluded.data",
                    (payload,),
                )
        except PermissionError:
            self.send_json(403, {"error": "禁止修改业务数据"})
            return
        except (sqlite3.Error, json.JSONDecodeError):
            self.send_json(500, {"error": "保存数据失败"})
            return

        self.send_json(200, {"ok": True})

def main() -> None:
    oidc_auth.validate_configuration()
    init_db()
    server = ThreadingHTTPServer((HOST, PORT), Handler)
    if HOST == "0.0.0.0":
        print(f"Gallery & Asset 已启动：本机访问 http://127.0.0.1:{PORT}")
        print(f"局域网访问：http://<本机局域网IP>:{PORT}")
    else:
        print(f"Gallery & Asset 已启动：http://{HOST}:{PORT}")
    print(f"数据文件：{safe_display_path(DB_PATH)}")
    print(f"统一账号中心：{oidc_auth.OIDC_ISSUER}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n服务已停止")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
