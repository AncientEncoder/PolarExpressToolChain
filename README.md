# PolarExpressToolChain

<p align="center"><img src="logo.png" width="160" alt="PolarExpressToolChain"></p>

**验证用的 dbg 点计算链。** 画布上拖节点、连线，把一条数据通路从头算到尾——
**每个节点的值都摆出来，跟 DUT 的 dbg 点一个个对。**

> 场景：RM 是黑盒、只有 dbg 点能看；从输入到比对点要经过 A 操作、B 操作……
> 把这条链路在画布上画出来、用位宽/符号/饱和/舍入这些算子重算一遍，
> 就知道 RTL 的每一个地方算得对不对了。

![screenshot](shot.png)

## 跑

```
python server.py          # 默认 8765 端口
# 浏览器打开 http://127.0.0.1:8765/
```

Windows 直接双击 **`start.bat`**（会自动开浏览器）；Linux / macOS 用 `start.sh`。
换端口：`python server.py 9000`。只需要 Python 3 标准库，没有要编译的东西。

## 功能

- **画布**：拖标题栏移动节点、从 OUT 拖到 IN 连线、点线删除；
  鼠标中键拖画布；侧栏 `«` 收起/展开、右边缘可拖宽（状态存 localStorage）。
- **算子**（见下表）——改完算子刷新页面就生效，不用重启也不用编译。
- **批量算**：`导入 input 文件` → 底部结果表按拍列出**每个节点在每一拍的值**。
- **AI 识图生成**（可选）：填 OpenAI 兼容的 `base_url / sk- key / model`，选一张图
  （信号级算法结构图之类），让视觉模型直接生成节点图。
- 输入值可设进制（dec / hex / bin）、位宽、有无符号、名称。
- **撤销/重做**：侧栏按钮或 Ctrl+Z / Ctrl+Y；每次改动自动存 localStorage，刷新不丢。
- **保存/打开工程文件**：导出 `polar-workflow.json`，也能再读回来。

### 导入 input 文件：一个文件一个信号，一行一拍

- 文件名（去掉扩展名）= input 节点的**名称**（节点上可改名字，默认 in1、in2…）。
- 文件内容一行一个值，第 i 行就是第 i 拍。
- 可以一次选多个文件；**不用全都加载**，没导入的信号就用节点上填的值。
- 底部「批量结果」表：行 = 拍，列 = 节点，值 = 该拍算出来的结果（悬停看 hex/bin）。

### AI 识图生成（可选）

侧栏「AI 识图生成」里填：

| 字段 | 说明 |
|---|---|
| base_url | OpenAI 兼容的地址，到 `/v1` 这一层（会自动拼 `/chat/completions`）|
| API key | `sk-…`（红区私有部署的也行）|
| model | 模型名（要支持图片输入）|

提示词 `AI_SYSTEM_PROMPT` 已经写清了这个工具的全部节点类型、参数、端口和输出 JSON 格式，
并专门写了**信号级算法结构图**怎么读：REG/dff 打拍框跳过、`s16 Q1.15` → signed 16 位、
SAT → 饱和、SXT → 位宽扩展、SUM → 两路加法、`RND (x+1)>>1` → 加 1 再舍入、
valid/ready/ov_flag 之类的控制信号写进 notes。
请求走本地 `/api/ai`（服务端转发，避开 CORS）。不填 API 也完全能用。

## 算子（全部在 Python，一个算子一个文件）

| 类型 | 名称 | 参数 | 说明 |
|---|---|---|---|
| `input` | 输入值 | `w`, `signed`, `radix`, `value`, `name` | 可多个输入；无输入口 |
| `sat` | 饱和 SAT | `w`, `signed`, `sym` | 对称：±(2^(n−1)−1)；非对称：−2^(n−1)…2^(n−1)−1 |
| `rnd` | 舍入 | `w`, `signed`, `shift`, `mode` | RNE 就近取偶 / RNA 半值远离零 / RTZ 向零 / RUF 向 +∞ / RDF 向 −∞ |
| `twos` | 补码 | `w`, `signed`, `op` | `neg` 取负（补码） / `not` 按位取反 |
| `slice` | 截位 | `hi`, `lo`, `signed` | `[hi:lo]` 含两端、0 起；输出宽 = hi−lo+1 |
| `sm` | 原码 SM | `w`, `signed`, `mode` | `sm` 补码→原码（符号位+绝对值） / `oc` 反码 |
| `s2u` | 转无符号 | `w`, `signed`, `mode`, `signbits` | `mag` 取绝对值 / `trunc` 舍高位（留低 w 位） / `cutsign` 裁符号位（1 或 2 bit） |
| `ext` | 位宽扩展 | `w`, `signed`, `mode` | `sext` 符号扩展 / `zext` 零扩展 |
| `add` `sub` `mul` `div` | 加 / 减 / 乘 / 除 | `w`, `signed`, `b` | 两个输入口 `a`、`b`；`b` 没接线时用常数 `b`；除法向零截断 |
| `and` `or` `xor` | 与 / 或 / 异或 | `w`, `signed`, `b` | 按位运算；两个输入口 `a`、`b`；`b` 没接线时用常数 `b` |
| `shl` `shr` | 左移 / 逻辑右移 | `w`, `signed`, `sh` | `a << sh` / `a >> sh`（高位补 0） |

端口约定：单输入节点用 `toPort: "in"`，四则运算用 `"a"`（可选 `"b"`）；`from` 是源节点的 OUT。

### 加一个算子

1. 在 `ops/` 新建一个文件，写两样东西：

```python
NAME = "myop"                       # 跟 index.html DEFAULTS 里的 type 一致
def compute(n, ctx):                # n = 节点参数 dict；ctx = 上游结果 + 小工具
    p = ctx.inp("in")               # 上游记录 {raw, w, signed, ...}，没接就是 None
    if p is None:
        raise ValueError("没有输入")
    v = ctx.val(p)                  # 按 p 的 signed 把 raw 解释成整数
    return {"raw": ctx.mod(v + 1, n.get("w") or 1), "w": n.get("w") or 1,
            "signed": bool(n.get("signed")), "info": "+1"}
```

   `ctx` 有：`inp(port)`、`val(rec)`、`mod`、`mask`、`to_signed`、`parse_value`、`parse_operand`。
   公用小工具在 `ops/_util.py`。

2. 在 `index.html` 里加个入口：`DEFAULTS`（默认参数）、`TITLES`（显示名）、侧栏按钮、参数控件。

`engine.py` 是顶层：`load_ops()` 扫 `ops/*.py` 建注册表 → `eval_graph()` 拓扑排序 → 调各算子的
`compute()` → 组装成 `{raw, w, signed, value, hex, bin, ...}`。**加算子不用动它。**

## 目录

```
server.py            本地 HTTP：静态页面 + /api/eval + /api/ai
engine.py            顶层：加载 ops、拓扑排序、组装结果（也支持 stdin/stdout JSON CLI）
ops/                 一个算子一个文件（_util.py 公用小工具）
index.html           画布 UI（左侧栏、节点、连线、底部批量结果、AI 面板）
calc.js              JS 版计算（只在没开 server.py 时兜底用，新算子记得两边都加）
logo.svg / logo.png  标志
start.bat / start.sh 启动脚本
shot.png             截图
```

## 协议（留给脚本用）

`POST /api/eval`：`{"nodes":[...],"edges":[...]}` → `{"ok":true,"results":{"<id>":{raw,w,signed,value,info,hex,bin,unsigned} | {error}}}`

`python engine.py` 也接受同样的 JSON（stdin → stdout），方便别的程序直接调。
