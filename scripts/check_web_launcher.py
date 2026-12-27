"""Local-only Web launcher check. No browser, stock API, AI, or account access."""
from pathlib import Path
from queue import Queue
import os
import socket
import subprocess
import sys
import tempfile
import threading
from urllib.parse import urlsplit
from urllib.request import ProxyHandler, build_opener

ROOT = Path(__file__).resolve().parents[1]
MARK = "BROWSER_URL="
PROBE = """import runpy, sys, webbrowser
webbrowser.open = lambda url: print('BROWSER_URL=' + url, flush=True)
runpy.run_path(sys.argv[1], run_name='__main__')
"""


def main():
    command = [sys.executable, "-B", "-X", "utf8", "-c", PROBE, str(ROOT / "start_web.py")]
    with tempfile.TemporaryDirectory(prefix="muyun-web-launch-") as temp:
        env = dict(os.environ, HOME=temp, USERPROFILE=temp, PYTHONPATH=str(ROOT), PYTHONIOENCODING="utf-8")
        with socket.socket() as occupied:
            if sys.platform == "win32":
                occupied.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
            occupied.bind(("127.0.0.1", 0))
            occupied.listen()
            result = subprocess.run(command, cwd=temp, env=dict(env, PORT=str(occupied.getsockname()[1])),
                                    stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding="utf-8", timeout=20)
        assert result.returncode == 1, result.stdout
        assert MARK not in result.stdout, result.stdout
        assert "工作台未启动，未打开浏览器" in result.stdout, result.stdout
        print("占用端口：退出码 1，未打开旧服务。")

        with subprocess.Popen(command, cwd=temp, env=dict(env, PORT="0"),
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding="utf-8") as process:
            ready = Queue()
            lines = []

            def read_url():
                for line in process.stdout:
                    lines.append(line)
                    if line.startswith(MARK):
                        ready.put(line[len(MARK):].strip())
                        return
                ready.put("")

            threading.Thread(target=read_url, daemon=True).start()
            try:
                url = ready.get(timeout=20)
                assert url, "".join(lines)
                address = urlsplit(url)
                assert address.scheme == "http" and address.hostname == "127.0.0.1" and address.port
                fetch = build_opener(ProxyHandler({}))
                with fetch.open(url, timeout=5) as page:
                    assert page.status == 200
                    html = page.read().decode("utf-8")
                    assert "先点候选股代码，再决定是否开始深度分析" in html
                    assert "/static/workbench.css" in html
                with fetch.open(url + "/static/workbench.css", timeout=5) as style:
                    assert style.status == 200 and b".muyun-workbench" in style.read()
                print("空闲端口：当前工作台与新样式均为 HTTP 200。")
            finally:
                process.terminate()
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait(timeout=5)


if __name__ == "__main__":
    main()
