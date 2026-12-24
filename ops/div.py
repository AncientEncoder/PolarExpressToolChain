"""除 DIV：a ÷ b，向零截断（B 口没接线用常数 b）"""
NAME = "div"


def compute(n, ctx):
    w = int(n.get("w") or 1)
    signed = bool(n.get("signed"))
    pa = ctx.inp("a")
    if pa is None:
        raise ValueError("A 没有输入")
    pb = ctx.inp("b")
    a = ctx.val(pa)
    b = ctx.val(pb) if pb is not None else ctx.parse_operand(n.get("b", "0"))
    if b == 0:
        raise ValueError("除数为 0")
    qv = abs(a) // abs(b)
    v = -qv if (a < 0) != (b < 0) else qv
    raw = ctx.mod(v, w)
    info = "a ÷ " + ("b(节点)" if pb is not None else str(n.get("b")))
    return {"raw": raw, "w": w, "signed": signed, "info": info}
