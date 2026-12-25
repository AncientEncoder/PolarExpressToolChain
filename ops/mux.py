"""多路选择 MUX：sel 选通道 d0..d{ch-1}，输出通道的值"""
NAME = "mux"


def compute(n, ctx):
    w = int(n.get("w") or 1)
    signed = bool(n.get("signed"))
    s = ctx.inp("sel")
    if s is None:
        raise ValueError("sel 没有输入")
    ch = max(2, int(n.get("ch") or 2))
    sv = ctx.val(s)
    if sv < 0 or sv >= ch:
        raise ValueError("sel=%d 超出 0..%d" % (sv, ch - 1))
    p = ctx.inp("d%d" % sv)
    if p is None:
        raise ValueError("通道 d%d 没有输入" % sv)
    raw = ctx.mod(p["raw"], w)
    return {"raw": raw, "w": w, "signed": signed, "info": "sel=%d → d%d" % (sv, sv)}