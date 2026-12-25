# PolarExpressToolChain

<p align="center"><img src="logo.png" width="150" alt="PolarExpressToolChain"></p>

**中文** | [English](README.en.md) | [Русский](README.ru.md)

**验证用的 dbg 点计算链 —— 把数据通路画出来，一步一步算给你看。**

> 「不是 DUT 算错了，就是 RM 有问题」——这个工具帮你把这句话变成一句有证据的话。

![screenshot](shot.png)

---

## 这是干什么的

芯片验证里，一次比对 fail 之后最费时间的事，是判断**问题在 DUT 还是 RM**。

RM 经常是个黑盒——中间看不到，只有几个 dbg 点能采。而从入口到比对点，中间要经过一串运算：
饱和（SAT）、舍入（RND）、位宽扩展 / 截断、补码取负、有符号 / 无符号转换……
尤其是定点数里的 SAT、RND、补码这些，手算一遍很难，写脚本又每次都重写。

**PolarExpressToolChain 把这串运算变成一张可以拖的图：**

1. 在画布上把这条数据通路画出来——一格就是一个算子，连线就是信号；
2. 给它输入值（手填，或者按「一个信号一个文件、一行一拍」批量导入）；
3. 它从入口开始按顺序算，**把每个节点的值都摆出来**（十进制 / 十六进制 / 二进制）；
4. 你拿 DUT 的 dbg 点值逐个对：**从哪一级开始对不上，问题就在那一级**。

每个节点都是一个单纯的、可解释的函数——这相当于一条**看得见每一步的手机器**（golden model）。

另外（可选）：填一个 OpenAI 兼容的 API，丢一张**信号级算法结构图**进去，
它能把框图翻译成节点图，省得手画。

---

## 快速开始

```
python server.py          # 默认 8765 端口
# 浏览器打开 http://127.0.0.1:8765/
```

- Windows 直接双击 **`start.bat`**（自动开浏览器）
- Linux / macOS：`./start.sh`（或 `python3 server.py`）
- 换端口：`python server.py 9000`

只需 Python 3 标准库，**没有要编译的东西**。

---

## 画布上怎么玩

- **拖**：按住节点标题栏拖；鼠标中键按住拖动画布。
- **连**：从节点的 `OUT` 拖到别的节点的输入口（`IN`，四则/位运算有 `A`、`B` 两个口）。
  点一下连线就删掉。
- **改参数**：位宽、有无符号、饱和类型、舍入模式…… 改完立刻重算。
- **侧栏**：`«` 收起 / 展开；右边缘可以拖动调宽（120~420px）；这些状态存 localStorage。
- **撤销 / 重做**：侧栏按钮，或 Ctrl+Z / Ctrl+Y。
- **自动保存**：每次改动自动存 localStorage，刷新不丢。
- **浅色主题**：侧栏顶部 ☀/🌙 切换（存 localStorage）。
- **保存 / 打开工程文件**：导出 `polar-workflow.json`，也可以再读回来。
- **导出 RM.py**：把当前图（含用到的算子源码）导成一个自包含的 Python 参考模型——`python rm.py` 直接跑，`echo {"in1":"100"} | python rm.py` 可以覆盖输入值。
- 侧栏的按钮可以加节点；「示例」载入一条演示链路；「清空」清空画布。
- 每个节点下面显示：**十进制值**、**十六进制**、**二进制**；鼠标悬停还能看到 hex/bin。

---

## 一个例子

「示例」载入的是这条链路：

```
输入 in1 (24bit, signed)  值 = -123456
   │
   ▼
舍入：右移 8 位，就近取偶（五成双）   →  -482   (0xFFFE1E)
   │
   ▼
饱和 SAT：16bit signed 对称饱和       →  -482   (0xFE1E)   未饱和
   │
   ▼
补码：取负（补码）                      →   482   (0x01E2)
```

每一步的值都摊开给你看。如果 DUT 在 SAT 那一级的 dbg 值是 `0xFFFE` 而不是 `0xFE1E`，
你马上知道问题从那一级开始——前面的 RND 是对的，后面的也不用看了。

---

## 算子表

记：`w` = 位宽；`signed` = 有符号（按补码解释）；未标 `signed` 的也是独立参数。
每个算子文件在 `ops/` 下，一个算子一个文件。

