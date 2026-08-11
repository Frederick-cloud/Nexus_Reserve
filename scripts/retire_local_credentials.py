#!/usr/bin/env python3
"""OIDC 切换验收后，在自动备份后退役 Nexus 旧密码哈希和会话。"""

from __future__ import annotations

import argparse
import json
import secrets
import sqlite3
from datetime import datetime, timezone
from pathlib import Path


CONFIRMATION = "RETIRE_NEXUS_LOCAL_CREDENTIALS"


def counts(connection: sqlite3.Connection) -> tuple[int, int]:
    hashes = connection.execute(
        "SELECT COUNT(*) FROM users WHERE password_salt <> 'retired'"
    ).fetchone()[0]
    sessions = connection.execute("SELECT COUNT(*) FROM sessions").fetchone()[0]
    return hashes, sessions


def retire(db_path: Path, backup_dir: Path, *, apply: bool, confirmation: str) -> dict:
    db_path = db_path.resolve()
    if not db_path.is_file():
        raise ValueError("Nexus 数据库不存在")
    with sqlite3.connect(f"file:{db_path}?mode=ro", uri=True) as source:
        if source.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
            raise RuntimeError("源数据库完整性检查失败")
        before = counts(source)
    result = {"mode": "apply" if apply else "dry-run", "hashes": before[0], "sessions": before[1]}
    if not apply or before == (0, 0):
        return result
    if confirmation != CONFIRMATION:
        raise ValueError(f"--apply 必须同时提供 --confirm {CONFIRMATION}")

    backup_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    backup_path = backup_dir / f"{db_path.stem}.pre-credential-retirement-{stamp}.db"
    if backup_path.exists():
        raise RuntimeError("备份目标已存在")
    with sqlite3.connect(db_path) as source, sqlite3.connect(backup_path) as destination:
        source.backup(destination)
    with sqlite3.connect(backup_path) as backup:
        if backup.execute("PRAGMA integrity_check").fetchone()[0] != "ok" or counts(backup) != before:
            backup_path.unlink(missing_ok=True)
            raise RuntimeError("凭据退役前备份校验失败")

    connection = sqlite3.connect(db_path, timeout=10)
    try:
        connection.execute("BEGIN IMMEDIATE")
        for (user_id,) in connection.execute(
            "SELECT id FROM users WHERE password_salt <> 'retired'"
        ).fetchall():
            connection.execute(
                "UPDATE users SET password_hash=?,password_salt='retired' WHERE id=?",
                (f"retired${secrets.token_hex(32)}", user_id),
            )
        connection.execute("DELETE FROM sessions")
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()
    with sqlite3.connect(f"file:{db_path}?mode=ro", uri=True) as verified:
        after = counts(verified)
        if verified.execute("PRAGMA integrity_check").fetchone()[0] != "ok" or after != (0, 0):
            raise RuntimeError("凭据退役后校验失败")
    result.update(backup=str(backup_path), hashes_after=after[0], sessions_after=after[1])
    return result


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--db", required=True, type=Path)
    parser.add_argument("--backup-dir", required=True, type=Path)
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--confirm", default="")
    args = parser.parse_args()
    print(json.dumps(retire(args.db, args.backup_dir, apply=args.apply, confirmation=args.confirm), ensure_ascii=False))


if __name__ == "__main__":
    main()
