"""按位异或 XOR：a ^ b（B 口没接线用常数 b）"""
NAME = "xor"


def compute(n, ctx):
    w = int(n.get("w") or 1)
    signed = bool(n.get("signed"))
    pa = ctx.inp("a")
    if pa is None:
        raise ValueError("A 没有输入")
    pb = ctx.inp("b")
    a = pa["raw"]
    b = pb["raw"] if pb is not None else ctx.mod(ctx.parse_operand(n.get("b", "0")), w)
    raw = ctx.mod(a ^ b, w)
    info = "a ^ " + ("b(节点)" if pb is not None else str(n.get("b")))
    return {"raw": raw, "w": w, "signed": signed, "info": info}