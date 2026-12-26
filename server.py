"""PolarExpressToolChain 本地服务器：静态页面 + /api/eval + /api/ai（可选：图片→工作流）

运行：python server.py [端口]   （默认 8765）
然后浏览器打开 http://127.0.0.1:8765/
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import threading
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
    user_content = [{"type": "text", "text": body.get("text") or ""}]
    if body.get("image"):
        user_content.append({"type": "image_url", "image_url": {"url": body.get("image")}})
    req = urllib.request.Request(
        url,
        data=json.dumps({
            "model": model,
            "temperature": 0.1,
            "messages": [
                {"role": "system", "content": body.get("system") or ""},
                {"role": "user", "content": user_content},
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

TEMPLATE = '#!/usr/bin/env python3\n# -*- coding: utf-8 -*-\n"""PolarExpressToolChain 自动导出的参考模型 (RM)\n\n用法:\n    python rm.py                # 用图里各 input 节点自己的值算\n    python rm.py < values.json  # {"in1": "100", ...} 覆盖 input 的值\n    import rm; rm.run({"in1": "100"})\n"""\nimport sys, json\n\nGRAPH = json.loads(__GRAPH__)\n\n_OPS_SRC = __OPS__\n\n\ndef _load_ops():\n    import types\n    pkg = types.ModuleType("ops")\n    pkg.__path__ = []\n    sys.modules["ops"] = pkg\n    for nm, src in _OPS_SRC.items():\n        m = types.ModuleType("ops." + nm)\n        exec(compile(src, "<ops/%s.py>" % nm, "exec"), m.__dict__)\n        sys.modules["ops." + nm] = m\n        setattr(pkg, nm, m)\n    mods = {}\n    for nm in _OPS_SRC:\n        if nm == "_util":\n            continue\n        m = sys.modules["ops." + nm]\n        mods[getattr(m, "NAME", nm)] = m\n    return mods\n\n\nOPS = _load_ops()\n_util = sys.modules["ops._util"]\nmask = _util.mask\nmod = _util.mod\nto_signed = _util.to_signed\nparse_value = _util.parse_value\nparse_operand = _util.parse_operand\nfmt = _util.fmt\n\n\nclass Ctx:\n    def __init__(self, res, incoming, state=None, node=None):\n        self._res = res\n        self._incoming = incoming\n        self.state = state\n        self.node = node\n\n    def cur_state(self, default=0):\n        if self.node is None:\n            return default\n        return int((self.state or {}).get(self.node.get("id"), default))\n\n    def inp(self, port):\n        src = self._incoming.get(port)\n        if src is None:\n            return None\n        if isinstance(src, (tuple, list)):\n            sid, fp = src[0], (src[1] if len(src) > 1 else "out")\n        else:\n            sid, fp = src, "out"\n        r = self._res.get(sid)\n        if not r or r.get("error"):\n            return None\n        outs = r.get("outs")\n        if outs is not None:\n            rr = outs.get(fp)\n            if rr is None or rr.get("error"):\n                return None\n            return rr\n        return r\n\n    def val(self, rec):\n        return to_signed(rec["raw"], rec["w"]) if rec["signed"] else rec["raw"]\n\n    parse_value = staticmethod(parse_value)\n    parse_operand = staticmethod(parse_operand)\n    mod = staticmethod(mod)\n    to_signed = staticmethod(to_signed)\n    mask = staticmethod(mask)\n\n\ndef eval_graph(nodes, edges, state=None):\n    st = {}\n    if state:\n        for k, v in state.items():\n            try:\n                st[int(k)] = int(v)\n            except Exception:\n                pass\n    incoming = {n["id"]: {} for n in nodes}\n    for e in edges:\n        if e.get("to") in incoming:\n            incoming[e["to"]][e.get("toPort", "in")] = (e.get("from"), e.get("fromPort") or "out")\n    indeg = {n["id"]: 0 for n in nodes}\n    for e in edges:\n        indeg[e.get("to")] = indeg.get(e.get("to"), 0) + 1\n    q = [n["id"] for n in nodes if indeg[n["id"]] == 0]\n    order = []\n    while q:\n        i = q.pop(0)\n        order.append(i)\n        for e in edges:\n            if e.get("from") == i:\n                t = e.get("to")\n                indeg[t] -= 1\n                if indeg[t] == 0:\n                    q.append(t)\n    res = {}\n    byid = {n["id"]: n for n in nodes}\n    for i in order:\n        n = byid[i]\n        try:\n            typ = n.get("type")\n            if typ == "custom":\n                out = _eval_custom(n, Ctx(res, incoming[i], st, n))\n            else:\n                op = OPS.get(typ)\n                if op is None:\n                    raise ValueError("unknown node type " + str(typ))\n                out = op.compute(n, Ctx(res, incoming[i], st, n))\n            if "outs" in out:\n                mi = {}\n                for oname, oo in out["outs"].items():\n                    r2 = int(oo["raw"]); w2 = int(oo["w"]); sg = bool(oo["signed"])\n                    f2 = fmt(r2, w2)\n                    mi[oname] = {"raw": r2, "w": w2, "signed": sg,\n                                 "value": str(to_signed(r2, w2) if sg else r2),\n                                 "info": oo.get("info", ""), "hex": f2["hex"], "bin": f2["bin"], "unsigned": f2["unsigned"]}\n                res[i] = {"multi": True, "outs": mi, "info": out.get("info", "")}\n            else:\n                raw = int(out["raw"])\n                w = int(out["w"])\n                signed = bool(out["signed"])\n                info = out.get("info", "")\n                f = fmt(raw, w)\n                res[i] = {"raw": raw, "w": w, "signed": signed,\n                          "value": str(to_signed(raw, w) if signed else raw),\n                          "info": info, "hex": f["hex"], "bin": f["bin"], "unsigned": f["unsigned"]}\n        except Exception as ex:  # noqa: BLE001\n            res[i] = {"error": str(ex)}\n    for n in nodes:\n        if n["id"] not in res:\n            res[n["id"]] = {"error": "cycle / cannot evaluate"}\n    for n in nodes:\n        if n.get("type") == "fsm" and "error" not in res.get(n["id"], {}):\n            cur = st.get(n["id"], OPS["fsm"].init_state(n))\n            try:\n                nxt = OPS["fsm"].step(n, res, incoming[n["id"]], cur)\n            except Exception:  # noqa: BLE001\n                nxt = cur\n            res[n["id"]]["fsm_state"] = nxt\n    for r in res.values():\n        if isinstance(r.get("raw"), int):\n            r["raw"] = str(r["raw"])\n        for oo in (r.get("outs") or {}).values():\n            if isinstance(oo.get("raw"), int):\n                oo["raw"] = str(oo["raw"])\n    return res\n\n\ndef _eval_custom(n, ctx):\n    d = n.get("custom") or {}\n    subnodes = json.loads(json.dumps(d.get("nodes") or []))\n    subedges = d.get("edges") or []\n    nm = d.get("name") or "custom"\n    for sp in (d.get("inputs") or []):\n        rec = ctx.inp(sp.get("port"))\n        if rec is None:\n            raise ValueError("custom %s: input %s not connected" % (nm, sp.get("port")))\n        target = None\n        for sn in subnodes:\n            if sn.get("id") == sp.get("id"):\n                target = sn\n                break\n        if target is None:\n            continue\n        target["w"] = rec["w"]\n        target["signed"] = rec["signed"]\n        target["radix"] = "dec"\n        target["value"] = str(to_signed(rec["raw"], rec["w"]) if rec["signed"] else rec["raw"])\n    subres = eval_graph(subnodes, subedges)\n    oid = d.get("output")\n    rr = subres.get(oid)\n    if not rr or "error" in rr:\n        raise ValueError((rr or {}).get("error") or ("custom %s has no output" % nm))\n    return {"raw": int(rr["raw"]), "w": rr["w"], "signed": rr["signed"], "info": nm}\n\n\ndef run(values=None):\n    """values: {"in1": "100", ...} -> override input node values; returns {id: result}"""\n    ns = [dict(n) for n in GRAPH["nodes"]]\n    if values:\n        for n in ns:\n            if n.get("type") == "input" and n.get("name") in values:\n                n["value"] = str(values[n["name"]])\n    return eval_graph(ns, GRAPH["edges"])\n\n\ndef main():\n    data = {}\n    try:\n        if not sys.stdin.isatty():\n            raw = sys.stdin.read()\n            if raw.strip():\n                data = json.loads(raw)\n    except Exception:\n        data = {}\n    if not isinstance(data, dict):\n        data = {}\n    res = run(data)\n    print("id   type       value")\n    for n in GRAPH["nodes"]:\n        r = res.get(n["id"], {})\n        print("%-4s %-10s %s" % (n["id"], n.get("type"), r.get("error") or r.get("value")))\n\n\nif __name__ == "__main__":\n    main()\n'



