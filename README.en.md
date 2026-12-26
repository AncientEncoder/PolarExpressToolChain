# PolarExpressToolChain

<p align="center"><img src="logo.png" width="150" alt="PolarExpressToolChain"></p>

**中文** | [English](README.en.md) | [Русский](README.ru.md)

**A dbg-point calculation chain for verification — draw the datapath, and it computes every step for you.**

> "Either the DUT is wrong, or the RM is." — this tool turns that sentence into one with evidence.

![screenshot](shot.png)

## What is it for

In chip verification, the most time-consuming part after a compare failure is deciding
**whether the problem is in the DUT or in the RM**.

The RM is often a black box — you only get a few dbg points. Between the input and the
compare point there is a chain of operations: saturation (SAT), rounding (RND), width
extension / truncation, two's-complement negation, signed/unsigned conversion...
Doing these by hand (especially fixed-point SAT, RND and two's complement) is painful,
and writing a throwaway script every time is no better.

**PolarExpressToolChain turns that chain into a graph you can drag around:**

1. Draw the datapath on the canvas — one node per operator, wires are signals.
2. Give it input values (type them in, or bulk-import per-signal files, one line per cycle).
3. It evaluates the graph from the input onward and **shows every node's value**
   (decimal / hex / binary).
4. Compare against the DUT dbg points one by one: **the first node that disagrees tells you
   where the bug starts.**

Every node is a plain, explainable function — a golden model you can look inside.

Optional: give it an OpenAI-compatible API and feed it a **signal-level algorithm diagram**;
it will turn the block diagram into a node graph for you.

## Run

```
python server.py          # default port 8765
# open http://127.0.0.1:8765/
```

- Windows: double-click **`start.bat`** (opens the browser automatically)
- Linux / macOS: `./start.sh` (or `python3 server.py`)
- Another port: `python server.py 9000`

Only the Python 3 standard library — nothing to compile.

## On the canvas

- **Drag** a node by its header; **middle-button drag** pans the canvas.
- **Connect** from a node's `OUT` to another node's input port (`IN`; binary ops have `A` and `B`).
  Click a wire to delete it.
- **Parameters**: width, signed, saturation kind, rounding mode… recomputed immediately.
- **Sidebar**: `«` collapses/expands; drag its right edge to resize (120–420px); saved in localStorage.
- **Undo / redo**: buttons or Ctrl+Z / Ctrl+Y.
- **Autosave** to localStorage (survives refresh); **Save / Open project** as `polar-workflow.json`.
- **Light theme**: ☀/🌙 toggle at the top of the sidebar (saved in localStorage).
- **Export RM.py**: exports the current graph (with the operator sources inlined) as a self-contained Python reference model — run `python rm.py`, or override inputs with `echo {"in1":"100"} | python rm.py`.
- Each node shows **decimal**, **hex** and **binary**; hover for hex/bin.
- Language switch (中文 / English / Русский) at the top of the sidebar.

## An example

The demo loads:

```
input in1 (24-bit signed) = -123456
  → Round: shift right 8, round-half-to-even   →  -482   (0xFFFE1E)
  → Saturate SAT: 16-bit signed, symmetric     →  -482   (0xFE1E)   not saturated
  → Two's complement: negate                   →   482   (0x01E2)
```

If the DUT dbg point at the SAT stage is `0xFFFE` instead of `0xFE1E`, you immediately know the
bug starts there.

## Operators (`ops/` — one file per operator)

| type | name | parameters | rule |
|---|---|---|---|
| `input` | input value | `w`, `signed`, `radix`(dec/hex/bin), `value`, `name` | no input port, OUT only. The node's "Delay" field (`<name>_dly` config) shifts imported samples by dly cycles, zero-padding the front |
| `sat` | saturation | `w`, `signed`, `sym` | signed symmetric: ±(2^(w−1)−1); signed asymmetric: −2^(w−1)…2^(w−1)−1; unsigned: 0…2^w−1 |
| `rnd` | rounding | `w`, `signed`, `shift`, `mode` | RNE / RNA / RTZ / RUF / RDF |
| `twos` | two's complement | `w`, `signed`, `op` | `neg` negate (−raw mod 2^w) / `not` bitwise NOT |
| `slice` | bit slice | `hi`, `lo`, `signed` | `[hi:lo]` inclusive, 0-based; out width = hi−lo+1 |
| `sm` | sign-magnitude | `w`, `signed`, `mode` | `sm` two's complement → sign-magnitude; `oc` ones' complement |
| `s2u` | to unsigned | `w`, `signed`, `mode`, `signbits` | `mag` \|v\| / `trunc` keep low w bits / `cutsign` drop top 1 or 2 sign bits |
| `ext` | width extend | `w`, `signed`, `mode` | `sext` sign-extend / `zext` zero-extend |
| `add` `sub` `mul` `div` | + − × ÷ | `w`, `signed`, `b` | two input ports `a`/`b`; `b` falls back to constant `b`; division truncates toward zero |
| `sqr` | square SQR | `autoW` (default true), `w`, `signed` | single input port `in`: `a²`. **Full precision by default**: output width = 2 × input width, signedness follows the input, no truncation; `w`/`signed` only apply when `autoW: false` |
| `sqrt` | square root SQRT | `autoW` (default true), `w`, `signed` | single input port `in`: `⌊√a⌋` (integer floor); `a < 0` is an error. **Auto width by default**: just enough bits, no truncation; `w`/`signed` only apply when `autoW: false` |
| `and` `or` `xor` | bitwise | `w`, `signed`, `b` | two input ports `a`/`b`, constant fallback |
| `shl` `shr` | shift left / logical right | `w`, `signed`, `sh` | `a << sh` / `a >> sh` |
| `config` | config | `w`, `signed`, `radix`, `value`, `name` | a constant that always applies (not swept by batch import) |
| `cmp` | compare | `mode`(eq/ne/lt/le/gt/ge), `b` | inputs `a`, `b`; output 1-bit 0/1; `b` falls back to constant |
| `mux` | multiplexer | `ch`(2..8), `w`, `signed` | inputs `sel`, `d0`…`d{ch-1}`; outputs the selected channel |
| `if` | conditional | `w`, `signed` | inputs `cond` (non-zero = true), `then`, `else` |
| `output` | output probe | `name` | passes its input through; the node's "Delay" field (`<name>_dly` config) shifts the result by dly cycles and zero-pads the front. Applies to exported RM and the UI batch table / CSV / waveform / VCD |
| `fsm` | state machine | `n`(2..16 states), `init`, `next`(comma-separated next states), `w` | inputs `cond0..cond{n-1}`: in state i, cond{i} non-zero → next[i], else stay. Advances cycle by cycle |

Square and square root are **integer operations** with full-width results by default. To truncate, untick "Auto width" on the node (or set `"autoW": false` in the project JSON with `w`/`signed`). Auto width: `sqr` = 2 × input width; `sqrt` = ⌈w/2⌉ for unsigned input, ⌊w/2⌋ + 1 for signed input (signedness follows the input). `sqrt` returns only the integer part and does not add fractional bits; to take the square root of a Q-format value, first `shl` the radicand left by `2n` bits (`n` = number of fractional bits), then apply `sqrt`; the result keeps the same Q format.

Ports: single-input ops use `toPort: "in"`; binary ops use `"a"` (optionally `"b"`); `from` is the
source's OUT. One edge per input port; an input node cannot have incoming edges.

### Adding an operator

Create `ops/myop.py`:

```python
NAME = "myop"
def compute(n, ctx):
    p = ctx.inp("in")
    if p is None:
        raise ValueError("no input")
    v = ctx.val(p)
    return {"raw": ctx.mod(v + 1, n.get("w") or 1), "w": n.get("w") or 1,
            "signed": bool(n.get("signed")), "info": "+1"}
```

then add a UI entry in `index.html` (`DEFAULTS`, `TITLES`, button, params).

`engine.py` is the top level: `load_ops()` scans `ops/*.py`, `eval_graph()` topologically sorts
and calls `compute()`. Reload the page to pick up changes — no restart, no compile.

## Batch: one file per signal, one line per cycle

- **one file = one signal**; the filename (without extension) must equal the input node's **name**
  (renameable, default `in1`, `in2`…).
- **one line per value, one line per cycle** (decimal / `0x…` / `0b…`).
- Choose several files at once; **not all signals need to be loaded** (unloaded ones keep the node value).
- Bottom **Batch results** table: rows = cycles, columns = nodes; hover shows hex/bin;
  recomputed when the graph changes.

## AI from image (optional)

Sidebar → "AI from image" → `base_url` (OpenAI-compatible, up to `/v1`), `sk-…` key, `model` (vision-capable).
Pick an image (e.g. a **signal-level algorithm diagram**) → "Generate workflow".

`AI_SYSTEM_PROMPT` already teaches the model the node schema and how to read these diagrams:
REG/dff boxes are pass-through, `s16 Q1.15` → signed 16-bit, SAT → saturate, SXT → sign-extend,
SUM → add, `RND (x+1)>>1` → add then round, control signals (valid/ready/ov_flag) go to `notes`.

Requests go through the local `/api/ai` (server-side, avoids CORS). Works fine without an API.

## Layout

```
server.py             local HTTP: static page + /api/eval + /api/ai
engine.py             top level: load ops, topological sort, assemble results (stdin/stdout JSON CLI too)
ops/                  one file per operator (_util.py = shared helpers)
index.html            canvas UI
calc.js               JS fallback evaluator (only when server.py is not running)
logo.svg / logo.png   logo
start.bat / start.sh  launchers
```

## License

**MIT-NC** = MIT License, **No-Claude**. See [LICENSE](LICENSE).

## Export RM package

Sidebar → "Export RM package" → `PolarExpressRM.zip`:

```
PolarExpressRM/
  main/rm.py           self-contained RM
  main/config.txt      config signals + output delays
  input/<signal>.txt   one file per signal, one value per line (loaded signals included)
  dbg/<output>.txt     created by running; one file per output node
```

`main/config.txt`: one `name:value` per line — `cfg1:100` (config node value), `out1_dly:2` (delay in cycles for output `out1`), `pad_start:0` (head fill for delay cycles), `pad_end:0` (tail fill after a shorter input file ends).
Run `python main/rm.py`: each input line is a cycle; outputs are written to `dbg/<name>.txt`. `<input>_dly` shifts the input samples by dly cycles (filled with `pad_start`) before evaluation; `<output>_dly` shifts the result likewise. A short input file is tail-filled with `pad_end` (no longer holding the last sample); inputs without a file keep their canvas `value` for all cycles. The same configs apply to the UI batch table, CSV, waveform and VCD; the Delay field on input / output nodes edits that config node directly.

## Custom operator (pack)

The sidebar operators are grouped into collapsible sections: Input / Output, Arithmetic, Fixed-point / Width, Bitwise / Shift, Control / State — plus Custom operators / Project · batch.
Put a name in "Operator name" (e.g. `myfilter`) then click "Pack graph as operator".

- Needs exactly one `output` node (the operator's output); every `input` node becomes an input port (port name = input name). `config` nodes stay inside as constants.
- Stored in localStorage under `petc.customOps` — **not written into `ops/`, base operators stay clean**. Click an entry to add a node; ✎ loads its graph back into the canvas for editing (re-pack with the same name to overwrite); ✕ deletes it.
- Works like any other node: wiring, batch, RM export (exported rm.py inlines the subgraph and the operators it uses).
- Limitation: a state machine inside a packed subgraph does not keep state across cycles.


## What's new (v1.2)

- **Workspace tabs**: the top bar is a row of canvas tabs (independent, stored in localStorage). "＋ New workspace" clones the current canvas into a new tab; ✕ deletes it. Editing a custom operator (✎) opens its own "<name> 算子" tab.
- **Top bar**: editable workspace name (saved with the project file) + node/wire counts + zoom controls + `?` help.
- **Zoom**: Ctrl+wheel (centred on the cursor), top-bar − ＋, Fit. Wires/dragging/box-selection coordinates stay correct while zoomed.
- **Box select**: left-drag on empty canvas, Shift adds; Delete / Backspace removes; Ctrl+C / Ctrl+V copies/pastes selected nodes with their internal wires (+30px cascade).
- **Right-drag pans** the canvas; right-click after a box selection opens a menu: save as custom operator / delete selected / clear selection.
- **Custom operators**: pack the whole graph or the current selection (exactly one output, at least one input); ✎ edits it in its own workspace tab; saving under the same name updates every node that references it; export/import the operator library as JSON; included in project files and the RM package (`main/custom_ops.json`).
- **FSM**: the "状态表…" button on an fsm node opens a per-state table editor for the next states (★ = initial).
- **Batch**: one request for the whole batch (`/api/eval-batch`); "Export CSV"; value search box in the bottom bar; batch imports are part of undo snapshots.
- **Undo/redo** now also covers the custom operator library and workspace switch/new/delete (100 steps).
- **Help**: `?` in the top bar lists all gestures and shortcuts (translated).
- **Performance**: the server keeps one persistent Python eval worker (~7 ms per single evaluation); it restarts automatically when ops files change.

- **Multi-output nodes**: `split` cuts a value at bit `at` into `hi` / `lo` outputs; edges carry `fromPort` (default `out`).
- **Batch waveform**: bottom-bar "Waveform" shows a step waveform per cycle; "Export VCD".
- **Export PNG** (rendered by html2canvas, cropped to the nodes' bounding box) and **Share link** (`#g=…` restores the graph on open).
- **Template library**: 5 built-in templates (round chain / FSM / MUX+IF / split / sqr→sqrt) + "Save graph as template".
- **AI text input**: paste a spec text instead of an image.

## Recent (v1.3.1)

- **Multi-input nodes grow vertically**: mux gets taller as channels increase so ports no longer overlap (also fsm and custom-operator inputs).
- **UI applies `_dly`**: output delays now take effect in the batch table, CSV, waveform and VCD (zero-padded at the front), matching the exported RM package; the output node shows `dly = n`.
- **RM package keeps configured delays**: `<output>_dly` set by a config node is written to `main/config.txt` instead of being overwritten by `_dly:0`.
- **Sidebar categories**: Input / Output, Arithmetic, Fixed-point / Width, Bitwise / Shift, Control / State.

## Recent (v1.3.2)

- **Editable Delay on input / output nodes**: typing a value creates or updates the config node `<name>_dly` (renaming the node renames the config too) instead of only showing it.
- **Input dly**: imported input samples are shifted by dly cycles (zero-padded at the front) before evaluation; batch table, CSV, waveform, VCD and the exported RM package all follow this rule.
- **RM package**: `main/config.txt` writes both `<input>_dly` and `<output>_dly`, matching the UI.

## Recent (v1.3.3)

- **Project-level Head pad / Tail pad**: choose 0 or 1 in the "Project / batch" sidebar group; saved in project files, carried by share links, and restored by undo/redo.
- **Head pad** fills the leading delay cycles of input/output `_dly`; **Tail pad** fills the end of a short input file (UI table, CSV, waveform, VCD and the exported RM package all agree) instead of falling back to another value.
- **Inputs without a file** still use the canvas `value` for every cycle; the RM package stores the project settings as `pad_start` / `pad_end` in `main/config.txt`.

## Recent (v1.3.4)

- **Readable waveform**: with many cycles (previously over ~34) cells were squeezed below 22px and multi-bit signals stopped showing values at all. Cells are now at least 34px wide (horizontal scroll when needed) and values are always drawn; long values are ellipsized with the full value on hover; row labels auto-size to the longest signal name.
