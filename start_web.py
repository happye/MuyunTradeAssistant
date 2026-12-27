#!/usr/bin/env python3
"""暮云思辨 web UI 入口（Phase 1）

启动 flask + 自动开浏览器。和 start.py(REPL)/start_tui.py(TUI) 共存。
"""
import os
import sys
import threading
import webbrowser

os.chdir(os.path.dirname(os.path.abspath(__file__)))

# 金融 API 直连（与 start.py 一致）
for _k in ["HTTP_PROXY", "HTTPS_PROXY", "http_proxy", "https_proxy", "ALL_PROXY", "all_proxy"]:
    os.environ.pop(_k, None)
os.environ["NO_PROXY"] = "*"
os.environ["no_proxy"] = "*"

from src.data.source_check import fix_curl_ssl_paths
fix_curl_ssl_paths()

if sys.platform == "win32":
    os.environ.setdefault("PYTHONUTF8", "1")
    os.environ.setdefault("PYTHONIOENCODING", "utf-8")

from src.web.app import app

from werkzeug.serving import make_server


def main():
    port = int(os.environ.get("PORT", 5000))
    app.debug = True
    try:
        server = make_server("127.0.0.1", port, app, threaded=True)
    except SystemExit as exc:
        if exc.code == 1:
            print("工作台未启动，未打开浏览器。若提示端口被占用，请先关闭旧工作台再运行。", file=sys.stderr)
        raise
    url = f"http://127.0.0.1:{server.server_port}"
    print(f"暮云工作台：{url}", flush=True)
    threading.Thread(target=webbrowser.open, args=(url,), daemon=True).start()
    server.serve_forever()


if __name__ == "__main__":
    main()
