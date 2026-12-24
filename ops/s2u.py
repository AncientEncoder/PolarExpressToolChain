"""转无符号 S2U：有符号 → 无符号的几种口径
  mag      原码（取绝对值 |v|）
  trunc    舍高位：留低 w 位（输出位宽 w 可填）
  cutsign  裁剪符号位：去掉最高 signbits（1/2）位，位宽自动 = 输入宽 − signbits
"""
NAME = "s2u"


def compute(n, ctx):
    w = int(n.get("w") or 1)
    signed = bool(n.get("signed"))
    p = ctx.inp("in")
    if p is None:
        raise ValueError("没有输入")
    md = n.get("mode") or "mag"
    sb = max(1, int(n.get("signbits") or 1))
    v = ctx.val(p)
    if md == "trunc":
        raw = p["raw"] & ctx.mask(w)
        info = "舍高位 → 留低%d位" % w
    elif md == "cutsign":
        if p["w"] <= sb:
            raise ValueError("位宽不够裁符号位")
        w = p["w"] - sb
        raw = p["raw"] & ctx.mask(w)
        info = "裁符号位 %dbit" % sb
    else:
        raw = ctx.mod(abs(v), w)
        info = "原码幅值 |v|"
    return {"raw": raw, "w": w, "signed": signed, "info": info}
