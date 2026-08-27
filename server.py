"""Gallery & Asset 本地应用服务。

提供单页应用入口和基于 SQLite 的状态读写接口，不依赖第三方包。
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import re
import secrets
import smtplib
import sqlite3
import threading
import time
from email.message import EmailMessage
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import urlparse


PROJECT_ROOT = Path(__file__).resolve().parent
HTML_PATH = PROJECT_ROOT / "app" / "index.html"
DB_PATH = Path(
    os.environ.get("ASSET_DB_PATH", PROJECT_ROOT / "data" / "asset_management.db")
)
# 默认监听所有 IPv4 网卡，允许同一局域网内的设备通过本机 IP 访问。
# 如需限制为仅本机访问，可设置 ASSET_HOST=127.0.0.1。
HOST = os.environ.get("ASSET_HOST", "0.0.0.0")
PORT = int(os.environ.get("ASSET_PORT", "3000"))
APPROVER_CODE = os.environ.get("ASSET_APPROVER_CODE", "admin123")
# 忘记密码的邮箱验证码：SMTP 配置。未配置 ASSET_SMTP_HOST 时验证码仅打印到服务端
# 控制台（演示模式），不发送邮件。
SMTP_HOST = os.environ.get("ASSET_SMTP_HOST", "").strip()
SMTP_PORT = int(os.environ.get("ASSET_SMTP_PORT", "465"))
SMTP_USER = os.environ.get("ASSET_SMTP_USER", "").strip()
SMTP_PASS = os.environ.get("ASSET_SMTP_PASS", "")
SMTP_FROM = os.environ.get("ASSET_SMTP_FROM", "").strip() or SMTP_USER
RESET_CODE_TTL_SECONDS = 10 * 60
RESET_CODE_COOLDOWN_SECONDS = 60
RESET_CODE_HOURLY_LIMIT = 5
RESET_CODE_MAX_ATTEMPTS = 5
# 公网访问地址（如 Cloudflare 隧道地址）。设置后所有设备二维码优先使用该地址，
# 供微信等手机网络直接打开。
PUBLIC_URL = os.environ.get("ASSET_PUBLIC_URL", "").strip().rstrip("/")


def detect_lan_ip() -> str:
    """获取本机局域网 IPv4 地址（UDP 出向探测，不真正发包）。"""
    import socket

    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.connect(("223.5.5.5", 53))
            return sock.getsockname()[0]
    except OSError:
        return ""


# 显式配置的公网地址（环境变量/隧道）固定使用；未配置时每次请求动态探测本机
# 当前局域网 IP——避免换网络/路由器重新分配 IP 后二维码失效，无需重启服务。
# ASSET_QR_MODE=hostname 时二维码改用 http://<主机名>.local 地址：主机名永不
# 变化，打印出来的二维码长期有效（要求手机能解析 mDNS，可先用手机浏览器打开
# http://<主机名>.local:3000 测试）。
CONFIGURED_PUBLIC_URL = PUBLIC_URL
QR_MODE = os.environ.get("ASSET_QR_MODE", "ip").strip().lower()


def current_public_url() -> str:
    """二维码使用的地址：优先显式配置的公网地址，其次主机名，最后当前局域网 IP。"""
    if CONFIGURED_PUBLIC_URL:
        return CONFIGURED_PUBLIC_URL
    if HOST in ("127.0.0.1", "localhost"):
        return ""
    if QR_MODE == "hostname":
        import socket

        try:
            name = socket.gethostname().split(".")[0].strip().lower()
        except OSError:
            name = ""
        if name:
            return f"http://{name}.local:{PORT}"
    ip = detect_lan_ip()
    return f"http://{ip}:{PORT}" if ip else ""
MAX_REQUEST_BYTES = 32 * 1024 * 1024
SESSION_COOKIE = "nexus_session"
SESSION_TTL_SECONDS = 7 * 24 * 60 * 60
PASSWORD_ITERATIONS = 240_000
EMAIL_PATTERN = re.compile(r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}$")
LEGACY_EMAIL_DOMAIN = "cn.pwc.com"

# 每个系统（端）各有一个万能账号，统一使用邮箱登录。
SUPER_ACCOUNTS = (
    {
        "email": "borrower.super@cn.pwc.com",
        "display_name": "借用人万能账号",
        "role": "borrower",
        "password": "Borrower2026!",
    },
    {
        "email": "approver.super@cn.pwc.com",
        "display_name": "审批人万能账号",
        "role": "approver",
        "password": "Approver2026!",
    },
)


def safe_display_path(path: Path) -> str:
    """返回适合日志显示的路径，避免暴露项目目录之外的完整地址。"""
    try:
        return path.resolve().relative_to(PROJECT_ROOT).as_posix()
    except ValueError:
        return path.name


def connect_db() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    return sqlite3.connect(DB_PATH, timeout=10)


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
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS reset_codes (
                email TEXT PRIMARY KEY COLLATE NOCASE,
                code_hash TEXT NOT NULL,
                expires_at INTEGER NOT NULL,
                created_at INTEGER NOT NULL,
                attempts INTEGER NOT NULL DEFAULT 0
            )
            """
        )


