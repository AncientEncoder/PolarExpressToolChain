"""状态机 FSM：按拍推进的状态寄存器

参数：
  n      状态数（2..16），状态编号 0 .. n-1
  init   初始状态
  next   每个状态的下一状态，逗号分隔，如 "1,2,3,0"（默认循环）
  w      状态值输出的位宽（默认 4）

输入口：cond0 .. cond{n-1} —— 在状态 i 时看 cond{i}：非 0 → 跳到 next[i]，否则保持。
输出：当前状态值（本拍开始时的状态）。下一状态由引擎记到结果的 fsm_state 里，批处理按拍带上。
"""
NAME = "fsm"


def _int(x, d=0):
    try:
        return int(str(x).strip())
    except Exception:
        return d


def state_count(n):
    return max(2, min(16, _int(n.get("n"), 2)))


def nexts(n):
    ns = state_count(n)
    parts = [p.strip() for p in str(n.get("next") or "").replace("，", ",").split(",")]
    out = []
    for i in range(ns):
        v = _int(parts[i], (i + 1) % ns) if i < len(parts) and parts[i] != "" else (i + 1) % ns
        out.append(v)
    return out


def init_state(n):
    ns = state_count(n)
    v = _int(n.get("init"), 0)
    if v < 0 or v >= ns:
        v = 0
    return v


def compute(n, ctx):
    cur = ctx.cur_state(init_state(n))
    return {"raw": cur, "w": int(n.get("w") or 4), "signed": False, "info": "state %d" % cur}


def step(n, res, incoming, cur):
    """在状态 cur 时，看 cond{cur} 是否非 0 → 跳 nexts[cur]，否则保持。返回下一状态。"""
    ns = state_count(n)
    if cur < 0 or cur >= ns:
        cur = init_state(n)
    src = incoming.get("cond" + str(cur))
    if src is None:
        return cur
    if isinstance(src, (tuple, list)):
        src = src[0] if src else None
    r = res.get(src)
    if not r or r.get("error"):
        return cur
    raw = r.get("raw", 0)
    if not isinstance(raw, int):
        raw = _int(raw, 0)
    w = int(r.get("w") or 1)
    v = raw
    if r.get("signed") and raw >= (1 << (w - 1)):
        v = raw - (1 << w)
    if v != 0:
        nxt = nexts(n)[cur]
        if 0 <= nxt < ns:
            return nxt
    return cur
