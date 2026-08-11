"""Nexus Reserve OIDC Authorization Code + PKCE BFF 会话实现。"""

from __future__ import annotations

import base64
import hashlib
import json
import logging
import os
import secrets
import sqlite3
import time
from contextlib import contextmanager
from http.cookies import SimpleCookie
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, urlencode, urlparse
from urllib.request import Request, urlopen

from cryptography.fernet import Fernet, InvalidToken
from joserfc import jwt
from joserfc.errors import JoseError
from joserfc.jwk import KeySet


LOGGER = logging.getLogger("nexus.auth")
SESSION_COOKIE = "nexus_session"
SESSION_TTL_SECONDS = 15 * 60
TRANSACTION_TTL_SECONDS = 5 * 60
SYSTEM_SLUG = "nexus-reserve"
ALLOWED_ROLES = {"super", "pmo", "user"}

OIDC_ISSUER = os.environ.get("NEXUS_OIDC_ISSUER", "http://127.0.0.1:8000").rstrip("/")
OIDC_CLIENT_ID = os.environ.get("NEXUS_OIDC_CLIENT_ID", "nexus-reserve")
OIDC_CLIENT_SECRET = os.environ.get("NEXUS_OIDC_CLIENT_SECRET", "")
OIDC_REDIRECT_URI = os.environ.get(
    "NEXUS_OIDC_REDIRECT_URI",
    f"http://127.0.0.1:{os.environ.get('ASSET_PORT', '3000')}/api/auth/callback",
)
OIDC_HTTP_TIMEOUT = float(os.environ.get("NEXUS_OIDC_HTTP_TIMEOUT", "5"))
SESSION_ENCRYPTION_KEY = os.environ.get("NEXUS_SESSION_ENCRYPTION_KEY", "")
COOKIE_SECURE = os.environ.get("NEXUS_COOKIE_SECURE", "0").lower() in {
    "1", "true", "yes", "on"
}
_METADATA: dict[str, Any] | None = None


@contextmanager
def connect(db_path: Path):
    connection = sqlite3.connect(db_path, timeout=10)
    connection.execute("PRAGMA foreign_keys=ON")
    try:
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def validate_configuration() -> None:
    if not OIDC_CLIENT_SECRET:
        raise RuntimeError("必须设置 NEXUS_OIDC_CLIENT_SECRET")
    if not SESSION_ENCRYPTION_KEY:
        raise RuntimeError("必须设置 NEXUS_SESSION_ENCRYPTION_KEY")
    try:
        Fernet(SESSION_ENCRYPTION_KEY.encode("ascii"))
    except (ValueError, TypeError) as error:
        raise RuntimeError("NEXUS_SESSION_ENCRYPTION_KEY 必须是有效 Fernet key") from error
    if not OIDC_REDIRECT_URI.startswith(("https://", "http://127.0.0.1", "http://localhost")):
        raise RuntimeError("非本地 OIDC callback 必须使用 HTTPS")
    if COOKIE_SECURE is False and OIDC_REDIRECT_URI.startswith("https://"):
        raise RuntimeError("HTTPS 部署必须设置 NEXUS_COOKIE_SECURE=1")


def init_schema(db_path: Path) -> None:
    with connect(db_path) as connection:
        connection.executescript(
            """
            CREATE TABLE IF NOT EXISTS identity_links (
                legacy_local_user_id INTEGER UNIQUE,
                legacy_principal_key TEXT PRIMARY KEY,
                central_user_id TEXT NOT NULL UNIQUE,
                email TEXT NOT NULL,
                display_name TEXT NOT NULL,
                linked_at INTEGER NOT NULL DEFAULT (unixepoch())
            );
            CREATE TABLE IF NOT EXISTS oidc_sessions (
                token_hash TEXT PRIMARY KEY,
                central_user_id TEXT NOT NULL,
                access_token_encrypted TEXT NOT NULL,
                id_token_encrypted TEXT NOT NULL,
                role_version INTEGER NOT NULL,
                expires_at INTEGER NOT NULL,
                created_at INTEGER NOT NULL
            );
            CREATE INDEX IF NOT EXISTS oidc_sessions_user_idx
                ON oidc_sessions(central_user_id);
            CREATE TABLE IF NOT EXISTS oidc_login_transactions (
                state_hash TEXT PRIMARY KEY,
                verifier_encrypted TEXT NOT NULL,
                nonce TEXT NOT NULL,
                next_url TEXT NOT NULL,
                expires_at INTEGER NOT NULL
            );
            """
        )