| 类型 | 名称 | 参数 | 口径 |
|---|---|---|---|
| `input` | 输入值 | `w`, `signed`, `radix`(dec/hex/bin), `value`, `name` | 可多个输入；没有输入口，只有 OUT |
| `sat` | 饱和 SAT | `w`, `signed`, `sym` | 有符号对称：±(2^(w−1)−1)；有符号非对称：−2^(w−1) … 2^(w−1)−1；无符号：0 … 2^w−1 |
| `rnd` | 舍入 | `w`, `signed`, `shift`, `mode` | 右移 `shift` 位后舍入。`RNE` 就近取偶（五成双）/ `RNA` 半值远离零 / `RTZ` 向零截断 / `RUF` 向 +∞ / `RDF` 向 −∞ |
| `twos` | 补码 | `w`, `signed`, `op` | `neg`：取负（−raw mod 2^w）/ `not`：按位取反 |
| `slice` | 截位 | `hi`, `lo`, `signed` | 取 `[hi:lo]`（含两端，0 起），输出宽 = hi−lo+1：`(raw >> lo) & mask(hi−lo+1)` |
| `sm` | 原码 SM | `w`, `signed`, `mode` | `sm`：补码→原码（符号位 + 绝对值）；`oc`：反码。最小负数 −2^(w−1) 表示不了，会报错 |
| `s2u` | 转无符号 | `w`, `signed`, `mode`, `signbits` | `mag`：取绝对值 \|v\|；`trunc`：舍高位，留低 w 位；`cutsign`：裁剪最高 signbits（1 或 2）位，位宽自动 = 输入宽 − signbits |
| `ext` | 位宽扩展 | `w`, `signed`, `mode` | `sext` 符号扩展：按有符号读，再写成 w 位补码；`zext` 零扩展：高位补 0 |
| `add` `sub` `mul` `div` | 加 / 减 / 乘 / 除 | `w`, `signed`, `b` | 整数运算后 mod 2^w；除法**向零截断**；除 0 报错。两个输入口 `a`、`b`；`b` 没接线时用常数 `b` |
| `sqr` | 平方 SQR | `autoW`（默认 true）, `w`, `signed` | 单输入口 `in`：`a²`。**默认全精度**：输出位宽 = 2 × 输入位宽，符号跟输入，不截断；`autoW: false` 时才用 `w`/`signed` 手动截断 |
| `sqrt` | 开根 SQRT | `autoW`（默认 true）, `w`, `signed` | 单输入口 `in`：`⌊√a⌋`（整数向下取整）；`a < 0` 报错。**默认自动位宽**：输出刚好装得下，不截断；`autoW: false` 时才用 `w`/`signed` 手动截断 |
| `and` `or` `xor` | 与 / 或 / 异或 | `w`, `signed`, `b` | 按位运算；两个输入口 `a`、`b`，`b` 没接线用常数 |
| `shl` `shr` | 左移 / 逻辑右移 | `w`, `signed`, `sh` | `a << sh` / `a >> sh`（高位补 0） |
| `config` | 配置 | `w`, `signed`, `radix`, `value`, `name` | 一直生效的常量（不参与批量导入的按拍变化） |
| `cmp` | 比较 | `mode`(eq/ne/lt/le/gt/ge), `b` | 输入 `a`、`b`，输出 1 位 0/1；`b` 没接线用常数 |
| `mux` | 多路选择 | `ch`(2..8), `w`, `signed` | 输入 `sel`、`d0`…`d{ch-1}`，输出选中的通道 |
| `if` | 条件 | `w`, `signed` | 输入 `cond`（非 0 为真）、`then`、`else` |
| `output` | 输出 | `name` | 探针：透传输入；导出 RM 时写 `dbg/<name>.txt`，时延用 config 的 `<name>_dly` |
| `fsm` | 状态机 | `n`(状态数 2..16), `init`, `next`(逗号分隔的下一状态), `w` | 输入口 `cond0..cond{n-1}`：在状态 i 时 cond{i} 非 0 → 跳 next[i]，否则保持。按拍推进（批处理每一拍带状态） |

平方和开根都是**整数运算**，默认全位宽、不截断；要截断时在节点上取消勾选「自动位宽」（或工程 JSON 里写 `"autoW": false` 并填 `w`/`signed`）。自动位宽：`sqr` = 2 × 输入位宽；`sqrt` 无符号输入 = ⌈w/2⌉，有符号输入 = ⌊w/2⌋ + 1（符号跟输入）。开根只返回整数部分，不自动补小数位；Q 格式要开根时，先用 `shl` 把被开方数左移 `2n` 位（`n` 是小数位），再开根，结果就还是同样的 Q 格式。

**端口约定**：单输入节点用 `toPort: "in"`；两输入节点用 `"a"`（可选 `"b"`）；`from` 都是源节点的 OUT。
一个输入口最多接一条线；input 节点不能有入边。

### 加一个算子

1. 在 `ops/` 新建一个文件，比如 `ops/myop.py`：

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

2. 在 `index.html` 加个入口：`DEFAULTS`（默认参数）、`TITLES`（显示名）、侧栏按钮、参数控件。

`engine.py` 是顶层：`load_ops()` 扫 `ops/*.py` 建注册表 → `eval_graph()` 拓扑排序 →
调各算子的 `compute()` → 组装成 `{raw, w, signed, value, hex, bin, ...}`。**加算子不用动它。**
改完刷新页面就生效，不用重启、不用编译。

