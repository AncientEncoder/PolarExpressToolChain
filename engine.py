"""PolarExpressToolChain 计算引擎（Python）

算子都在 ops/ 包里，**一个算子一个文件**（`NAME` + `compute(n, ctx)`）。
本文件只负责：读图 → 拓扑排序 → 找到对应的算子 → 组装结果。

加新算子：在 ops/ 里加一个 xxx.py（写 NAME / compute），再在 index.html 的
DEFAULTS / TITLES / params 里加个入口就行——不需要动这个文件。

CLI：stdin 读 {"nodes":[...],"edges":[...]} → stdout 写 {"ok":true,"results":{...}}
（独立宿主 PolarExpressToolChain.exe 就是这样调用的）
"""
from __future__ import annotations

import importlib
import json
import os
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

from ops import _util  # noqa: E402


def load_ops():
    """扫 ops/*.py（下划线开头的不算）→ {NAME: module}"""
    ops = {}
    ops_dir = os.path.join(_HERE, "ops")
    for fn in sorted(os.listdir(ops_dir)):
        if not fn.endswith(".py") or fn.startswith("_"):
            continue
        mod = importlib.import_module("ops." + fn[:-3])
        ops[getattr(mod, "NAME", fn[:-3])] = mod
    return ops


OPS = load_ops()


class Ctx:
    """给算子用的上下文：上游结果 + 小工具"""

    def __init__(self, res, incoming, state=None, node=None):
        self._res = res
        self._incoming = incoming
        self.state = state
        self.node = node

    def cur_state(self, default=0):
        """状态机节点的当前状态（单拍评估时没有 state → default）"""
        if self.node is None:
            return default
        return int((self.state or {}).get(self.node.get("id"), default))

    def inp(self, port):
        """上游节点的结果（没接 / 上游出错 → None）。支持多输出节点（fromPort 选输出口）"""
        src = self._incoming.get(port)
        if src is None:
            return None
        if isinstance(src, (tuple, list)):
            sid, fp = src[0], (src[1] if len(src) > 1 else "out")
        else:
            sid, fp = src, "out"
        r = self._res.get(sid)
        if not r or r.get("error"):
            return None
        outs = r.get("outs")
        if outs is not None:
            rr = outs.get(fp)
            if rr is None or rr.get("error"):
                return None
            return rr
        return r

    def val(self, rec):
        """按 rec 自己的 signed 把 raw 解释成整数"""
        return _util.to_signed(rec["raw"], rec["w"]) if rec["signed"] else rec["raw"]

    parse_value = staticmethod(_util.parse_value)
    parse_operand = staticmethod(_util.parse_operand)
    mod = staticmethod(_util.mod)
    to_signed = staticmethod(_util.to_signed)
    mask = staticmethod(_util.mask)