def migrate_legacy_usernames() -> None:
    """把历史的用户名账号统一迁移为邮箱形式登录。"""
    with connect_db() as connection:
        connection.execute(
            "UPDATE users SET username = lower(username) WHERE username NOT LIKE '%@%'"
        )
        rows = connection.execute("SELECT id, username FROM users").fetchall()
        existing = {row[0].lower() for row in connection.execute("SELECT username FROM users")}
        for user_id, username in rows:
            if not username:
                continue
            if username.endswith("@nexusreserve.com"):
                candidate = username[: -len("nexusreserve.com")] + LEGACY_EMAIL_DOMAIN
                suffix = 1
                while candidate in existing:
                    suffix += 1
                    candidate = f"{username.split('@')[0]}{suffix}@{LEGACY_EMAIL_DOMAIN}"
                existing.discard(username.lower())
                existing.add(candidate)
                connection.execute(
                    "UPDATE users SET username = ? WHERE id = ?", (candidate, user_id)
                )
                continue
            if "@" in username:
                continue
            candidate = f"{username.lower()}@{LEGACY_EMAIL_DOMAIN}"
            suffix = 1
            while candidate in existing:
                suffix += 1
                candidate = f"{username.lower()}{suffix}@{LEGACY_EMAIL_DOMAIN}"
            existing.add(candidate)
            connection.execute(
                "UPDATE users SET username = ? WHERE id = ?", (candidate, user_id)
            )


