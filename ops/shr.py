"""逻辑右移 SHR：a >> sh（高位补 0）"""
NAME = "shr"


def compute(n, ctx):
    w = int(n.get("w") or 1)
    signed = bool(n.get("signed"))
    p = ctx.inp("in")
    if p is None:
        raise ValueError("没有输入")
    sh = int(n.get("sh") or 0)
    raw = ctx.mod(p["raw"] >> sh, w)
    return {"raw": raw, "w": w, "signed": signed, "info": "a >> %d（逻辑）" % sh}