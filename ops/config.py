"""配置 CONFIG：一个一直生效的常量（和 input 一样没有输入口，但不参与批量导入的按拍变化）"""
NAME = "config"


def compute(n, ctx):
    w = int(n.get("w") or 1)
    signed = bool(n.get("signed"))
    raw = ctx.parse_value(n.get("value", ""), w, n.get("radix") or "dec")
    return {"raw": raw, "w": w, "signed": signed, "info": "config"}