def build_rm(nodes, edges):
    """生成一个自包含的 Python 参考模型脚本（把用到的算子源码内联进去）。"""
    import importlib
    import engine as em
    importlib.reload(em)
    used = set()

    def _collect(ns):
        for n in ns or []:
            ty = n.get("type")
            if ty:
                used.add(ty)
            if ty == "custom":
                _collect((n.get("custom") or {}).get("nodes"))

    _collect(nodes)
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




# ─────────────────── package mode: input/ + dbg/ + main/config.txt ───────────────────
PKG_MAIN_CODE = r"""
import os


def _load_cfg(path):
    d = {}
    if not os.path.exists(path):
        return d
    with open(path, encoding="utf-8-sig") as f:
        for line in f:
            s = line.strip()
            if not s or s.startswith("#") or ":" not in s:
                continue
            k, v = s.split(":", 1)
            d[k.strip()] = v.strip()
    return d


def main():
    base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    input_dir = os.path.join(base, "input")
    dbg_dir = os.path.join(base, "dbg")
    cfg = _load_cfg(os.path.join(base, "main", "config.txt"))
    pad_start = "1" if str(cfg.get("pad_start", "0")).strip() == "1" else "0"
    pad_end = "1" if str(cfg.get("pad_end", "0")).strip() == "1" else "0"
    sigs = {}
    if os.path.isdir(input_dir):
        for fn in sorted(os.listdir(input_dir)):
            if fn.lower().endswith(".txt"):
                with open(os.path.join(input_dir, fn), encoding="utf-8-sig") as f:
                    sigs[fn[:-4]] = [l.strip() for l in f if l.strip() != ""]
    n = max([len(v) for v in sigs.values()] or [0])
    if n == 0:
        print("no input files in", input_dir)
        return
    nodes0 = GRAPH["nodes"]
    # 输入：先把短文件末尾按 pad_end 补到总拍数 n，再按 dly 后移、前面按 pad_start 补 0/1。
    for x in nodes0:
        if x.get("type") == "input":
            nm = x.get("name")
            if nm in sigs:
                v = sigs[nm]
                if len(v) < n:
                    v = v + [pad_end] * (n - len(v))
                try:
                    dly = int(str(cfg.get(nm + "_dly", "0")).strip() or "0")
                except Exception:
                    dly = 0
                if dly > 0:
                    v = ([pad_start] * dly + v)[:n]
                sigs[nm] = v[:n]
    outputs = [x for x in nodes0 if x.get("type") == "output"]
    out_data = {}
    for x in outputs:
        nm = x.get("name") or ("out%s" % x.get("id"))
        out_data[nm] = []
    st = {}
    for k in range(n):
        ns = [dict(x) for x in nodes0]
        for x in ns:
            nm = x.get("name")
            if not nm and x.get("type") == "config":
                nm = "cfg%s" % x.get("id")
            if x.get("type") == "input" and nm in sigs:
                v = sigs[nm]
                x["value"] = v[k] if k < len(v) else pad_end
            elif x.get("type") == "config" and nm in cfg:
                x["value"] = cfg[nm]
        res = eval_graph(ns, GRAPH["edges"], st)
        st = {}
        for x in nodes0:
            if x.get("type") == "fsm":
                rr = res.get(x["id"], {})
                if "fsm_state" in rr:
                    st[x["id"]] = rr["fsm_state"]
        for x in outputs:
            nm = x.get("name") or ("out%s" % x.get("id"))
            r = res.get(x["id"], {})
            out_data[nm].append(r.get("error") if r.get("error") else str(r.get("value")))
    os.makedirs(dbg_dir, exist_ok=True)
    for nm, vals in out_data.items():
        dly = 0
        try:
            dly = int(str(cfg.get(nm + "_dly", "0")).strip() or 0)
        except Exception:
            dly = 0
        if dly < 0:
            dly = 0
        if dly > 0:
            vals = ([pad_start] * dly + vals)[:len(vals)]
        with open(os.path.join(dbg_dir, nm + ".txt"), "w", encoding="utf-8") as f:
            f.write("\n".join(vals) + ("\n" if vals else ""))
        print("%s: %d values (dly=%d) -> dbg/%s.txt" % (nm, len(vals), dly, nm))


if __name__ == "__main__":
    main()
"""


