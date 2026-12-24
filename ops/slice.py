"""截位 slice：取 [hi:lo]（含两端，0 起），输出宽 = hi−lo+1"""
NAME = "slice"


def compute(n, ctx):
    w = int(n.get("w") or 1)
    signed = bool(n.get("signed"))
    p = ctx.inp("in")
    if p is None:
        raise ValueError("没有输入")
    hi = int(n.get("hi") if n.get("hi") is not None else w - 1)
    lo = int(n.get("lo") if n.get("lo") is not None else 0)
    if hi < lo:
        raise ValueError("高位 %d < 低位 %d" % (hi, lo))
    if lo < 0:
        raise ValueError("低位不能为负")
    w = hi - lo + 1
    raw = (p["raw"] >> lo) & ctx.mask(w)
    return {"raw": raw, "w": w, "signed": signed, "info": "[%d:%d]" % (hi, lo)}