def _fernet() -> Fernet:
    return Fernet(SESSION_ENCRYPTION_KEY.encode("ascii"))


def _encrypt(value: str) -> str:
    return _fernet().encrypt(value.encode("utf-8")).decode("ascii")


def _decrypt(value: str) -> str:
    return _fernet().decrypt(value.encode("ascii")).decode("utf-8")


def token_hash(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _cookie_value(header: str) -> str:
    cookie = SimpleCookie()
    try:
        cookie.load(header)
    except Exception:
        return ""
    morsel = cookie.get(SESSION_COOKIE)
    return morsel.value if morsel else ""


def _session_cookie(value: str, max_age: int) -> str:
    parts = [
        f"{SESSION_COOKIE}={value}", "Path=/", "HttpOnly", "SameSite=Lax",
        f"Max-Age={max_age}",
    ]
    if COOKIE_SECURE:
        parts.append("Secure")
    return "; ".join(parts)


def _http_json(url: str, *, method: str = "GET", data: dict | None = None, headers=None):
    body = urlencode(data).encode("utf-8") if data is not None else None
    request_headers = dict(headers or {})
    if data is not None:
        request_headers.setdefault("Content-Type", "application/x-www-form-urlencoded")
    request = Request(url, data=body, method=method, headers=request_headers)
    try:
        with urlopen(request, timeout=OIDC_HTTP_TIMEOUT) as response:
            payload = response.read()
            return json.loads(payload.decode("utf-8")) if payload else {}
    except HTTPError as error:
        raise PermissionError(f"OIDC endpoint rejected request: {error.code}") from error
    except (URLError, TimeoutError, json.JSONDecodeError) as error:
        raise ConnectionError("OIDC endpoint unavailable or invalid") from error


def metadata() -> dict[str, Any]:
    global _METADATA
    if _METADATA is None:
        document = _http_json(f"{OIDC_ISSUER}/o/.well-known/openid-configuration")
        if document.get("issuer", "").rstrip("/") != OIDC_ISSUER:
            raise PermissionError("OIDC issuer mismatch")
        required = {"authorization_endpoint", "token_endpoint", "userinfo_endpoint", "jwks_uri"}
        if not required.issubset(document):
            raise PermissionError("OIDC discovery metadata incomplete")
        _METADATA = document
    return _METADATA


def oidc_userinfo(access_token: str) -> dict[str, Any]:
    info = _http_json(
        metadata()["userinfo_endpoint"],
        headers={"Authorization": f"Bearer {access_token}", "Accept": "application/json"},
    )
    if info.get("role") not in ALLOWED_ROLES or SYSTEM_SLUG not in info.get("systems", []):
        raise PermissionError("账号无 Nexus 访问权限")
    return info


def validate_id_token(id_token: str, expected_nonce: str) -> dict[str, Any]:
    document = metadata()
    token = jwt.decode(
        id_token,
        KeySet.import_key_set(_http_json(document["jwks_uri"])),
        algorithms=["RS256"],
    )
    claims = token.claims
    jwt.JWTClaimsRegistry(
        leeway=30,
        iss={"essential": True, "value": OIDC_ISSUER},
        aud={"essential": True, "value": OIDC_CLIENT_ID},
        exp={"essential": True},
        sub={"essential": True},
    ).validate(claims)
    if not secrets.compare_digest(str(claims.get("nonce", "")), expected_nonce):
        raise PermissionError("OIDC nonce mismatch")
    return dict(claims)


def resolve_identity(db_path: Path, info: dict[str, Any]) -> dict[str, Any]:
    subject = str(info["sub"])
    with connect(db_path) as connection:
        row = connection.execute(
            """SELECT legacy_local_user_id,legacy_principal_key,email,display_name
               FROM identity_links WHERE central_user_id=?""",
            (subject,),
        ).fetchone()
        if row is None:
            legacy_key = f"central-{subject}"
            connection.execute(
                """INSERT INTO identity_links
                   (legacy_local_user_id,legacy_principal_key,central_user_id,email,display_name)
                   VALUES(NULL,?,?,?,?)""",
                (legacy_key, subject, str(info.get("email", "")), str(info.get("name", ""))),
            )
            row = (None, legacy_key, str(info.get("email", "")), str(info.get("name", "")))
    return {
        "id": subject,
        "sub": subject,
        "email": str(info.get("email", row[2])),
        "displayName": str(info.get("name", row[3])),
        "role": str(info["role"]),
        "roleVersion": int(info["role_version"]),
        "appUserId": row[1],
    }


def current_user(handler, db_path: Path) -> dict[str, Any] | None:
    app_token = _cookie_value(handler.headers.get("Cookie", ""))
    if not app_token:
        return None
    with connect(db_path) as connection:
        row = connection.execute(
            """SELECT central_user_id,access_token_encrypted,role_version
               FROM oidc_sessions WHERE token_hash=? AND expires_at>?""",
            (token_hash(app_token), int(time.time())),
        ).fetchone()
    if row is None:
        return None
    try:
        info = oidc_userinfo(_decrypt(row[1]))
        if str(info.get("sub")) != row[0] or int(info.get("role_version", 0)) != row[2]:
            raise PermissionError("会话角色版本失效")
        return resolve_identity(db_path, info)
    except (PermissionError, ConnectionError, InvalidToken, JoseError, KeyError, ValueError):
        with connect(db_path) as connection:
            connection.execute("DELETE FROM oidc_sessions WHERE token_hash=?", (token_hash(app_token),))
        return None


def start_login(handler, db_path: Path) -> None:
    try:
        document = metadata()
    except (PermissionError, ConnectionError):
        handler.send_json(503, {"error": "统一账号中心当前不可用"})
        return
    verifier = secrets.token_urlsafe(48)
    challenge = base64.urlsafe_b64encode(
        hashlib.sha256(verifier.encode("ascii")).digest()
    ).rstrip(b"=").decode("ascii")
    state = secrets.token_urlsafe(32)
    nonce = secrets.token_urlsafe(32)
    next_url = parse_qs(urlparse(handler.path).query).get("next", ["/"])[0]
    if not next_url.startswith("/") or next_url.startswith("//"):
        next_url = "/"
    with connect(db_path) as connection:
        connection.execute("DELETE FROM oidc_login_transactions WHERE expires_at<=?", (int(time.time()),))
        connection.execute(
            """INSERT INTO oidc_login_transactions
               (state_hash,verifier_encrypted,nonce,next_url,expires_at) VALUES(?,?,?,?,?)""",
            (token_hash(state), _encrypt(verifier), nonce, next_url, int(time.time()) + TRANSACTION_TTL_SECONDS),
        )
    handler.send_redirect(
        document["authorization_endpoint"] + "?" + urlencode(
            {
                "response_type": "code", "client_id": OIDC_CLIENT_ID,
                "redirect_uri": OIDC_REDIRECT_URI, "scope": "openid profile email",
                "state": state, "nonce": nonce, "code_challenge": challenge,
                "code_challenge_method": "S256",
            }
        )
    )


def finish_login(handler, db_path: Path) -> None:
    query = parse_qs(urlparse(handler.path).query)
    state, code = query.get("state", [""])[0], query.get("code", [""])[0]
    if not state or not code or query.get("error"):
        handler.send_json(400, {"error": "统一登录未完成"})
        return
    with connect(db_path) as connection:
        row = connection.execute(
            """SELECT verifier_encrypted,nonce,next_url FROM oidc_login_transactions
               WHERE state_hash=? AND expires_at>?""",
            (token_hash(state), int(time.time())),
        ).fetchone()
        connection.execute("DELETE FROM oidc_login_transactions WHERE state_hash=?", (token_hash(state),))
    if row is None:
        handler.send_json(400, {"error": "登录事务无效或已过期"})
        return
    basic = base64.b64encode(f"{OIDC_CLIENT_ID}:{OIDC_CLIENT_SECRET}".encode()).decode()
    try:
        token = _http_json(
            metadata()["token_endpoint"], method="POST",
            data={
                "grant_type": "authorization_code", "code": code,
                "redirect_uri": OIDC_REDIRECT_URI, "code_verifier": _decrypt(row[0]),
            },
            headers={"Authorization": f"Basic {basic}", "Accept": "application/json"},
        )
        claims = validate_id_token(str(token["id_token"]), row[1])
        info = oidc_userinfo(str(token["access_token"]))
        if str(info.get("sub")) != str(claims.get("sub")):
            raise PermissionError("ID Token 与 UserInfo 主体不一致")
        user = resolve_identity(db_path, info)
    except (PermissionError, ConnectionError, InvalidToken, JoseError, KeyError, ValueError) as error:
        LOGGER.warning("OIDC callback validation failed (%s)", type(error).__name__)
        handler.send_json(401, {"error": "统一登录验证失败"})
        return
    app_token = secrets.token_urlsafe(32)
    expires_at = min(int(time.time()) + SESSION_TTL_SECONDS, int(claims["exp"]))
    with connect(db_path) as connection:
        connection.execute(
            """INSERT INTO oidc_sessions
               (token_hash,central_user_id,access_token_encrypted,id_token_encrypted,
                role_version,expires_at,created_at) VALUES(?,?,?,?,?,?,?)""",
            (
                token_hash(app_token), user["sub"], _encrypt(str(token["access_token"])),
                _encrypt(str(token["id_token"])), user["roleVersion"], expires_at, int(time.time()),
            ),
        )
    handler.send_redirect(
        row[2], {"Set-Cookie": _session_cookie(app_token, max(0, expires_at - int(time.time())))}
    )


def logout(handler, db_path: Path) -> None:
    app_token = _cookie_value(handler.headers.get("Cookie", ""))
    id_token = ""
    if app_token:
        with connect(db_path) as connection:
            row = connection.execute(
                "SELECT access_token_encrypted,id_token_encrypted FROM oidc_sessions WHERE token_hash=?",
                (token_hash(app_token),),
            ).fetchone()
            connection.execute("DELETE FROM oidc_sessions WHERE token_hash=?", (token_hash(app_token),))
        if row:
            try:
                access_token, id_token = _decrypt(row[0]), _decrypt(row[1])
                basic = base64.b64encode(f"{OIDC_CLIENT_ID}:{OIDC_CLIENT_SECRET}".encode()).decode()
                _http_json(
                    f"{OIDC_ISSUER}/o/revoke_token/", method="POST",
                    data={"token": access_token, "token_type_hint": "access_token"},
                    headers={"Authorization": f"Basic {basic}"},
                )
            except (PermissionError, ConnectionError, InvalidToken):
                pass
    logout_url = f"{OIDC_ISSUER}/o/logout/"
    if id_token:
        logout_url += "?" + urlencode(
            {
                "id_token_hint": id_token,
                "post_logout_redirect_uri": OIDC_REDIRECT_URI.rsplit("/api/auth/callback", 1)[0] + "/",
            }
        )
    handler.send_json(
        200, {"ok": True, "logoutUrl": logout_url},
        {"Set-Cookie": _session_cookie("", 0)},
    )
