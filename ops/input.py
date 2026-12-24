"""输入值：按 位宽 / 有符号 / 进制 解析一个字面值"""
NAME = "input"


def compute(n, ctx):
    w = int(n.get("w") or 1)
    signed = bool(n.get("signed"))
    raw = ctx.parse_value(n.get("value", ""), w, n.get("radix") or "dec")
    return {"raw": raw, "w": w, "signed": signed, "info": ""}
