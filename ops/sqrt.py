"""开根 SQRT：⌊√a⌋，整数向下取整；默认自动给够用的位宽，负数报错"""
import math

NAME = "sqrt"


def compute(n, ctx):
    p = ctx.inp("in")
    if p is None:
        raise ValueError("没有输入")
    a = ctx.val(p)
    if a < 0:
        raise ValueError("开根不能为负")
    if n.get("autoW", True) is not False:
        # 够用的最小位宽：有符号输入用有符号输出，无符号输入用无符号输出
        w = (int(p["w"]) // 2 + 1) if p["signed"] else ((int(p["w"]) + 1) // 2)
        signed = bool(p["signed"])
    else:
        # 手动位宽：按用户指定的 w / signed 截断
        w = int(n.get("w") or 1)
        signed = bool(n.get("signed"))
    return {"raw": ctx.mod(math.isqrt(a), w), "w": w, "signed": signed, "info": "⌊√a⌋"}
