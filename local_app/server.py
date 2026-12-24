# -*- coding: utf-8 -*-
"""CS：GO2玩家系统 · 本机运行版启动器

双击 start.bat（或桌面快捷方式）即可：
  1. 自动启动 Django 后端（只监听 127.0.0.1，端口自动挑选空闲的 8000 起）；
  2. 把已构建的 H5（uniapp/dist）、媒体素材（frontend/public/media）与 /api 统一挂到
     http://127.0.0.1:8686/ ，全程同源访问，不依赖任何云端服务器；
  3. 自动打开浏览器。关闭本窗口（或按 Ctrl+C）即同时结束后端进程。

只用 Python 标准库 + 后端自带虚拟环境，不需要 Node、不需要联网。
"""

import argparse
import atexit
import http.client
import mimetypes
import os
import socket
import subprocess
import sys
import threading
import time
import urllib.parse
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
BACKEND = ROOT / "backend"
VENV_PY = BACKEND / ".venv" / "Scripts" / "python.exe"
H5_DIR = ROOT / "uniapp" / "dist"
MEDIA_DIR = ROOT / "frontend" / "public" / "media"
LOG_FILE = HERE / "backend.log"

mimetypes.add_type("image/webp", ".webp")
mimetypes.add_type("image/svg+xml", ".svg")
mimetypes.add_type("application/javascript", ".js")
mimetypes.add_type("text/css", ".css")
mimetypes.add_type("application/json", ".json")
mimetypes.add_type("font/woff2", ".woff2")

BACKEND_PORT = 8000
BACKEND_PROC = None

class QuietHTTPServer(ThreadingHTTPServer):
    """浏览器提前断开连接（刷新/切页/预取取消）时不要打印堆栈噪音。"""

    daemon_threads = True
    allow_reuse_address = True

    def handle_error(self, request, client_address):
        exc = sys.exc_info()[1]
        if isinstance(exc, (ConnectionResetError, ConnectionAbortedError, BrokenPipeError)):
            return
        super().handle_error(request, client_address)


HOP_HEADERS = {
    "host", "connection", "accept-encoding", "proxy-connection", "keep-alive",
    "transfer-encoding", "upgrade", "te", "trailer", "content-length",
}


def out(text=""):
    """兼容 GBK 控制台的输出。"""
    try:
        print(text, flush=True)
    except UnicodeEncodeError:
        print(text.encode("gbk", "replace").decode("gbk"), flush=True)


def pick_free_port(preferred, span=40):
    for port in range(preferred, preferred + span):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            try:
                sock.bind(("127.0.0.1", port))
                return port
            except OSError:
                continue
    raise RuntimeError("没有可用端口")


def resolve_python():
    if VENV_PY.exists():
        return str(VENV_PY)
    return sys.executable


def ensure_database(py):
    """首次运行时自动建库并灌入种子数据（已有 db.sqlite3 则直接跳过）。"""
    db_file = BACKEND / "db.sqlite3"
    if db_file.exists() and db_file.stat().st_size > 0:
        return True
    out("[准备] 首次运行，正在初始化本机数据库（migrate + seed_data）...")
    env = dict(os.environ)
    env["PYTHONIOENCODING"] = "utf-8"
    commands = [
        [py, "manage.py", "migrate", "--noinput"],
        [py, "manage.py", "seed_data"],
    ]
    for cmd in commands:
        res = subprocess.run(cmd, cwd=str(BACKEND), env=env)
        if res.returncode != 0:
            out("[错误] 初始化失败：%s" % " ".join(cmd[1:]))
            return False
    return True


