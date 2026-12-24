"""补码：取负（-x 的补码） / 按位取反"""
NAME = "twos"


def compute(n, ctx):
    w = int(n.get("w") or 1)
    signed = bool(n.get("signed"))
    p = ctx.inp("in")
    if p is None:
        raise ValueError("没有输入")
    if n.get("op") == "not":
        return {"raw": ctx.mod(~p["raw"], w), "w": w, "signed": signed, "info": "按位取反"}
    return {"raw": ctx.mod(-p["raw"], w), "w": w, "signed": signed, "info": "取负（补码）"}
