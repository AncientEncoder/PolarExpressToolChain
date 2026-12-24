"""PolarExpressToolChain 算子包：一个算子一个文件。

每个算子文件导出：
    NAME = 节点类型字符串（和 index.html 的 DEFAULTS 里 type 一致）
    compute(n, ctx) -> {"raw": int, "w": int, "signed": bool, "info": str}

ctx 提供：
    ctx.inp(port)        上游节点结果（没接 / 上游出错 → None）
    ctx.val(rec)         按 rec 的 signed 把 raw 解释成整数
    ctx.parse_value(...) / ctx.parse_operand(...) / ctx.mod / ctx.to_signed / ctx.mask
"""