def build_rm_package(nodes, edges):
    src = build_rm(nodes, edges)
    idx = src.index("\ndef main():")
    head = src[:idx]
    return head + PKG_MAIN_CODE


def _output_delay_from_nodes(nodes, nm):
    """从名为 <输出名>_dly 的 config 节点取时延（十进制，负数/乱填按 0；同 UI 口径）。"""
    dly = 0
    for x in nodes:
        if x.get("type") != "config":
            continue
        cname = x.get("name") or ("cfg%s" % x.get("id"))
        if cname != nm + "_dly":
            continue
        try:
            dly = int(str(x.get("value", "0")).strip() or "0")
        except Exception:  # noqa: BLE001
            dly = 0
    return max(0, dly)


def build_rm_package_zip(nodes, edges, signals=None, pads=None):
    import io as _io
    import zipfile
    pkg = build_rm_package(nodes, edges)
    root = "PolarExpressRM"
    buf = _io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr(root + "/main/rm.py", pkg)
        pads = pads if isinstance(pads, dict) else {}
        pad_start = "1" if str(pads.get("start", "0")).strip() == "1" else "0"
        pad_end = "1" if str(pads.get("end", "0")).strip() == "1" else "0"
        cfg_lines = ["pad_start:%s" % pad_start, "pad_end:%s" % pad_end]
        in_names = []
        out_names = []
        for n in nodes:
            if n.get("type") == "input" and n.get("name"):
                nm = n.get("name")
                if nm not in in_names:
                    in_names.append(nm)
            if n.get("type") == "output":
                nm = n.get("name") or ("out%s" % n.get("id"))
                if nm not in out_names:
                    out_names.append(nm)
        dly_names = {nm + "_dly" for nm in in_names + out_names}
        for n in nodes:
            typ = n.get("type")
            nm = n.get("name")
            if not nm:
                nm = ("out" if typ == "output" else "cfg") + str(n.get("id"))
            if typ == "config":
                if nm in dly_names:
                    continue
                cfg_lines.append("%s:%s" % (nm, n.get("value", "0")))
        for nm in in_names:
            cfg_lines.append("%s_dly:%d" % (nm, _output_delay_from_nodes(nodes, nm)))
        for nm in out_names:
            cfg_lines.append("%s_dly:%d" % (nm, _output_delay_from_nodes(nodes, nm)))
        z.writestr(root + "/main/config.txt", "\n".join(cfg_lines) + ("\n" if cfg_lines else ""))
        wrote = False
        if isinstance(signals, dict):
            for name, vals in signals.items():
                if not name:
                    continue
                arr = vals if isinstance(vals, list) else []
                z.writestr(root + "/input/%s.txt" % name, "\n".join(str(v) for v in arr) + ("\n" if arr else ""))
                wrote = True
        if not wrote:
            z.writestr(root + "/input/README.txt", "one file per signal: <signal name>.txt, one value per line (one cycle per line)\n")
        defs = []

        def _collect_custom(ns):
            for n in ns or []:
                if n.get("type") == "custom":
                    dd = n.get("custom")
                    if dd:
                        defs.append(dd)
                    _collect_custom((dd or {}).get("nodes"))

        _collect_custom(nodes)
        if defs:
            z.writestr(root + "/main/custom_ops.json", json.dumps(defs, ensure_ascii=False, indent=1))

        z.writestr(root + "/dbg/.keep", "")
        z.writestr(root + "/README.txt",
                   "PolarExpressToolChain exported RM package\n"
                   "\n"
                   "layout:\n"
                   "  main/rm.py         the RM\n"
                   "  main/config.txt    <name>:<value> for config nodes; <input/output>_dly:<n> for delay; pad_start/pad_end:0|1 for fill bits\n"
                   "  input/<sig>.txt    one file per input signal, one value per line\n"
                   "  dbg/<out>.txt      output signals (written by running the RM)\n"
                   "\n"
                   "run: python main/rm.py\n")
    return buf.getvalue()