---

## 批量算：一个文件一个信号，一行一拍

这是给一整段波形用的（比如把 DUT 某个 dbg 点几十拍的采样拉出来）。

- **一个文件 = 一个信号**，文件名（去掉扩展名）要和 input 节点的**名字**对上
  （节点上可以改名，默认是 `in1`、`in2`…）。
- 文件里**一行一个值，一行就是一拍**。值支持十进制、`0x…`、`0b…`。
- 点「导入 input 文件」可以一次选多个文件；**不用全都加载**，没导入的信号还是用节点上填的值。
- 底部「批量结果」表：**行 = 拍，列 = 节点**，格子里就是这一拍该节点的值（悬停看 hex/bin）。
- 改了节点参数或连线，表会自动重算。
- 整批一次算完（`/api/eval-batch`，一个 Python 子进程）——几百拍也很快；「导出 CSV」把整张表存下来。
- 画布缩放：Ctrl+滚轮、顶部 − ＋、「适应」按钮（适应会把所有节点缩到能看全）。
- 自定义算子可以「导出算子库 / 导入算子库」JSON；工程文件里也会带上 customOps；导出 RM 包附一份 `main/custom_ops.json`。
- 界面切换成英文/俄文时，engine 的报错也一起翻译。

举例：`in1.txt`

```
100
200
300
```

→ 表格里就有 3 拍，每拍把整条链的每个节点的值列出来。

---

## AI 识图生成（可选）

侧栏最下面「AI 识图生成（可选）」：

| 字段 | 填什么 |
|---|---|
| base_url | OpenAI 兼容的地址（到 `/v1` 这一层，程序会自动拼 `/chat/completions`）|
| API key | `sk-…`，红区私有部署的也行 |
| model | 支持图片输入的模型名 |

选一张图（比如**信号级算法结构图**：一堆方框 + 箭头，框上标着位宽、Q 格式），点「生成工作流」，
模型会吐出 nodes/edges JSON，直接摆到画布上。

**提示词（`AI_SYSTEM_PROMPT`）已经教过模型怎么读这类图：**

- 方框 = 运算，按箭头从左到右连；箭头上的字是信号名 / 格式（`a_ext s32 Q1.31` 之类）
- 写着 `REG` / `dff 寄存` / `输入寄存` / `输出寄存` 的框只是打一拍、不改数值 → 不建节点，直通
- `s16 Q1.15` → signed、16 位；`s32 Q1.31` → signed、32 位；`u1` → unsigned 1 位（控制信号，一般忽略）
- `SAT16` / `SAT32` / `clamp(x)` → 饱和节点（对称与否看标注）
- `SXT 16位→32位` → 位宽扩展 `ext`（sext）；`ZXT` → zext
- `SUM / ADD (a_ext + b_ext)` → add 节点，A、B 两个输入口分别接
- `RND (x+1)>>1` → 加 1 再舍入（rnd，shift=1）
- `out_valid` / `out_ready` / `ov_flag` 这类控制、握手、溢出标志 → 不建节点，写进 `notes`
- `clk` / `rst_n` → 忽略

请求走本地 `/api/ai`（服务端转发，避开浏览器的 CORS 限制）。
**不填 API 也完全能用**——这只是个可选的省事功能。

---

## 目录

```
server.py             本地 HTTP：静态页面 + /api/eval + /api/ai（AI 转发）
engine.py             顶层：加载 ops、拓扑排序、组装结果（也支持 stdin/stdout JSON CLI）
ops/                  一个算子一个文件（_util.py 公用小工具）
index.html            画布 UI：侧栏、节点、连线、底部批量结果、AI 面板
calc.js               JS 版计算（只在没开 server.py 时兜底用；新算子记得两边都加）
logo.svg / logo.png   标志
start.bat / start.sh  启动脚本
shot.png              截图
```

## 协议（给脚本用）

`POST /api/eval`
→ 请求 `{"nodes":[...],"edges":[...]}`
→ 响应 `{"ok":true,"results":{"<id>":{"raw":"…","w":16,"signed":true,"value":"…","info":"…","hex":"0x…","bin":"…","unsigned":"…"} | {"error":"…"}}}`

`POST /api/ai`：`{"base","key","model","system","text","image"}` → `{"ok":true,"content":"…"}`

命令行：`python engine.py` 也从 stdin 读同样的 JSON、往 stdout 写结果，方便别的脚本直接调。

## 一点提醒

- 这个工具只做**纯组合的计算链**，没有状态机、时钟、寄存器的时序概念——`REG` 直接当透传。
- 它算的是你画的这条链。图没画对，结论自然也不对，所以**节点参数（位宽、有无符号、饱和类型）
  要和你验证的那个设计口径一致**。
