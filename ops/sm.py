"""原码 SM：补码 → 原码（符号位 + 绝对值） / 反码"""
NAME = "sm"


def compute(n, ctx):
    w = int(n.get("w") or 1)
    signed = bool(n.get("signed"))
    p = ctx.inp("in")
    if p is None:
        raise ValueError("没有输入")
    v = ctx.val(p)
    mode = n.get("mode") or "sm"
    if mode == "oc":
        if v < 0:
            mag = -v
            if mag >= (1 << (w - 1)):
                raise ValueError("反码表示不了最小值 -2^(w−1)")
            raw = (1 << (w - 1)) | (((1 << (w - 1)) - 1) ^ mag)
        else:
            raw = p["raw"]
        info = "反码"
    else:
        if v < 0:
            mag = -v
            if mag >= (1 << (w - 1)):
                raise ValueError("原码表示不了最小值 -2^(w−1)")
            raw = (1 << (w - 1)) | mag
        else:
            raw = p["raw"]
        info = "原码"
    return {"raw": raw, "w": w, "signed": signed, "info": info}
