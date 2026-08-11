from __future__ import annotations

import http.client
import importlib.util
import json
import os
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path

from cryptography.fernet import Fernet


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("NEXUS_SESSION_ENCRYPTION_KEY", Fernet.generate_key().decode())
os.environ.setdefault("NEXUS_OIDC_CLIENT_SECRET", "test-only-client-secret")
spec = importlib.util.spec_from_file_location("nexus_server_under_test", ROOT / "server.py")
nexus = importlib.util.module_from_spec(spec)
assert spec.loader
spec.loader.exec_module(nexus)


class NexusAuthorizationTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        nexus.DB_PATH = Path(self.temp_dir.name) / "nexus.db"
        nexus.HTML_PATH = Path(self.temp_dir.name) / "index.html"
        nexus.HTML_PATH.write_text(
            '<html>使用统一账号登录<script>var Qi=[{"id":"seed"}],mw=Qi.filter</script></html>',
            "utf-8",
        )
        nexus.oidc_auth.SESSION_ENCRYPTION_KEY = Fernet.generate_key().decode()
        nexus.init_db()
        state = {
            "assets": [{"id": "a1", "name": "New-version asset", "photo": "data:image/png;base64,AA"}],
            "kits": [], "rules": {}, "commentators": [], "galleryServices": [{"id": "g1"}],
            "bookings": [
                {"id": "own", "borrowerId": "account-1", "status": "pending", "targetType": "asset", "targetId": "a1"},
                {"id": "other", "borrowerId": "account-2", "status": "approved", "targetType": "asset", "targetId": "a2"},
            ],
            "reservations": [], "missingReports": [],
            "liabilities": [
                {"id": "l1", "borrowerId": "account-1"},
                {"id": "l2", "borrowerId": "account-2"},
            ],
        }
        with nexus.connect_db() as connection:
            connection.execute("INSERT INTO state(id,data) VALUES(1,?)", (json.dumps(state),))
            for user_id, email, name, role in (
                (1, "user@example.test", "User", "borrower"),
                (2, "other@example.test", "Other", "borrower"),
            ):
                connection.execute(
                    "INSERT INTO users VALUES(?,?,?,?,?,?,?)",
                    (user_id, email, name, "legacy", "legacy", role, 1),
                )
            connection.execute(
                "INSERT INTO identity_links VALUES(?,?,?,?,?,?)",
                (1, "account-1", "sub-user", "user@example.test", "User", 1),
            )
            connection.execute(
                "INSERT INTO identity_links VALUES(?,?,?,?,?,?)",
                (2, "account-2", "sub-other", "other@example.test", "Other", 1),
            )
        self.infos = {}

        def userinfo(access_token):
            value = self.infos.get(access_token)
            if isinstance(value, Exception):
                raise value
            if value is None:
                raise PermissionError("inactive")
            return value

        nexus.oidc_auth.oidc_userinfo = userinfo
        self.server = nexus.ThreadingHTTPServer(("127.0.0.1", 0), nexus.Handler)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)
        self.temp_dir.cleanup()

    def make_session(self, role, *, sub=None, version=1, info_version=None, disabled=False):
        sub = sub or f"sub-{role}"
        access = f"access-{sub}-{time.time_ns()}"
        self.infos[access] = PermissionError("disabled") if disabled else {
            "sub": sub, "email": f"{role}@example.test", "name": role.title(),
            "role": role, "role_version": info_version if info_version is not None else version,
            "systems": ["nexus-reserve"],
        }
        token = f"app-{sub}-{time.time_ns()}"
        with nexus.connect_db() as connection:
            connection.execute(
                "INSERT INTO oidc_sessions VALUES(?,?,?,?,?,?,?)",
                (
                    nexus.oidc_auth.token_hash(token), sub,
                    nexus.oidc_auth._encrypt(access), nexus.oidc_auth._encrypt("id-token"),
                    version, int(time.time()) + 600, int(time.time()),
                ),
            )
        return token

    def request(self, method, path, *, token=None, body=None):
        connection = http.client.HTTPConnection("127.0.0.1", self.server.server_port, timeout=3)
        headers, payload = {}, None
        if token:
            headers["Cookie"] = f"nexus_session={token}"
        if body is not None:
            payload = json.dumps(body).encode()
            headers.update({"Content-Type": "application/json", "Content-Length": str(len(payload))})
        connection.request(method, path, body=payload, headers=headers)
        response = connection.getresponse()
        result = response.status, dict(response.getheaders()), response.read()
        connection.close()
        return result

    def test_unauthenticated_is_rejected_and_root_has_oidc_login(self):
        self.assertEqual(self.request("GET", "/api/state")[0], 401)
        status, _, body = self.request("GET", "/")
        self.assertEqual(status, 200)
        self.assertIn("使用统一账号登录", body.decode())
        self.assertNotIn("user@example.test", body.decode())

    def test_local_login_and_registration_are_disabled(self):
        for path in ("/api/auth/login", "/api/auth/register"):
            self.assertEqual(self.request("POST", path, body={"password": "unused"})[0], 410)

    def test_user_sees_only_own_business_records_and_not_users(self):
        token = self.make_session("user", sub="sub-user")
        status, _, body = self.request("GET", "/api/state", token=token)
        self.assertEqual(status, 200)
        state = json.loads(body)
        self.assertEqual([item["id"] for item in state["bookings"]], ["own"])
        self.assertEqual([item["id"] for item in state["liabilities"]], ["l1"])
        self.assertEqual(self.request("GET", "/api/users", token=token)[0], 403)

    def test_user_cannot_take_over_or_modify_other_booking_or_config(self):
        token = self.make_session("user", sub="sub-user")
        incoming = {
            "bookings": [
                {"id": "other", "borrowerId": "account-1", "status": "cancelled", "targetId": "changed"},
                {"id": "own", "borrowerId": "account-1", "status": "approved", "targetId": "changed"},
            ],
            "reservations": [], "galleryServices": [], "assets": [],
        }
        self.assertEqual(self.request("PUT", "/api/state", token=token, body=incoming)[0], 200)
        state = nexus.load_state()
        other = next(item for item in state["bookings"] if item["id"] == "other")
        self.assertEqual(other["borrowerId"], "account-2")
        self.assertEqual(other["targetId"], "a2")
        own = next(item for item in state["bookings"] if item["id"] == "own")
        self.assertEqual(own["status"], "pending")
        self.assertEqual(own["targetId"], "a1")
        self.assertEqual(state["galleryServices"], [{"id": "g1"}])
        self.assertEqual(state["assets"][0]["name"], "New-version asset")

    def test_pmo_and_super_can_write_new_version_full_state(self):
        for role in ("pmo", "super"):
            token = self.make_session(role)
            state = {
                "marker": role, "assets": [], "kits": [], "bookings": [], "reservations": [],
                "missingReports": [], "liabilities": [], "rules": {}, "commentators": [],
                "galleryServices": [{"id": role}],
            }
            self.assertEqual(self.request("PUT", "/api/state", token=token, body=state)[0], 200)
            self.assertEqual(nexus.load_state()["galleryServices"], [{"id": role}])

    def test_role_version_and_disable_invalidate_old_session(self):
        stale = self.make_session("user", version=1, info_version=2)
        self.assertEqual(self.request("GET", "/api/auth/me", token=stale)[0], 401)
        disabled = self.make_session("user", disabled=True)
        self.assertEqual(self.request("GET", "/api/auth/me", token=disabled)[0], 401)

    def test_history_resolves_original_legacy_principal(self):
        token = self.make_session("user", sub="sub-user")
        status, _, body = self.request("GET", "/api/auth/me", token=token)
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(body)["user"]["appUserId"], "account-1")


if __name__ == "__main__":
    unittest.main()
