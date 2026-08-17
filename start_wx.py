"""启动本地服务 + 公网隧道，让微信扫一扫在任何网络都能打开本系统。

原理：微信内置浏览器会拦截局域网 IP（192.168.x.x 等），必须通过公网
HTTPS 地址访问。本脚本自动建立 Cloudflare 免费隧道（无需注册账号），
把本机 3000 端口映射为一个 https://xxx.trycloudflare.com 地址，并让
所有设备二维码自动使用该地址。

用法：
    python start_wx.py

说明：
- 隧道地址每次启动都会变化，页面上的二维码内容也随之更新；
- 若只需局域网访问（地址固定、二维码永久有效），直接运行
  python server.py 即可，无需本脚本。

前提：本机可以访问互联网。脚本会自动下载 cloudflared.exe（约 40MB，
仅首次）。如果你已有自己的公网方案（frp / ngrok / 域名部署），可跳过
隧道，直接：set ASSET_PUBLIC_URL=https://你的地址 && python server.py
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
import threading
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PORT = int(os.environ.get("ASSET_PORT", "3000"))
LOCAL_URL = f"http://127.0.0.1:{PORT}"
CF_EXE = ROOT / "cloudflared.exe"
CF_DOWNLOAD_URL = (
    "https://github.com/cloudflare/cloudflared/releases/latest/download/"
    "cloudflared-windows-amd64.exe"
)
TUNNEL_URL_PATTERN = re.compile(r"https://[a-zA-Z0-9-]+\.trycloudflare\.com")
CREATE_NO_WINDOW = 0x08000000 if os.name == "nt" else 0


def log(message: str) -> None:
    try:
        print(message, flush=True)
    except UnicodeEncodeError:
        print(message.encode("ascii", "replace").decode("ascii"), flush=True)


def find_cloudflared() -> str | None:
    if CF_EXE.exists():
        return str(CF_EXE)
    found = shutil.which("cloudflared")
    if found:
        return found
    return None


def download_cloudflared() -> str | None:
    log("首次运行，正在下载 cloudflared（约 40MB，来自 GitHub）...")
    tmp = CF_EXE.with_suffix(".download")
    try:
        with urllib.request.urlopen(CF_DOWNLOAD_URL, timeout=600) as response:
            total = int(response.headers.get("Content-Length", "0"))
            done = 0
            with open(tmp, "wb") as handle:
                while True:
                    chunk = response.read(256 * 1024)
                    if not chunk:
                        break
                    handle.write(chunk)
                    done += len(chunk)
                    if total:
                        percent = done * 100 // total
                        print(f"\r下载进度：{percent}%（{done // 1048576}MB）", end="", flush=True)
        print()
        tmp.replace(CF_EXE)
        log("cloudflared 下载完成。")
        return str(CF_EXE)
    except Exception as error:  # noqa: BLE001
        log(f"cloudflared 下载失败：{error}")
        if tmp.exists():
            tmp.unlink()
        return None


def start_tunnel(exe: str) -> tuple[subprocess.Popen, str | None]:
    log("正在建立公网隧道（Cloudflare 免费快速隧道）...")
    process = subprocess.Popen(
        [exe, "tunnel", "--url", LOCAL_URL, "--no-autoupdate"],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
        creationflags=CREATE_NO_WINDOW,
    )
    url_holder: dict[str, str | None] = {"url": None}

    def pump() -> None:
        assert process.stdout is not None
        for line in process.stdout:
            if url_holder["url"] is None:
                match = TUNNEL_URL_PATTERN.search(line)
                if match:
                    url_holder["url"] = match.group(0)
                    continue
            stripped = line.strip()
            if stripped and not stripped.startswith(("INF", "WRN")):
                log(f"[隧道] {stripped}")

    threading.Thread(target=pump, daemon=True).start()
    deadline = time.time() + 90
    while time.time() < deadline:
        if url_holder["url"]:
            return process, url_holder["url"]
        if process.poll() is not None:
            break
        time.sleep(0.3)
    return process, None


def start_ssh_tunnel() -> tuple[subprocess.Popen, str | None] | None:
    """备选方案：系统自带 ssh + localhost.run 免费隧道。"""
    if not shutil.which("ssh"):
        return None
    log("尝试备选隧道（ssh localhost.run）...")
    process = subprocess.Popen(
        [
            "ssh",
            "-o", "StrictHostKeyChecking=no",
            "-o", "ServerAliveInterval=30",
            "-R", f"80:localhost:{PORT}",
            "nokey@localhost.run",
        ],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
        creationflags=CREATE_NO_WINDOW,
    )
    url_holder: dict[str, str | None] = {"url": None}

    def pump() -> None:
        assert process.stdout is not None
        for line in process.stdout:
            if url_holder["url"] is None:
                for match in re.finditer(r"https://[a-zA-Z0-9.-]+", line):
                    candidate = match.group(0)
                    if "localhost.run" not in candidate:
                        url_holder["url"] = candidate
                        break
                continue
            stripped = line.strip()
            if stripped:
                log(f"[隧道] {stripped}")

    threading.Thread(target=pump, daemon=True).start()
    deadline = time.time() + 60
    while time.time() < deadline:
        if url_holder["url"]:
            return process, url_holder["url"]
        if process.poll() is not None:
            break
        time.sleep(0.3)
    return process, None


def start_server(public_url: str) -> subprocess.Popen:
    env = dict(os.environ)
    env.setdefault("ASSET_HOST", "0.0.0.0")
    env["ASSET_PORT"] = str(PORT)
    env["ASSET_PUBLIC_URL"] = public_url
    log(f"正在启动本系统（监听 {env['ASSET_HOST']}:{PORT}，公网地址注入中）...")
    return subprocess.Popen([sys.executable, str(ROOT / "server.py")], env=env)


def lan_ip() -> str:
    """获取本机局域网 IPv4 地址（通过 UDP 出向探测，不实际发包）。"""
    import socket

    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.connect(("223.5.5.5", 53))
            return sock.getsockname()[0]
    except OSError:
        return ""


def main() -> None:
    try:
        (ROOT / "public_url.txt").unlink()
    except OSError:
        pass
    manual_url = os.environ.get("ASSET_PUBLIC_URL", "").strip().rstrip("/")
    if manual_url:
        log(f"检测到已配置 ASSET_PUBLIC_URL={manual_url}，跳过隧道直接启动服务。")
        server = start_server(manual_url)
        try:
            (ROOT / "public_url.txt").write_text(manual_url + "\n", encoding="utf-8")
        except OSError:
            pass
        log("")
        log(f"  本机/局域网访问：{LOCAL_URL}")
        log(f"  微信扫一扫访问：{manual_url}")
        try:
            server.wait()
        except KeyboardInterrupt:
            server.terminate()
        return

    log("=" * 62)
    log("微信「扫一扫」无法打开局域网 IP（微信安全拦截），")
    log("本脚本将为本系统建立一个公网 HTTPS 地址，任何网络都能打开。")
    log("=" * 62)

    exe = find_cloudflared()
    if exe is None:
        exe = download_cloudflared()

    tunnel: subprocess.Popen | None = None
    public_url: str | None = None
    if exe:
        tunnel, public_url = start_tunnel(exe)
    if public_url is None:
        if tunnel is not None:
            tunnel.terminate()
            tunnel = None
        fallback = start_ssh_tunnel()
        if fallback is not None:
            tunnel, public_url = fallback

    if public_url is None:
        if tunnel is not None:
            tunnel.terminate()
        log("")
        log("未能建立公网隧道。请检查本机是否能访问互联网，或手动处理：")
        log("  1) 把 cloudflared.exe 放到本目录后重新运行本脚本；")
        log("  2) 仅局域网使用时直接运行 python server.py（地址固定）；")
        log("  3) 或使用任意内网穿透（frp / ngrok / 花生壳 / cpolar），")
        log("     拿到公网地址后执行：")
        log('     set ASSET_PUBLIC_URL=https://你的公网地址 && python server.py')
        sys.exit(1)

    server = start_server(public_url)
    time.sleep(1.5)
    if server.poll() is not None:
        log("服务启动失败，请单独运行 python server.py 查看报错。")
        if tunnel is not None:
            tunnel.terminate()
        sys.exit(1)

    log("")
    log("=" * 62)
    log("启动成功！")
    log(f"  电脑本机访问：{LOCAL_URL}")
    if os.environ.get("ASSET_HOST", "0.0.0.0") != "127.0.0.1":
        lip = lan_ip()
        if lip:
            log(f"  同局域网设备访问：http://{lip}:{PORT}（连同一 WiFi/网线的电脑、手机浏览器）")
    log(f"  微信扫码访问：{public_url}")
    log("")
    log("请用微信扫描页面上的设备二维码（内容已是公网地址），")
    log("手机无论连 WiFi 还是 4G/5G 都能打开。")
    log("保持本窗口开着：关闭窗口即停止服务和隧道（公网地址随之失效）。")
    log("=" * 62)
    try:
        (ROOT / "public_url.txt").write_text(public_url + "\n", encoding="utf-8")
    except OSError:
        pass

    try:
        while True:
            if server.poll() is not None:
                log("服务已退出。")
                break
            if tunnel is not None and tunnel.poll() is not None:
                log("隧道已断开（可能网络中断），公网地址失效。请重试。")
                server.terminate()
                break
            time.sleep(1)
    except KeyboardInterrupt:
        log("\n正在停止...")
    finally:
        server.terminate()
        if tunnel is not None:
            tunnel.terminate()
        try:
            server.wait(timeout=5)
        except subprocess.TimeoutExpired:
            server.kill()


if __name__ == "__main__":
    main()
