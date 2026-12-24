"""算子公用的小工具：位宽 / 符号 / 解析 / 格式化"""
from __future__ import annotations


def mod(v: int, w: int) -> int:
    return v & ((1 << w) - 1)


def to_signed(raw: int, w: int) -> int:
    return raw - (1 << w) if raw >= (1 << (w - 1)) else raw


def mask(w: int) -> int:
    return (1 << w) - 1


def parse_value(s, w: int, radix: str = "dec") -> int:
    """按 radix 解析一个值，返回 w 位的 raw（可带负号）"""
    s = str(s if s is not None else "").strip().replace("_", "")
    if s == "":
        raise ValueError("输入为空")
    neg = False
    if s[0] == "-":
        neg = True
        s = s[1:].strip()
    low = s.lower()
    try:
        if low.startswith("0x"):
            v = int(s, 16)
        elif low.startswith("0b"):
            v = int(s, 2)
        elif radix == "hex" and s and all(c in "0123456789abcdefABCDEF" for c in s):
            v = int(s, 16)
        elif radix == "bin" and s and all(c in "01" for c in s):
            v = int(s, 2)
        elif s.isdigit():
            v = int(s, 10)
        else:
            raise ValueError
    except ValueError:
        raise ValueError("看不懂的数：" + str(s))
    if neg:
        v = -v
    return mod(v, w)


def parse_operand(s) -> int:
    """算术节点的 B 常数：有符号整数（可负），不按位宽截断"""
    s = str(s if s is not None else "").strip().replace("_", "")
    if s == "":
        return 0
    neg = False
    if s[0] == "-":
        neg = True
        s = s[1:].strip()
    low = s.lower()
    if low.startswith("0x"):
        v = int(s, 16)
    elif low.startswith("0b"):
        v = int(s, 2)
    elif s.isdigit():
        v = int(s, 10)
    else:
        raise ValueError("看不懂的操作数：" + str(s))
    return -v if neg else v


def fmt(raw: int, w: int) -> dict:
    raw = mod(raw, w)
    hexs = "0x" + format(raw, "X").zfill((w + 3) // 4)
    bins = format(raw, "b").zfill(w)
    bins = " ".join(bins[i:i + 4] for i in range(0, len(bins), 4))
    return {"hex": hexs, "bin": bins, "unsigned": str(raw), "signed": str(to_signed(raw, w))}