def ensure_super_accounts() -> None:
    """为每个端预置一个万能账号（已存在则跳过，不重置密码）。"""
    with connect_db() as connection:
        for account in SUPER_ACCOUNTS:
            row = connection.execute(
                "SELECT id FROM users WHERE username = ?", (account["email"],)
            ).fetchone()
            if row:
                continue
            salt = secrets.token_bytes(16)
            connection.execute(
                """
                INSERT INTO users
                    (username, display_name, password_hash, password_salt, role, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    account["email"],
                    account["display_name"],
                    hash_password(account["password"], salt),
                    base64.b64encode(salt).decode("ascii"),
                    account["role"],
                    int(time.time()),
                ),
            )


def hash_password(password: str, salt: bytes) -> str:
    digest = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt, PASSWORD_ITERATIONS
    )
    return base64.b64encode(digest).decode("ascii")


def send_reset_email(email: str, code: str) -> bool:
    """发送密码重置验证码邮件。未配置 SMTP 时降级为控制台打印（演示模式）。

    返回 True 表示已通过邮件发送，False 表示仅控制台打印。
    """
    if not SMTP_HOST:
        print(f"[演示模式] 未配置 ASSET_SMTP_HOST，验证码打印如下 -> {email}: {code}")
        return False

    def worker() -> None:
        message = EmailMessage()
        message["From"] = SMTP_FROM or SMTP_USER
        message["To"] = email
        message["Subject"] = "【Nexus Reserve】密码重置验证码"
        message.set_content(
            f"你的密码重置验证码为：{code}\n\n"
            f"验证码 {RESET_CODE_TTL_SECONDS // 60} 分钟内有效，请输入到重置页面完成修改。\n"
            "如非本人操作，请忽略本邮件。"
        )
        try:
            if SMTP_PORT == 465:
                server = smtplib.SMTP_SSL(SMTP_HOST, SMTP_PORT, timeout=20)
            else:
                server = smtplib.SMTP(SMTP_HOST, SMTP_PORT, timeout=20)
                server.starttls()
            with server:
                if SMTP_USER:
                    server.login(SMTP_USER, SMTP_PASS)
                server.send_message(message)
            print(f"重置验证码邮件已发送：{email}")
        except Exception as error:  # noqa: BLE001
            print(f"验证码邮件发送失败：{error}")

    threading.Thread(target=worker, daemon=True).start()
    return True


def session_hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def user_payload(row: tuple[Any, ...]) -> dict[str, Any]:
    return {
        "id": row[0],
        "username": row[1],
        "email": row[1],
        "displayName": row[2],
        "role": row[3],
        "appUserId": f"account-{row[0]}",
    }


def create_session(user_id: int) -> tuple[str, str]:
    token = secrets.token_urlsafe(32)
    expires_at = int(time.time()) + SESSION_TTL_SECONDS
    with connect_db() as connection:
        connection.execute(
            "INSERT INTO sessions (token_hash, user_id, expires_at) VALUES (?, ?, ?)",
            (session_hash(token), user_id, expires_at),
        )
        connection.execute("DELETE FROM sessions WHERE expires_at <= ?", (int(time.time()),))
    cookie = (
        f"{SESSION_COOKIE}={token}; Path=/; HttpOnly; SameSite=Lax; "
        f"Max-Age={SESSION_TTL_SECONDS}"
    )
    return token, cookie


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
    "missingReports",
    "liabilities",
)
# 借用人不得自行抬升的状态（防止自我审批/自我取货）。
BORROWER_BLOCKED_STATUSES = {"approved", "picked", "accountability", "returned"}


def _sanitize_borrower_item(incoming: Any, current: Any, owner_field: str) -> Any:
    """限制借用人对自身记录的改动，禁止状态抬升。"""
    if not isinstance(incoming, dict):
        return current
    if not isinstance(current, dict):
        # 借用人新建的记录只允许 pending 起步。
        created = dict(incoming)
        created["status"] = "pending"
        return created
    merged = dict(incoming)
    incoming_status = merged.get("status")
    current_status = current.get("status")
    if incoming_status in BORROWER_BLOCKED_STATUSES and incoming_status != current_status:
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
            if item.get(owner_field) == app_user_id:
                merged_items[item["id"]] = _sanitize_borrower_item(
                    item, current_items.get(item["id"]), owner_field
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


class Handler(BaseHTTPRequestHandler):
    def send_json(
        self, status: int, data: Any, headers: dict[str, str] | None = None
    ) -> None:
        payload = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "no-store")
        for name, value in (headers or {}).items():
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(payload)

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

    def session_token(self) -> str | None:
        # 只使用每个浏览器标签页独立的 Authorization token。
        # 不再回退到共享 cookie，否则所有标签页都会共享同一个账号。
        auth_header = self.headers.get("Authorization", "")
        if auth_header.startswith("Bearer "):
            token = auth_header[7:].strip()
            if token:
                return token
        return None

    def current_user(self) -> dict[str, Any] | None:
        token = self.session_token()
        if not token:
            return None
        with connect_db() as connection:
            row = connection.execute(
                """
                SELECT users.id, users.username, users.display_name, users.role
                FROM sessions
                JOIN users ON users.id = sessions.user_id
                WHERE sessions.token_hash = ? AND sessions.expires_at > ?
                """,
                (session_hash(token), int(time.time())),
            ).fetchone()
        return user_payload(row) if row else None

    def require_user(self) -> dict[str, Any] | None:
        user = self.current_user()
        if user is None:
            self.send_json(401, {"error": "请先登录"})
        return user

    def do_GET(self) -> None:
        path = urlparse(self.path).path

        if path == "/api/auth/me":
            user = self.current_user()
            if user is None:
                self.send_json(401, {"error": "未登录"})
            else:
                self.send_json(
                    200, {"user": user, "token": self.session_token() or ""}
                )
            return

        if path == "/api/users":
            if self.require_user() is None:
                return
            with connect_db() as connection:
                rows = connection.execute(
                    "SELECT id, username, display_name, role FROM users ORDER BY id"
                ).fetchall()
            users = [user_payload(row) for row in rows]
            self.send_json(200, {"users": users})
            return

        if path == "/api/state":
            if self.require_user() is None:
                return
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
                payload = HTML_PATH.read_text("utf-8")
            except FileNotFoundError:
                self.send_json(404, {"error": "应用入口文件不存在"})
                return

            if PUBLIC_URL:
                payload = payload.replace(
                    "<head>",
                    "<head><script>window.__ASSET_PUBLIC_URL__="
                    + json.dumps(PUBLIC_URL)
                    + ";</script>",
                    1,
                )
            else:
                live_public_url = current_public_url()
                if live_public_url:
                    payload = payload.replace(
                        "<head>",
                        "<head><script>window.__ASSET_PUBLIC_URL__="
                        + json.dumps(live_public_url)
                        + ";</script>",
                        1,
                    )

            # 收集所有需要注入 Qi 数组的额外用户（数据库用户 + 评论员）
            all_extra = []
            known_ids = set(re.findall(r'"id":"([^"]+)"', payload))

            # 数据库注册用户
            with connect_db() as connection:
                rows = connection.execute(
                    "SELECT id, username, display_name, role FROM users ORDER BY id"
                ).fetchall()
            for row in rows:
                uid = f"account-{row[0]}"
                if uid not in known_ids:
                    known_ids.add(uid)
                    all_extra.append(
                        '{"id":"' + uid + '","name":"' + row[2]
                        + '","role":"' + row[3]
                        + '","department":"","avatar":"'
                        + chr(0x1F9D1) + chr(0x200D) + chr(0x1F4BC)
                        + '","appUserId":"' + uid + '"}'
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
                                '{"id":"' + cid
                                + '","name":"' + commentator.get("name", "")
                                + '","role":"' + commentator.get("role", "展览讲解员")
                                + '","department":"' + commentator.get("department", "品牌部")
                                + '","avatar":"' + commentator.get("avatar", chr(0x1F9D1) + chr(0x200D) + chr(0x1F4BC))
                                + '","isGuide":true,"languages":' + langs_json
                                + '}'
                            )
            except Exception:
                pass

            if all_extra:
                payload = payload.replace(
                    "}],mw=Qi.filter",
                    "}," + ",".join(all_extra) + "],mw=Qi.filter",
                    1,
                )

            payload_bytes = payload.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(payload_bytes)))
            self.end_headers()
            self.wfile.write(payload_bytes)
            return

        self.send_json(404, {"error": "资源不存在"})

    def do_POST(self) -> None:
        path = urlparse(self.path).path

        if path == "/api/auth/register":
            try:
                data = self.read_json_body()
            except ValueError as error:
                self.send_json(400, {"error": str(error)})
                return

            email = str(data.get("email") or data.get("username") or "").strip().lower()
            display_name = str(data.get("displayName", "")).strip()
            password = str(data.get("password", ""))
            role = str(data.get("role", "borrower"))
            approver_code = str(data.get("approverCode", ""))

            if len(email) > 254 or not EMAIL_PATTERN.fullmatch(email):
                self.send_json(400, {"error": "请输入正确的邮箱地址"})
                return
            if not 2 <= len(display_name) <= 40:
                self.send_json(400, {"error": "姓名需为 2–40 个字符"})
                return
            if len(password) < 8:
                self.send_json(400, {"error": "密码至少需要 8 位"})
                return
            if role not in {"borrower", "approver"}:
                self.send_json(400, {"error": "账号角色无效"})
                return
            if role == "approver" and (
                not APPROVER_CODE
                or not hmac.compare_digest(approver_code, APPROVER_CODE)
            ):
                self.send_json(403, {"error": "审批人注册码无效或服务端尚未配置"})
                return

            salt = secrets.token_bytes(16)
            try:
                with connect_db() as connection:
                    cursor = connection.execute(
                        """
                        INSERT INTO users
                            (username, display_name, password_hash, password_salt, role, created_at)
                        VALUES (?, ?, ?, ?, ?, ?)
                        """,
                        (
                            email,
                            display_name,
                            hash_password(password, salt),
                            base64.b64encode(salt).decode("ascii"),
                            role,
                            int(time.time()),
                        ),
                    )
                    user_id = int(cursor.lastrowid)
            except sqlite3.IntegrityError:
                self.send_json(409, {"error": "该邮箱已注册"})
                return

            token, _ = create_session(user_id)
            self.send_json(
                201,
                {
                    "user": {
                        "id": user_id,
                        "username": email,
                        "email": email,
                        "displayName": display_name,
                        "role": role,
                        "appUserId": f"account-{user_id}",
                    },
                    "token": token,
                },
            )
            return

        if path == "/api/auth/login":
            try:
                data = self.read_json_body()
            except ValueError as error:
                self.send_json(400, {"error": str(error)})
                return

            email = str(data.get("email") or data.get("username") or "").strip().lower()
            password = str(data.get("password", ""))
            with connect_db() as connection:
                row = connection.execute(
                    """
                    SELECT id, username, display_name, role, password_hash, password_salt
                    FROM users WHERE username = ?
                    """,
                    (email,),
                ).fetchone()

            valid = False
            if row:
                try:
                    salt = base64.b64decode(row[5])
                    valid = hmac.compare_digest(
                        hash_password(password, salt), row[4]
                    )
                except (ValueError, TypeError):
                    valid = False
            if not valid:
                self.send_json(401, {"error": "邮箱或密码错误"})
                return

            token, _ = create_session(int(row[0]))
            self.send_json(
                200,
                {
                    "user": user_payload((row[0], row[1], row[2], row[3])),
                    "token": token,
                },
            )
            return

        if path == "/api/auth/forgot":
            try:
                data = self.read_json_body()
            except ValueError as error:
                self.send_json(400, {"error": str(error)})
                return

            email = str(data.get("email") or "").strip().lower()
            if len(email) > 254 or not EMAIL_PATTERN.fullmatch(email):
                self.send_json(400, {"error": "请输入正确的邮箱地址"})
                return

            message = "如果该邮箱已注册，验证码已发送，10 分钟内有效"
            now = int(time.time())
            with connect_db() as connection:
                connection.execute(
                    "DELETE FROM reset_codes WHERE expires_at <= ?", (now,)
                )
                recent = connection.execute(
                    "SELECT created_at FROM reset_codes WHERE email = ? AND created_at > ?",
                    (email, now - 3600),
                ).fetchall()
                within_cooldown = recent and (
                    now - max(row[0] for row in recent) < RESET_CODE_COOLDOWN_SECONDS
                )
                if len(recent) < RESET_CODE_HOURLY_LIMIT and not within_cooldown:
                    exists = connection.execute(
                        "SELECT id FROM users WHERE username = ?", (email,)
                    ).fetchone()
                    if exists:
                        code = f"{secrets.randbelow(1_000_000):06d}"
                        connection.execute(
                            """
                            INSERT OR REPLACE INTO reset_codes
                                (email, code_hash, expires_at, created_at, attempts)
                            VALUES (?, ?, ?, ?, 0)
                            """,
                            (
                                email,
                                hashlib.sha256(code.encode("utf-8")).hexdigest(),
                                now + RESET_CODE_TTL_SECONDS,
                                now,
                            ),
                        )
                        send_reset_email(email, code)
            self.send_json(200, {"ok": True, "message": message})
            return

        if path == "/api/auth/reset":
            try:
                data = self.read_json_body()
            except ValueError as error:
                self.send_json(400, {"error": str(error)})
                return

            email = str(data.get("email") or "").strip().lower()
            code = str(data.get("code") or "").strip()
            password = str(data.get("password", ""))

            if len(email) > 254 or not EMAIL_PATTERN.fullmatch(email):
                self.send_json(400, {"error": "请输入正确的邮箱地址"})
                return
            if not re.fullmatch(r"\d{4,8}", code):
                self.send_json(400, {"error": "验证码格式无效"})
                return
            if len(password) < 8:
                self.send_json(400, {"error": "新密码至少需要 8 位"})
                return

            now = int(time.time())
            error = ""
            with connect_db() as connection:
                row = connection.execute(
                    "SELECT code_hash, attempts FROM reset_codes WHERE email = ? AND expires_at > ?",
                    (email, now),
                ).fetchone()
                if row is None:
                    error = "验证码无效或已过期，请重新发送"
                elif row[1] >= RESET_CODE_MAX_ATTEMPTS:
                    error = "验证码尝试次数过多，请重新发送"
                elif not hmac.compare_digest(
                    hashlib.sha256(code.encode("utf-8")).hexdigest(), row[0]
                ):
                    connection.execute(
                        "UPDATE reset_codes SET attempts = attempts + 1 WHERE email = ?",
                        (email,),
                    )
                    error = "验证码错误"
                else:
                    user_row = connection.execute(
                        "SELECT id FROM users WHERE username = ?", (email,)
                    ).fetchone()
                    if user_row is None:
                        error = "该邮箱未注册"
                    else:
                        salt = secrets.token_bytes(16)
                        connection.execute(
                            "UPDATE users SET password_hash = ?, password_salt = ? WHERE id = ?",
                            (hash_password(password, salt), base64.b64encode(salt).decode("ascii"), user_row[0]),
                        )
                        connection.execute("DELETE FROM reset_codes WHERE email = ?", (email,))
                        connection.execute(
                            "DELETE FROM sessions WHERE user_id = ?", (user_row[0],)
                        )
            if error:
                self.send_json(400, {"error": error})
            else:
                self.send_json(200, {"ok": True, "message": "密码已重置，请使用新密码登录"})
            return

        if path == "/api/auth/logout":
            token = self.session_token()
            if token:
                with connect_db() as connection:
                    connection.execute(
                        "DELETE FROM sessions WHERE token_hash = ?",
                        (session_hash(token),),
                    )
            self.send_json(
                200,
                {"ok": True},
                {
                    "Set-Cookie": (
                        f"{SESSION_COOKIE}=; Path=/; HttpOnly; SameSite=Lax; Max-Age=0"
                    )
                },
            )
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

        user = self.require_user()
        if user is None:
            return

        try:
            data = self.read_json_body()
        except ValueError as error:
            self.send_json(400, {"error": str(error)})
            return

        # 审批人可信，允许整体覆盖；借用人仅能写入自己的预约/场地记录。
        if user.get("role") == "approver":
            save_state(data)
        else:
            try:
                merged = merge_borrower_state(load_state(), data, user.get("appUserId"))
            except sqlite3.Error as error:
                self.send_json(500, {"error": f"读取数据失败：{error}"})
                return
            data = merged

        try:
            save_state(data)
        except sqlite3.Error as error:
            self.send_json(500, {"error": f"保存数据失败：{error}"})
            return

        self.send_json(200, {"ok": True})

    def log_message(self, message_format: str, *args: object) -> None:
        print(f"{self.address_string()} - {message_format % args}")


def main() -> None:
    init_db()
    migrate_legacy_usernames()
    ensure_super_accounts()
    server = ThreadingHTTPServer((HOST, PORT), Handler)
    if HOST == "0.0.0.0":
        print(f"Gallery & Asset 已启动：本机访问 http://127.0.0.1:{PORT}")
        print(f"局域网访问：http://<本机局域网IP>:{PORT}")
    else:
        print(f"Gallery & Asset 已启动：http://{HOST}:{PORT}")
    if PUBLIC_URL:
        print(f"二维码地址：{PUBLIC_URL}（页面内所有二维码使用该地址）")
        if PUBLIC_URL.startswith("http://"):
            print("提示：局域网地址仅同 WiFi/网线的设备可打开；微信扫一扫会屏蔽内网地址，")
            print("      请用手机自带相机或浏览器 App 扫码（或运行 start_wx.py 走公网隧道）。")
    else:
        _live = current_public_url()
        if _live:
            print(f"二维码地址：{_live}（每次访问实时探测本机局域网 IP，换网络后自动更新）")
            print("提示：微信扫一扫可能屏蔽内网地址；若打不开，请用手机自带相机/浏览器扫码，")
            print("      或运行 start_wx.py 走公网隧道（微信扫一扫任意网络可用）。")
    print(f"数据文件：{safe_display_path(DB_PATH)}")
    print("万能账号（均为邮箱登录）：")
    for account in SUPER_ACCOUNTS:
        role_name = "审批端" if account["role"] == "approver" else "借用人端"
        print(f"  [{role_name}] {account['email']}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n服务已停止")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
