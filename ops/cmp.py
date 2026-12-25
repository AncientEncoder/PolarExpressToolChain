"""比较 CMP：eq/ne/lt/le/gt/ge，输出 1 位（0/1）。比较按各输入自己的 signed 解释。"""
NAME = "cmp"


def compute(n, ctx):
    pa = ctx.inp("a")
    if pa is None:
        raise ValueError("A 没有输入")
    pb = ctx.inp("b")
    a = ctx.val(pa)
    if pb is not None:
        b = ctx.val(pb)
    else:
        b = ctx.parse_operand(n.get("b", "0"))
    md = n.get("mode") or "eq"
    if md == "eq":
        r = a == b
        sym = "=="
    elif md == "ne":
        r = a != b
        sym = "!="
    elif md == "lt":
        r = a < b
        sym = "<"
    elif md == "le":
        r = a <= b
        sym = "<="
    elif md == "gt":
        r = a > b
        sym = ">"
    elif md == "ge":
        r = a >= b
        sym = ">="
    else:
        raise ValueError("未知比较模式 " + str(md))
    return {"raw": 1 if r else 0, "w": 1, "signed": False, "info": "a %s b" % sym}