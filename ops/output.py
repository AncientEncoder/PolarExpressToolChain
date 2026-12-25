"""输出 OUTPUT：把值送到输出端（导出的 RM 写 dbg/<name>.txt；延迟在 config.txt 里用 <name>_dly 配）"""
NAME = "output"


def compute(n, ctx):
    p = ctx.inp("in")
    if p is None:
        raise ValueError("没有输入")
    return {"raw": p["raw"], "w": p["w"], "signed": p["signed"], "info": "out"}