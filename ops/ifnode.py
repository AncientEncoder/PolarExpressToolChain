"""条件 IF：cond != 0 取 then，否则取 else"""
NAME = "if"


def compute(n, ctx):
    w = int(n.get("w") or 1)
    signed = bool(n.get("signed"))
    c = ctx.inp("cond")
    if c is None:
        raise ValueError("cond 没有输入")
    cond = ctx.val(c) != 0
    p = ctx.inp("then") if cond else ctx.inp("else")
    if p is None:
        raise ValueError("选中分支（%s）没有输入" % ("then" if cond else "else"))
    return {"raw": ctx.mod(p["raw"], w), "w": w, "signed": signed,
            "info": "cond ? then : else → %s" % ("then" if cond else "else")}