def eval_graph(nodes, edges, state=None):
    """返回 {id: {raw, w, signed, value, info, hex, bin, unsigned} | {error}}
    state: 上一拍的状态机状态 {节点id: 状态}；fsm 节点的结果里带 fsm_state = 下一状态。"""
    st = {}
    if state:
        for k, v in state.items():
            try:
                st[int(k)] = int(v)
            except Exception:
                pass
    incoming = {n["id"]: {} for n in nodes}
    for e in edges:
        if e.get("to") in incoming:
            incoming[e["to"]][e.get("toPort", "in")] = (e.get("from"), e.get("fromPort") or "out")

    indeg = {n["id"]: 0 for n in nodes}
    for e in edges:
        indeg[e.get("to")] = indeg.get(e.get("to"), 0) + 1
    q = [n["id"] for n in nodes if indeg[n["id"]] == 0]
    order = []
    while q:
        i = q.pop(0)
        order.append(i)
        for e in edges:
            if e.get("from") == i:
                t = e.get("to")
                indeg[t] -= 1
                if indeg[t] == 0:
                    q.append(t)

    res = {}
    byid = {n["id"]: n for n in nodes}
    for i in order:
        n = byid[i]
        try:
            typ = n.get("type")
            if typ == "custom":
                out = _eval_custom(n, Ctx(res, incoming[i], st, n))
            else:
                op = OPS.get(typ)
                if op is None:
                    raise ValueError("未知节点 " + str(typ))
                out = op.compute(n, Ctx(res, incoming[i], st, n))
            if "outs" in out:
                mi = {}
                for oname, oo in out["outs"].items():
                    r2 = int(oo["raw"]); w2 = int(oo["w"]); sg = bool(oo["signed"])
                    f2 = _util.fmt(r2, w2)
                    mi[oname] = {"raw": r2, "w": w2, "signed": sg,
                                 "value": str(_util.to_signed(r2, w2) if sg else r2),
                                 "info": oo.get("info", ""), "hex": f2["hex"], "bin": f2["bin"], "unsigned": f2["unsigned"]}
                res[i] = {"multi": True, "outs": mi, "info": out.get("info", "")}
            else:
                raw = int(out["raw"])
                w = int(out["w"])
                signed = bool(out["signed"])
                info = out.get("info", "")
                f = _util.fmt(raw, w)
                res[i] = {"raw": raw, "w": w, "signed": signed,
                          "value": str(_util.to_signed(raw, w) if signed else raw),
                          "info": info, "hex": f["hex"], "bin": f["bin"],
                          "unsigned": f["unsigned"]}
        except Exception as ex:  # noqa: BLE001
            res[i] = {"error": str(ex)}

    for n in nodes:
        if n["id"] not in res:
            res[n["id"]] = {"error": "在环路里 / 无法计算"}
    for n in nodes:
        if n.get("type") == "fsm" and "error" not in res.get(n["id"], {}):
            cur = st.get(n["id"], OPS["fsm"].init_state(n))
            try:
                nxt = OPS["fsm"].step(n, res, incoming[n["id"]], cur)
            except Exception:  # noqa: BLE001
                nxt = cur
            res[n["id"]]["fsm_state"] = nxt
    for r in res.values():
        if isinstance(r.get("raw"), int):
            r["raw"] = str(r["raw"])
        for oo in (r.get("outs") or {}).values():
            if isinstance(oo.get("raw"), int):
                oo["raw"] = str(oo["raw"])
    return res


def _eval_custom(n, ctx):
    """自定义算子（打包）节点：把内嵌的子图带着输入值算一遍，取它的 output 节点结果。"""
    d = n.get("custom") or {}
    subnodes = json.loads(json.dumps(d.get("nodes") or []))
    subedges = d.get("edges") or []
    nm = d.get("name") or "custom"
    for sp in (d.get("inputs") or []):
        rec = ctx.inp(sp.get("port"))
        if rec is None:
            raise ValueError("自定义 %s：输入 %s 没接" % (nm, sp.get("port")))
        target = None
        for sn in subnodes:
            if sn.get("id") == sp.get("id"):
                target = sn
                break
        if target is None:
            continue
        target["w"] = rec["w"]
        target["signed"] = rec["signed"]
        target["radix"] = "dec"
        target["value"] = str(_util.to_signed(rec["raw"], rec["w"]) if rec["signed"] else rec["raw"])
    subres = eval_graph(subnodes, subedges)
    oid = d.get("output")
    rr = subres.get(oid)
    if not rr or "error" in rr:
        raise ValueError((rr or {}).get("error") or ("自定义 %s 没有输出" % nm))
    return {"raw": int(rr["raw"]), "w": rr["w"], "signed": rr["signed"], "info": "自定义 " + str(nm)}


def eval_batch(nodes, edges, rows):
    """一次算完所有拍：rows = [{"输入名": "值", ...}, ...]；状态机状态按拍接着走。"""
    out = []
    st = {}
    for row in rows:
        ns = json.loads(json.dumps(nodes))
        for n in ns:
            if n.get("type") == "input":
                v = row.get(n.get("name") or "")
                if v is not None and str(v) not in ("", "-"):
                    n["value"] = str(v)
        res = eval_graph(ns, edges, st)
        st = {k: v["fsm_state"] for k, v in res.items() if isinstance(v, dict) and "fsm_state" in v}
        out.append(res)
    return out


def _cli():
    """CLI 模式：stdin 读 {nodes, edges} JSON → stdout 写 {ok, results} JSON"""
    try:
        sys.stdin.reconfigure(encoding="utf-8")
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:  # noqa: BLE001
        pass
    data = json.load(sys.stdin)
    try:
        if "rows" in data:
            res = eval_batch(data.get("nodes", []), data.get("edges", []), data.get("rows", []))
        else:
            res = eval_graph(data.get("nodes", []), data.get("edges", []), data.get("state"))
        sys.stdout.write(json.dumps({"ok": True, "results": res}, ensure_ascii=False))
    except Exception as ex:  # noqa: BLE001
        sys.stdout.write(json.dumps({"ok": False, "error": str(ex)}, ensure_ascii=False))


if __name__ == "__main__":
    _cli()
