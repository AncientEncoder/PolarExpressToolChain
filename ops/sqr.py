"""平方 SQR：a²，默认全精度（输出位宽 = 2 × 输入位宽，符号跟输入）"""
NAME = "sqr"


def compute(n, ctx):
    p = ctx.inp("in")
    if p is None:
        raise ValueError("没有输入")
    a = ctx.val(p)
    if n.get("autoW", True) is not False:
        # 全精度：w 位有/无符号数乘自己，2w 位一定装得下
        w = 2 * int(p["w"])
        signed = bool(p["signed"])
    else:
        # 手动位宽：按用户指定的 w / signed 截断
        w = int(n.get("w") or 1)
        signed = bool(n.get("signed"))
    return {"raw": ctx.mod(a * a, w), "w": w, "signed": signed, "info": "a²"}
