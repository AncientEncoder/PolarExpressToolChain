"""开根 SQRT：⌊√a⌋，整数向下取整；负数没有整数平方根，报错"""
import math

NAME = "sqrt"


def compute(n, ctx):
    w = int(n.get("w") or 1)
    signed = bool(n.get("signed"))
    p = ctx.inp("in")
    if p is None:
        raise ValueError("没有输入")
    a = ctx.val(p)
    if a < 0:
        raise ValueError("开根不能为负")
    return {"raw": ctx.mod(math.isqrt(a), w), "w": w, "signed": signed, "info": "⌊√a⌋"}
