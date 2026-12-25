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

TEMPLATE = '#!/usr/bin/env python3\n# -*- coding: utf-8 -*-\n"""PolarExpressToolChain 自动导出的参考模型 (RM)\n\n用法:\n    python rm.py                # 用图里各 input 节点自己的值算\n    python rm.py < values.json  # {"in1": "100", ...} 覆盖 input 的值\n    import rm; rm.run({"in1": "100"})\n"""\nimport sys, json\n\nGRAPH = json.loads(__GRAPH__)\n\n_OPS_SRC = __OPS__\n\n\ndef _load_ops():\n    import types\n    pkg = types.ModuleType("ops")\n    pkg.__path__ = []\n    sys.modules["ops"] = pkg\n    for nm, src in _OPS_SRC.items():\n        m = types.ModuleType("ops." + nm)\n        exec(compile(src, "<ops/%s.py>" % nm, "exec"), m.__dict__)\n        sys.modules["ops." + nm] = m\n        setattr(pkg, nm, m)\n    mods = {}\n    for nm in _OPS_SRC:\n        if nm == "_util":\n            continue\n        m = sys.modules["ops." + nm]\n        mods[getattr(m, "NAME", nm)] = m\n    return mods\n\n\nOPS = _load_ops()\n_util = sys.modules["ops._util"]\nmask = _util.mask\nmod = _util.mod\nto_signed = _util.to_signed\nparse_value = _util.parse_value\nparse_operand = _util.parse_operand\nfmt = _util.fmt\n\n\nclass Ctx:\n    def __init__(self, res, incoming):\n        self._res = res\n        self._incoming = incoming\n\n    def inp(self, port):\n        src = self._incoming.get(port)\n        if src is None:\n            return None\n        r = self._res.get(src)\n        if not r or r.get("error"):\n            return None\n        return r\n\n    def val(self, rec):\n        return to_signed(rec["raw"], rec["w"]) if rec["signed"] else rec["raw"]\n\n    parse_value = staticmethod(parse_value)\n    parse_operand = staticmethod(parse_operand)\n    mod = staticmethod(mod)\n    to_signed = staticmethod(to_signed)\n    mask = staticmethod(mask)\n\n\ndef eval_graph(nodes, edges):\n    incoming = {n["id"]: {} for n in nodes}\n    for e in edges:\n        if e.get("to") in incoming:\n            incoming[e["to"]][e.get("toPort", "in")] = e.get("from")\n    indeg = {n["id"]: 0 for n in nodes}\n    for e in edges:\n        indeg[e.get("to")] = indeg.get(e.get("to"), 0) + 1\n    q = [n["id"] for n in nodes if indeg[n["id"]] == 0]\n    order = []\n    while q:\n        i = q.pop(0)\n        order.append(i)\n        for e in edges:\n            if e.get("from") == i:\n                t = e.get("to")\n                indeg[t] -= 1\n                if indeg[t] == 0:\n                    q.append(t)\n    res = {}\n    byid = {n["id"]: n for n in nodes}\n    for i in order:\n        n = byid[i]\n        try:\n            op = OPS.get(n.get("type"))\n            if op is None:\n                raise ValueError("unknown node type " + str(n.get("type")))\n            out = op.compute(n, Ctx(res, incoming[i]))\n            raw = int(out["raw"])\n            w = int(out["w"])\n            signed = bool(out["signed"])\n            info = out.get("info", "")\n            f = fmt(raw, w)\n            res[i] = {"raw": raw, "w": w, "signed": signed,\n                      "value": str(to_signed(raw, w) if signed else raw),\n                      "info": info, "hex": f["hex"], "bin": f["bin"], "unsigned": f["unsigned"]}\n        except Exception as ex:  # noqa: BLE001\n            res[i] = {"error": str(ex)}\n    for n in nodes:\n        if n["id"] not in res:\n            res[n["id"]] = {"error": "cycle / cannot evaluate"}\n    for r in res.values():\n        if isinstance(r.get("raw"), int):\n            r["raw"] = str(r["raw"])\n    return res\n\n\ndef run(values=None):\n    """values: {"in1": "100", ...} -> override input node values; returns {id: result}"""\n    ns = [dict(n) for n in GRAPH["nodes"]]\n    if values:\n        for n in ns:\n            if n.get("type") == "input" and n.get("name") in values:\n                n["value"] = str(values[n["name"]])\n    return eval_graph(ns, GRAPH["edges"])\n\n\ndef main():\n    data = {}\n    try:\n        if not sys.stdin.isatty():\n            raw = sys.stdin.read()\n            if raw.strip():\n                data = json.loads(raw)\n    except Exception:\n        data = {}\n    if not isinstance(data, dict):\n        data = {}\n    res = run(data)\n    print("id   type       value")\n    for n in GRAPH["nodes"]:\n        r = res.get(n["id"], {})\n        print("%-4s %-10s %s" % (n["id"], n.get("type"), r.get("error") or r.get("value")))\n\n\nif __name__ == "__main__":\n    main()\n'



def build_rm(nodes, edges):
    """生成一个自包含的 Python 参考模型脚本（把用到的算子源码内联进去）。"""
    import importlib
    import engine as em
    importlib.reload(em)
    used = {n.get("type") for n in nodes if n.get("type")}
    srcs = {}
    utilf = os.path.join(ROOT, "ops", "_util.py")
    with open(utilf, encoding="utf-8") as f:
        srcs["_util"] = f.read()
    for typ in sorted(used):
        m = em.OPS.get(typ)
        if m is None:
            continue
        fpath = getattr(m, "__file__", None)
        if not fpath or not os.path.exists(fpath):
            continue
        key = os.path.splitext(os.path.basename(fpath))[0]
        with open(fpath, encoding="utf-8") as f:
            srcs[key] = f.read()
    graph_json = json.dumps({"nodes": nodes, "edges": edges}, ensure_ascii=False, indent=1)
    ops_literal = "{\n" + "".join("  %r: %r,\n" % (k, v) for k, v in srcs.items()) + "}"
    return TEMPLATE.replace("__GRAPH__", repr(graph_json)).replace("__OPS__", ops_literal)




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
        if path not in ("/api/eval", "/api/ai", "/api/export-rm"):
            self.send_error(404)
            return
        try:
            n = int(self.headers.get("Content-Length", 0))
            body = json.loads(self.rfile.read(n).decode("utf-8"))
            if path == "/api/ai":
                payload = json.dumps(call_ai(body), ensure_ascii=False).encode("utf-8")
            elif path == "/api/export-rm":
                payload = build_rm(body.get("nodes", []), body.get("edges", [])).encode("utf-8")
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