def start_backend(py):
    global BACKEND_PORT
    BACKEND_PORT = pick_free_port(8000)
    env = dict(os.environ)
    env["PYTHONUNBUFFERED"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    env.setdefault("DJANGO_DEBUG", "1")
    log = open(str(LOG_FILE), "w", encoding="utf-8", errors="replace")
    proc = subprocess.Popen(
        [py, "manage.py", "runserver", "127.0.0.1:%d" % BACKEND_PORT, "--noreload"],
        cwd=str(BACKEND),
        env=env,
        stdout=log,
        stderr=subprocess.STDOUT,
    )
    # 等待端口就绪（最多 40 秒）
    deadline = time.time() + 40
    while time.time() < deadline:
        if proc.poll() is not None:
            return proc, log, "后端进程提前退出（退出码 %s）" % proc.returncode
        try:
            with socket.create_connection(("127.0.0.1", BACKEND_PORT), timeout=0.6):
                return proc, log, ""
        except OSError:
            time.sleep(0.3)
    return proc, log, "等待后端启动超时"


def tail_log(lines=12):
    try:
        with open(str(LOG_FILE), "r", encoding="utf-8", errors="replace") as fh:
            rows = fh.read().strip().splitlines()
        return "\n".join(rows[-lines:])
    except OSError:
        return ""


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server_version = "CSLocal/1.0"

    def log_message(self, fmt, *args):
        # 保持控制台干净：只在控制台显示启动提示
        return

    # ---------- 代理到本机 Django ----------
    def proxy(self, method):
        length = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(length) if length else None
        headers = {}
        for key, value in self.headers.items():
            if key.lower() in HOP_HEADERS:
                continue
            headers[key] = value
        headers["Host"] = "127.0.0.1:%d" % BACKEND_PORT
        conn = http.client.HTTPConnection("127.0.0.1", BACKEND_PORT, timeout=120)
        try:
            conn.request(method, self.path, body=body, headers=headers)
            resp = conn.getresponse()
            data = resp.read()
            self.send_response(resp.status)
            for key, value in resp.getheaders():
                if key.lower() in ("transfer-encoding", "connection", "content-encoding", "content-length"):
                    continue
                self.send_header(key, value)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            if method != "HEAD":
                self.wfile.write(data)
        except Exception as exc:  # noqa: BLE001
            payload = ('{"code":50200,"message":"本机后端暂时不可用：%s","data":{}}' % str(exc).replace('"', "'")).encode("utf-8")
            self.send_response(502)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            if method != "HEAD":
                self.wfile.write(payload)
        finally:
            try:
                conn.close()
            except Exception:
                pass

    # ---------- 静态文件 ----------
    def safe_target(self, base, rel):
        base_resolved = base.resolve()
        target = (base_resolved / rel).resolve()
        try:
            target.relative_to(base_resolved)
        except ValueError:
            return None
        return target if target.is_file() else None

    def send_local_file(self, target, immutable=False):
        try:
            data = target.read_bytes()
        except OSError:
            self.send_error(404, "Not Found")
            return
        ctype = mimetypes.guess_type(str(target))[0] or "application/octet-stream"
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "public, max-age=31536000, immutable" if immutable else "no-cache")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(data)

    def handle_any(self, method):
        parsed = urllib.parse.urlsplit(self.path)
        raw_path = urllib.parse.unquote(parsed.path)

        if raw_path == "/api" or raw_path.startswith("/api/"):
            return self.proxy(method)

        if raw_path.startswith("/media/"):
            rel = raw_path[len("/media/"):]
            target = self.safe_target(MEDIA_DIR, rel) if rel else None
            if target:
                return self.send_local_file(target, immutable=False)
            self.send_error(404, "Media Not Found")
            return

        if raw_path.startswith("/assets/"):
            target = self.safe_target(H5_DIR, raw_path.lstrip("/"))
            if target:
                return self.send_local_file(target, immutable=True)
            self.send_error(404, "Asset Not Found")
            return

        if raw_path == "/favicon.ico":
            # 浏览器会自动请求，H5 没有打包 ico，直接 204 避免控制台出现无意义的 404
            self.send_response(204)
            self.send_header("Content-Length", "0")
            self.end_headers()
            return

        rel = raw_path.lstrip("/")
        if rel:
            target = self.safe_target(H5_DIR, rel)
            if target:
                return self.send_local_file(target, immutable=False)

        # 没有扩展名的路径一律回退到 H5 入口（Hash 路由本身只请求 /）
        last = rel.rsplit("/", 1)[-1]
        if raw_path in ("", "/") or "." not in last:
            index = H5_DIR / "index.html"
            if index.is_file():
                return self.send_local_file(index, immutable=False)
            self.send_error(503, "H5 build missing: uniapp/dist/index.html")
            return

        self.send_error(404, "Not Found")

    def do_GET(self):
        self.handle_any("GET")

    def do_HEAD(self):
        self.handle_any("HEAD")

    def do_POST(self):
        self.handle_any("POST")

    def do_PUT(self):
        self.handle_any("PUT")

    def do_PATCH(self):
        self.handle_any("PATCH")

    def do_DELETE(self):
        self.handle_any("DELETE")

    def do_OPTIONS(self):
        self.handle_any("OPTIONS")