- 不认识的运算不要硬凑——先用现有算子组合、或者照「加一个算子」自己加一个。

## License

**MIT-NC** = MIT License, **No-Claude** —— 标准 MIT 许可，外加一条：Claude（Anthropic 的 AI）不得使用、复制、修改、分发本软件。全文见 [LICENSE](LICENSE)。

## 导出 RM 包（给 RM 用的运行时目录）

侧栏「导出 RM 包」→ 下载 `PolarExpressRM.zip`，解压后：

```
PolarExpressRM/
  main/rm.py          # 参考模型（自包含）
  main/config.txt     # 配置信号 + 输出时延
  input/<信号名>.txt   # 一个文件一个信号，一行一拍（导出时把已导入的信号带上）
  dbg/<输出名>.txt     # 运行后生成，一个输出节点一个文件
```

`main/config.txt` 每行一条 `名称:值`：

```
cfg1:100        # config 节点的值（一直生效）
out1_dly:2      # 输出节点 out1 的时延（拍）
```

运行 `python main/rm.py`：读 input 的每一行作为一拍，按 config 覆盖 config 节点，算完把每个 output 节点的值写到 `dbg/<输出名>.txt`（一行一拍；时延 dly 表示整体后移 dly 拍，前面补 0）。

## 自定义算子（打包）

侧栏分成「基础算子 / 自定义算子 / 工程 · 批量」三个可折叠分组。
把当前图打包成一个可以反复用的节点：在「自定义算子」里填「算子名」（比如 `myfilter`）→ 点「打包当前图为算子」。

- 要求：当前图正好有一个 `output` 节点（它就是自定义算子的输出）；所有 `input` 节点变成这个节点的输入口（端口名 = input 的名字）。`config` 节点留在里面当常量。
- 存在 localStorage 的 `petc.customOps` 里——**不写进 `ops/`，不污染基础算子**。侧栏「自定义算子」里点一下就放一个节点到画布；✎ 把它的图载回画布编辑（改完填回同一个名字再打包就覆盖原算子）；✕ 删除（已放在画布上的不受影响）。
- 打包后的节点就是普通节点：连线、批量、导出 RM 都能用（导出的 rm.py 会把子图和用到的算子一起内联）。
- 小限制：子图里的状态机不跨拍保留状态（纯组合的滤波器之类没问题）。


## 最近新增（v1.2）

- **工作区页签**：顶部栏是一排画布页签（各自独立，存 localStorage）；「＋ 新工作区」把当前画布复制成新工作区；✕ 删除；点 ✎ 编辑自定义算子会开一个「xxx 算子」页签。
- **顶部栏**：工作区名可改（跟工程文件一起存）＋ 节点/连线计数 ＋ 缩放控制 ＋ `?` 帮助。
- **画布缩放**：Ctrl+滚轮（以鼠标为中心）、顶部 − ＋、「适应」。缩放后连线/拖动/框选坐标都对。
- **框选**：左键空白处拖动；Shift 追加；Delete / Backspace 删除选中；Ctrl+C / Ctrl+V 复制粘贴（带选区内连线，+30px 递增偏移）。
- **右键拖动画布**；框选后右键菜单：保存为自定义算子… / 删除选中 / 取消选择。
- **自定义算子**：打包整张图或框选子图（正好一个 output、至少一个 input）；✎ 在独立页签里编辑，保存同名时自动更新所有引用它的节点；算子库可导出/导入 JSON；工程文件和 RM 包（`main/custom_ops.json`）里都带上。
- **状态机**：fsm 节点上有「状态表…」按钮——按状态逐行的表格编辑下一状态（★ 是初始状态）。
- **批量**：整批一个请求（`/api/eval-batch`）；「导出 CSV」；底部栏按数值搜索；批量导入也进撤销快照。
- **撤销/重做**：现在也覆盖自定义算子库、工作区切换/新建/删除，最多 100 步。
- **帮助**：顶部 `?` 按钮列出操作与快捷键（三语）。
- **性能**：server 保持一个常驻 Python 计算 worker（大约 7ms 一次单拍计算）；ops 文件改动会自动重启它。

- **多输出节点**：`split` 拆分——`at` 位切开，`hi` / `lo` 两个 OUT；连边要带 `fromPort`（默认 `out`）。
- **批量波形**：底部「波形」按钮看每拍的阶梯波形；「导出 VCD」。
- **导出图片 PNG**（html2canvas 渲染，按节点包围盒裁）＋「分享链接」（`#g=…`，打开就还原这张图）。
- **模板库**：内置 5 个模板（舍入链 / 状态机 / MUX+IF / 拆分 / 平方开根）+「当前图存为模板」。
- **AI 支持文字**：不用传图，贴一段规格文字也能生成工作流。
