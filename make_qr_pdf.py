"""生成设备二维码汇总 PDF：套件整套一个码、独立资产各一个码，二维码下方带名称。

用法：python make_qr_pdf.py
默认读取 data/asset_management.db，地址前缀与 server.py 保持一致
（优先 ASSET_PUBLIC_URL，其次 http://<主机名>.local:<端口>）。
"""

import io
import json
import os
import socket
import sqlite3
from datetime import date
from pathlib import Path
from urllib.parse import quote

import qrcode
from fpdf import FPDF

ROOT = Path(__file__).resolve().parent
DB = Path(os.environ.get("ASSET_DB_PATH", ROOT / "data" / "asset_management.db"))
PORT = int(os.environ.get("ASSET_PORT", "3000"))
PUBLIC_URL = os.environ.get("ASSET_PUBLIC_URL", "").strip().rstrip("/")
OUT_PDF = ROOT / "docs" / "设备二维码汇总.pdf"
FONT_PATH = r"C:\Windows\Fonts\simhei.ttf"

CELL_W = 60.0
QR_MM = 42.0
ROW_H = 64.0
COLS = 3
PAGE_W, PAGE_H = 210.0, 297.0
MARGIN = 12.0


def base_url() -> str:
    if PUBLIC_URL:
        return PUBLIC_URL
    name = socket.gethostname().split(".")[0].strip().lower()
    return f"http://{name}.local:{PORT}"


def load_items():
    with sqlite3.connect(DB, timeout=10) as conn:
        row = conn.execute("SELECT data FROM state WHERE id = 1").fetchone()
    state = json.loads(row[0]) if row else {}
    kits = state.get("kits") or []
    assets = state.get("assets") or []
    items = []
    for k in kits:
        if k.get("code"):
            items.append({"code": k["code"], "name": k.get("name", ""), "kind": "套件"})
    for a in assets:
        if a.get("code") and not a.get("kitId"):
            items.append({"code": a["code"], "name": a.get("name", ""), "kind": "独立资产"})
    return items


def qr_png(data: str) -> io.BytesIO:
    qr = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_M, border=2)
    qr.add_data(data)
    qr.make()
    img = qr.make_image(fill_color="black", back_color="white")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    buf.seek(0)
    return buf


class Pdf(FPDF):
    def footer(self):
        self.set_y(-10)
        self.set_font("Helvetica", size=8)
        self.set_text_color(160, 160, 160)
        self.cell(0, 6, f"{self.page_no()}/{{nb}}", align="C")


def main() -> None:
    items = load_items()
    if not items:
        print("数据库里没有可生成二维码的套件/资产")
        return
    base = base_url()

    pdf = Pdf(format="A4")
    pdf.alias_nb_pages()
    pdf.set_margins(MARGIN, MARGIN, MARGIN)
    pdf.set_auto_page_break(False)
    pdf.add_font("zh", "", FONT_PATH)

    pdf.add_page()
    pdf.set_font("zh", size=16)
    pdf.cell(0, 10, "设备二维码汇总", align="C", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("zh", size=9)
    pdf.cell(0, 5, f"共 {len(items)} 个二维码（套件整套一个 · 独立资产各一个） · 生成日期 {date.today()}", align="C", new_x="LMARGIN", new_y="NEXT")
    pdf.cell(0, 5, f"二维码地址前缀：{base}（手机需与服务器在同一局域网，且能解析该地址）", align="C", new_x="LMARGIN", new_y="NEXT")
    pdf.cell(0, 5, "裁剪后请一码一贴；用手机相机或浏览器扫码（微信扫一扫可能屏蔽内网地址）", align="C", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(4)

    x0 = (PAGE_W - COLS * CELL_W) / 2
    y_top = pdf.get_y()
    y = y_top
    for idx, item in enumerate(items):
        col = idx % COLS
        if col == 0 and idx > 0:
            y += ROW_H
        if y + ROW_H > PAGE_H - MARGIN:
            pdf.add_page()
            y = MARGIN
        x = x0 + col * CELL_W
        url = f"{base}/?code={quote(item['code'])}"
        pdf.image(qr_png(url), x + (CELL_W - QR_MM) / 2, y, w=QR_MM)
        pdf.set_xy(x, y + QR_MM + 1.5)
        pdf.set_font("zh", size=9)
        pdf.set_text_color(15, 23, 42)
        name = item["name"] or item["code"]
        pdf.cell(CELL_W, 4.5, name[:16], align="C")
        pdf.set_xy(x, y + QR_MM + 6)
        pdf.set_font("zh", size=7)
        pdf.set_text_color(100, 116, 139)
        pdf.cell(CELL_W, 3.5, f"{item['kind']} · {item['code']}", align="C")

    OUT_PDF.parent.mkdir(parents=True, exist_ok=True)
    pdf.output(OUT_PDF)
    print(f"已生成 {OUT_PDF}（{len(items)} 个二维码，地址前缀 {base}）")


if __name__ == "__main__":
    main()
