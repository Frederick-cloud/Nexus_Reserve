import http.server
import json
import sqlite3
import os
import mimetypes

DB_PATH = r"C:\Users\angel\Desktop\资产管理数据.db"
HTML_PATH = os.path.join(os.path.dirname(__file__), "Gallery资产管理平台-v4-数据库版.html")

def init_db():
    conn = sqlite3.connect(DB_PATH)
    conn.execute("CREATE TABLE IF NOT EXISTS state (id INTEGER PRIMARY KEY, data TEXT)")
    conn.commit()
    conn.close()

def load_state():
    conn = sqlite3.connect(DB_PATH)
    cur = conn.execute("SELECT data FROM state WHERE id = 1")
    row = cur.fetchone()
    conn.close()
    return json.loads(row[0]) if row else None

def save_state(data):
    conn = sqlite3.connect(DB_PATH)
    conn.execute("INSERT OR REPLACE INTO state (id, data) VALUES (1, ?)", (json.dumps(data),))
    conn.commit()
    conn.close()

init_db()

class Handler(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/api/state":
            state = load_state()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Access-Control-Allow-Origin", "*")
            self.end_headers()
            self.wfile.write(json.dumps(state).encode("utf-8"))
        elif self.path == "/":
            if os.path.exists(HTML_PATH):
                self.send_response(200)
                mimetype, _ = mimetypes.guess_type(HTML_PATH)
                self.send_header("Content-Type", mimetype or "text/html; charset=utf-8")
                self.end_headers()
                with open(HTML_PATH, "rb") as f:
                    self.wfile.write(f.read())
            else:
                self.send_response(404)
                self.end_headers()
                self.wfile.write(b"HTML not found")
        else:
            self.send_response(404)
            self.end_headers()

    def do_PUT(self):
        if self.path == "/api/state":
            length = int(self.headers.get("Content-Length", 0))
            body = self.rfile.read(length)
            data = json.loads(body.decode("utf-8"))
            save_state(data)
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Access-Control-Allow-Origin", "*")
            self.end_headers()
            self.wfile.write(b'{"ok":true}')
        else:
            self.send_response(404)
            self.end_headers()

    def do_OPTIONS(self):
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, PUT, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()

if __name__ == "__main__":
    port = 3000
    server = http.server.HTTPServer(("0.0.0.0", port), Handler)
    print(f"Server running on http://localhost:{port}")
    server.serve_forever()
