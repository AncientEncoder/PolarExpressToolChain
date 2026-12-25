"""常驻计算 worker：从 stdin 逐行读 JSON，往 stdout 写一行结果 JSON。

请求：{"nodes", "edges", "state"}（单次）或 {"nodes", "edges", "rows"}（整批）
响应：{"ok": true, "results": ...} 或 {"ok": false, "error": ...}

server.py 会保持一个这样的子进程，省掉每次请求都要重新启动 Python 的开销。
"""
import json
import os
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

import engine  # noqa: E402


def _handle(data):
    if "rows" in data:
        return engine.eval_batch(data.get("nodes", []), data.get("edges", []), data.get("rows", []))
    return engine.eval_graph(data.get("nodes", []), data.get("edges", []), data.get("state"))


def main():
    try:
        sys.stdin.reconfigure(encoding="utf-8")
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:  # noqa: BLE001
        pass
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            out = {"ok": True, "results": _handle(json.loads(line))}
        except Exception as ex:  # noqa: BLE001
            out = {"ok": False, "error": str(ex)}
        sys.stdout.write(json.dumps(out, ensure_ascii=False) + "\n")
        sys.stdout.flush()


if __name__ == "__main__":
    main()
