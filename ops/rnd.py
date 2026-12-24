"""舍入 RND：右移 shift 位后按模式舍入（支持负数）
RNE 半数到偶数 / RNA 半数远离零 / RTZ 向零 / RUF 向 +∞ / RDF 向 −∞
"""
NAME = "rnd"
MODES = ["RNE", "RNA", "RTZ", "RUF", "RDF"]


def do_rnd(v, shift, mode="RNE"):
    d = 1 << shift
    neg = v < 0
    a = -v if neg else v
    q, r = divmod(a, d)
    half = d >> 1
    qa = q
    if mode == "RNE":
        if r > half or (r == half and (q & 1) == 1):
            qa = q + 1
    elif mode == "RNA":
        if r >= half:
            qa = q + 1
    elif mode == "RTZ":
        pass
    elif mode == "RUF":
        if not neg and r > 0:
            qa = q + 1
    elif mode == "RDF":
        if neg and r > 0:
            qa = q + 1
    else:
        raise ValueError("未知舍入模式 " + str(mode))
    return -qa if neg else qa


def compute(n, ctx):
    w = int(n.get("w") or 1)
    signed = bool(n.get("signed"))
    p = ctx.inp("in")
    if p is None:
        raise ValueError("没有输入")
    v = ctx.val(p)
    sh = int(n.get("shift") or 0)
    md = n.get("mode") or "RNE"
    return {"raw": ctx.mod(do_rnd(v, sh, md), w), "w": w, "signed": signed,
            "info": ">>%d · %s" % (sh, md)}
