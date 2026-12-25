"""拆分 SPLIT：把一个值按位拆成高、低两段（多输出节点）

参数 at：从第 at 位切开（1..w-1）：lo = [at-1:0]，hi = [w-1:at]
输出口：hi、lo（无符号，位宽 = 段的宽度）
"""
NAME = "split"


def compute(n, ctx):
    p = ctx.inp("in")
    if p is None:
        raise ValueError("没有输入")
    w = int(p["w"])
    if w < 2:
        raise ValueError("位宽太小，没法拆")
    at = int(n.get("at") or (w // 2))
    if at < 1:
        at = 1
    if at > w - 1:
        at = w - 1
    lo_w = at
    hi_w = w - at
    lo_raw = p["raw"] & ctx.mask(lo_w)
    hi_raw = (p["raw"] >> at) & ctx.mask(hi_w)
    return {"outs": {
        "hi": {"raw": hi_raw, "w": hi_w, "signed": False, "info": ""},
        "lo": {"raw": lo_raw, "w": lo_w, "signed": False, "info": ""},
    }, "info": "split @%d" % at}