def cleanup():
    global BACKEND_PROC
    proc = BACKEND_PROC
    if proc is not None and proc.poll() is None:
        try:
            proc.terminate()
            proc.wait(timeout=6)
        except Exception:
            try:
                proc.kill()
            except Exception:
                pass
    BACKEND_PROC = None


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--no-browser", action="store_true", help="不自动打开浏览器")
    parser.add_argument("--port", type=int, default=8686, help="本机访问端口，默认 8686")
    args = parser.parse_args()

    atexit.register(cleanup)

    out("=" * 46)
    out("  CS：GO2玩家系统 · 本机运行版")
    out("=" * 46)

    if not (H5_DIR / "index.html").is_file():
        out("[错误] 找不到 H5 构建产物：%s" % (H5_DIR / "index.html"))
        out("       请先在 uniapp 目录执行 npm run build:h5 后再启动本机版。")
        return 2
    if not MEDIA_DIR.is_dir():
        out("[错误] 找不到媒体素材目录：%s" % MEDIA_DIR)
        return 2

    py = resolve_python()
    out("[1/3] 检查本机数据库 ...")
    if not ensure_database(py):
        return 3

    out("[2/3] 启动本地后端（只监听 127.0.0.1）...")
    global BACKEND_PROC
    proc, log_handle, err = start_backend(py)
    BACKEND_PROC = proc
    if err:
        out("[错误] %s" % err)
        detail = tail_log()
        if detail:
            out("---- backend.log 末尾 ----")
            out(detail)
        cleanup()
        return 4

    out("[3/3] 挂载页面与媒体，启动本地访问服务 ...")
    web_port = pick_free_port(args.port, 30)
    httpd = None
    last_error = None
    for _ in range(10):
        try:
            httpd = QuietHTTPServer(("127.0.0.1", web_port), Handler)
            break
        except OSError as exc:
            last_error = exc
            web_port = pick_free_port(web_port + 1, 10)
    if httpd is None:
        out("[错误] 无法监听本地端口：%s" % last_error)
        cleanup()
        return 5

    url = "http://127.0.0.1:%d/" % web_port
    out("")
    out("  打开地址： %s" % url)
    out("  后端端口： 127.0.0.1:%d（仅本机可访问）" % BACKEND_PORT)
    out("  数据文件： %s" % (BACKEND / "db.sqlite3"))
    out("  后端日志： %s" % LOG_FILE)
    out("")
    out("  看到本行后保持这个窗口开着即可；关闭窗口或按 Ctrl+C 会同时停止后端。")
    out("=" * 46)

    def watch_backend():
        time.sleep(1.0)
        while True:
            if BACKEND_PROC is not None and BACKEND_PROC.poll() is not None:
                out("")
                out("[提示] 本地后端已退出，页面将无法读取接口。backend.log 末尾：")
                out(tail_log(8))
                try:
                    httpd.shutdown()
                except Exception:
                    break
                return
            time.sleep(1.5)

    threading.Thread(target=watch_backend, daemon=True).start()

    if not args.no_browser:
        threading.Timer(0.8, lambda: webbrowser.open(url)).start()

    try:
        httpd.serve_forever(poll_interval=0.4)
    except KeyboardInterrupt:
        pass
    finally:
        try:
            httpd.server_close()
        except Exception:
            pass
        cleanup()
        try:
            log_handle.close()
        except Exception:
            pass
        out("已停止，感谢使用。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
