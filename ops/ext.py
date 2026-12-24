"""位宽扩展 EXT：符号扩展 / 零扩展
  sext  符号扩展：把输入按有符号读，再写成 w 位补码（高位补符号位）
  zext  零扩展：把输入的 raw 直接补 0 到 w 位（高位补 0）
"""
NAME = "ext"


def compute(n, ctx):
    w = int(n.get("w") or 1)
    signed = bool(n.get("signed"))
    p = ctx.inp("in")
    if p is None:
        raise ValueError("没有输入")
    mode = n.get("mode") or "sext"
    if mode == "zext":
        raw = p["raw"] & ctx.mask(w)
        info = "零扩展 → %d位" % w
    else:
        v = ctx.val(p)
        raw = ctx.mod(v, w)
        info = "符号扩展 → %d位" % w
    return {"raw": raw, "w": w, "signed": signed, "info": info}
