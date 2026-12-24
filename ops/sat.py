"""饱和 SAT：有符号分对称（±(2^(n−1)−1)）和非对称（−2^(n−1)…2^(n−1)−1）"""
NAME = "sat"


def sat_range(w, signed, sym):
    if not signed:
        return 0, (1 << w) - 1
    hi = (1 << (w - 1)) - 1
    lo = -hi if sym else -(1 << (w - 1))
    return lo, hi


def do_sat(v, w, signed, sym):
    lo, hi = sat_range(w, signed, sym)
    if v < lo:
        return lo, -1
    if v > hi:
        return hi, 1
    return v, 0


def compute(n, ctx):
    w = int(n.get("w") or 1)
    signed = bool(n.get("signed"))
    p = ctx.inp("in")
    if p is None:
        raise ValueError("没有输入")
    v = ctx.val(p)
    v2, clipped = do_sat(v, w, signed, bool(n.get("sym")))
    info = ("↑ 顶到上限" if clipped > 0 else "↓ 顶到下限") if clipped else "未饱和"
    return {"raw": ctx.mod(v2, w), "w": w, "signed": signed, "info": info}
