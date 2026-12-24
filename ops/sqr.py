"""平方 SQR：a²（结果按输出位宽 mod 2^w）"""
NAME = "sqr"


def compute(n, ctx):
    w = int(n.get("w") or 1)
    signed = bool(n.get("signed"))
    p = ctx.inp("in")
    if p is None:
        raise ValueError("没有输入")
    a = ctx.val(p)
    raw = ctx.mod(a * a, w)
    return {"raw": raw, "w": w, "signed": signed, "info": "a²"}
