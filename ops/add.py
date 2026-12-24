"""加 ADD：a + b（B 口没接线用常数 b）"""
NAME = "add"


def compute(n, ctx):
    w = int(n.get("w") or 1)
    signed = bool(n.get("signed"))
    pa = ctx.inp("a")
    if pa is None:
        raise ValueError("A 没有输入")
    pb = ctx.inp("b")
    a = ctx.val(pa)
    b = ctx.val(pb) if pb is not None else ctx.parse_operand(n.get("b", "0"))
    raw = ctx.mod(a + b, w)
    info = "a + " + ("b(节点)" if pb is not None else str(n.get("b")))
    return {"raw": raw, "w": w, "signed": signed, "info": info}