_EVAL_LOCK = threading.Lock()
_EVAL_PROC = None
_EVAL_STAMP = 0.0


def _ops_stamp():
    try:
        st = os.path.getmtime(os.path.join(ROOT, "engine.py"))
        od = os.path.join(ROOT, "ops")
        for fn in os.listdir(od):
            if fn.endswith(".py"):
                st = max(st, os.path.getmtime(os.path.join(od, fn)))
        return st
    except Exception:
        return 0.0


def _worker_stop():
    global _EVAL_PROC
    if _EVAL_PROC is not None:
        try:
            _EVAL_PROC.kill()
        except Exception:
            pass
        _EVAL_PROC = None


def _worker_start():
    global _EVAL_PROC, _EVAL_STAMP
    _worker_stop()
    _EVAL_PROC = subprocess.Popen(
        [sys.executable, "-u", os.path.join(ROOT, "engine_worker.py")],
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
        text=True, encoding="utf-8", errors="replace", bufsize=1)
    _EVAL_STAMP = _ops_stamp()


def eval_worker(body):
    """把一次计算交给常驻 worker 子进程（一个进程从头算到尾，省掉每次起 Python 的开销）。
    返回 JSON bytes。ops 文件改了（mtime 变了）会自动重启 worker。"""
    global _EVAL_PROC, _EVAL_STAMP
    with _EVAL_LOCK:
        try:
            if _EVAL_PROC is None or _EVAL_PROC.poll() is not None or _ops_stamp() > _EVAL_STAMP:
                _worker_start()
            req = json.dumps(body, ensure_ascii=False) + "\n"
            _EVAL_PROC.stdin.write(req)
            _EVAL_PROC.stdin.flush()
            line = _EVAL_PROC.stdout.readline()
            if not line:
                _worker_start()
                _EVAL_PROC.stdin.write(req)
                _EVAL_PROC.stdin.flush()
                line = _EVAL_PROC.stdout.readline()
            if not line:
                return json.dumps({"ok": False, "error": "eval worker 没有输出"}, ensure_ascii=False).encode("utf-8")
            return line.strip().encode("utf-8")
        except Exception as ex:  # noqa: BLE001
            return json.dumps({"ok": False, "error": str(ex)}, ensure_ascii=False).encode("utf-8")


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
        if path not in ("/api/eval", "/api/eval-batch", "/api/ai", "/api/export-rm", "/api/export-rm-package"):
            self.send_error(404)
            return
        ctype = "application/json; charset=utf-8"
        try:
            n = int(self.headers.get("Content-Length", 0))
            body = json.loads(self.rfile.read(n).decode("utf-8"))
            if path == "/api/ai":
                payload = json.dumps(call_ai(body), ensure_ascii=False).encode("utf-8")
            elif path == "/api/export-rm":
                payload = build_rm(body.get("nodes", []), body.get("edges", [])).encode("utf-8")
            elif path == "/api/eval-batch":
                payload = eval_worker({"nodes": body.get("nodes", []), "edges": body.get("edges", []), "rows": body.get("rows", [])})
            elif path == "/api/export-rm-package":
                payload = build_rm_package_zip(body.get("nodes", []), body.get("edges", []), body.get("signals") or {}, body.get("pads") or {})
                ctype = "application/zip"
            else:
                # 算子只留在 Python（engine.py + ops/）—— 交给常驻 worker 算；改完算子文件会自动重启 worker
                payload = eval_worker({"nodes": body.get("nodes", []), "edges": body.get("edges", []), "state": body.get("state") or {}})
        except Exception as ex:  # noqa: BLE001
            payload = json.dumps({"ok": False, "error": str(ex)}, ensure_ascii=False).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", ctype)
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
