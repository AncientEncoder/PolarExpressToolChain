"""PolarExpressToolChain 本地服务器：静态页面 + /api/eval + /api/ai（可选：图片→工作流）

运行：python server.py [端口]   （默认 8765）
然后浏览器打开 http://127.0.0.1:8765/
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import urllib.request
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler

ROOT = os.path.dirname(os.path.abspath(__file__))
PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8765


def call_ai(body: dict) -> dict:
    """转发给 OpenAI 兼容的 /chat/completions（base_url + sk- key + model）。
    走服务端发，省得浏览器被 CORS 挡。"""
    base = str(body.get("base") or "").strip().rstrip("/")
    key = str(body.get("key") or "").strip()
    model = str(body.get("model") or "").strip()
    if not base or not model:
        return {"ok": False, "error": "缺少 base_url 或 model"}
    url = base + "/chat/completions"
    req = urllib.request.Request(
        url,
        data=json.dumps({
            "model": model,
            "temperature": 0.1,
            "messages": [
                {"role": "system", "content": body.get("system") or ""},
                {"role": "user", "content": [
                    {"type": "text", "text": body.get("text") or ""},
                    {"type": "image_url", "image_url": {"url": body.get("image") or ""}},
                ]},
            ],
        }, ensure_ascii=False).encode("utf-8"),
        headers={"Content-Type": "application/json", "Authorization": "Bearer " + key},
    )
    try:
        with urllib.request.urlopen(req, timeout=300) as r:
            raw = r.read().decode("utf-8", "ignore")
        j = json.loads(raw)
        msg = j["choices"][0]["message"]["content"]
        if isinstance(msg, list):
            msg = "".join(p.get("text", "") for p in msg if isinstance(p, dict))
        return {"ok": True, "content": msg}
    except Exception as ex:  # noqa: BLE001
        return {"ok": False, "error": "AI 调用失败: " + str(ex)}


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *a, **kw):
        super().__init__(*a, directory=ROOT, **kw)

    def log_message(self, fmt, *args):
        pass

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def do_POST(self):
        path = self.path.split("?")[0]
        if path not in ("/api/eval", "/api/ai"):
            self.send_error(404)
            return
        try:
            n = int(self.headers.get("Content-Length", 0))
            body = json.loads(self.rfile.read(n).decode("utf-8"))
            if path == "/api/ai":
                payload = json.dumps(call_ai(body), ensure_ascii=False).encode("utf-8")
            else:
                # 算子只留在 Python（engine.py + ops/）—— 每次起一个子进程算，改完算子刷新页面就生效
                req = json.dumps({"nodes": body.get("nodes", []), "edges": body.get("edges", [])}, ensure_ascii=False).encode("utf-8")
                p = subprocess.run([sys.executable, os.path.join(ROOT, "engine.py")], input=req, capture_output=True, timeout=15)
                payload = p.stdout.strip() or json.dumps(
                    {"ok": False, "error": "engine.py 没有输出：" + p.stderr.decode("utf-8", "ignore")[:300]},
                    ensure_ascii=False).encode("utf-8")
        except Exception as ex:  # noqa: BLE001
            payload = json.dumps({"ok": False, "error": str(ex)}, ensure_ascii=False).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)


def main():
    srv = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    url = f"http://127.0.0.1:{PORT}/"
    print(f"PolarExpressToolChain: {url}")
    try:
        import webbrowser
        webbrowser.open(url)
    except Exception:  # noqa: BLE001
        pass
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
