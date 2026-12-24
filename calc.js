// dbg-canvas 计算核：位宽 / 有符号 / 饱和（对称·非对称）/ 舍入 / 补码
// 用 BigInt 做任意位宽（≤ 64 位左右在浏览器里也很轻）
(function (root) {
  'use strict'

  const ONE = 1n

  function mod(v, w) { const m = ONE << BigInt(w); return ((v % m) + m) % m }
  function toSigned(raw, w) { const m = ONE << BigInt(w - 1); return raw >= m ? raw - (ONE << BigInt(w)) : raw }
  function mask(w) { return (ONE << BigInt(w)) - ONE }

  // ── 字符串解析：支持 0x / 0b / 十进制（可负） ──
  function parseValue(str, w, radix) {
    let s = String(str ?? '').trim().replace(/_/g, '')
    if (s === '') throw new Error('输入为空')
    let neg = false
    if (s[0] === '-') { neg = true; s = s.slice(1).trim() }
    let v
    if (/^0x/i.test(s)) v = BigInt(s)
    else if (/^0b/i.test(s)) v = BigInt(s)
    else if (radix === 'hex' && /^[0-9a-f]+$/i.test(s)) v = BigInt('0x' + s)
    else if (radix === 'bin' && /^[01]+$/.test(s)) v = BigInt('0b' + s)
    else if (/^[0-9]+$/.test(s)) v = BigInt(s)
    else throw new Error('看不懂的数：' + str)
    if (neg) v = -v
    return mod(v, w)
  }

  // 操作数 B：十进制（可负）/ 0x / 0b
  function parseOperand(str) {
    let s = String(str ?? '').trim().replace(/_/g, '')
    if (s === '') return 0n
    let neg = false
    if (s[0] === '-') { neg = true; s = s.slice(1).trim() }
    let v
    if (/^0x/i.test(s)) v = BigInt(s)
    else if (/^0b/i.test(s)) v = BigInt(s)
    else if (/^[0-9]+$/.test(s)) v = BigInt(s)
    else throw new Error('看不懂的操作数：' + str)
    return neg ? -v : v
  }

  function fmt(v, w) {
    const raw = mod(v, w)
    return {
      hex: '0x' + raw.toString(16).toUpperCase().padStart(Math.ceil(w / 4), '0'),
      bin: raw.toString(2).padStart(w, '0').replace(/(.{4})(?=.)/g, '$1 '),
      unsigned: raw.toString(),
      signed: toSigned(raw, w).toString(),
    }
  }

  // ── 饱和 ──
  // signed + sym:  −(2^(w−1)−1) … +(2^(w−1)−1)   （对称饱和，两端对称）
  // signed + !sym: −2^(w−1) … 2^(w−1)−1         （非对称）
  // unsigned:      0 … 2^w−1
  function satRange(w, signed, sym) {
    if (!signed) return [0n, (ONE << BigInt(w)) - ONE]
    const hi = (ONE << BigInt(w - 1)) - ONE
    const lo = sym ? -hi : -(ONE << BigInt(w - 1))
    return [lo, hi]
  }

  function doSat(v, w, signed, sym) {
    const [lo, hi] = satRange(w, signed, sym)
    if (v < lo) return { v: lo, clipped: -1 }
    if (v > hi) return { v: hi, clipped: 1 }
    return { v, clipped: 0 }
  }

  // ── 舍入（shift 位右移后舍入），支持负数 ──
  const RND_MODES = ['RNE', 'RNA', 'RTZ', 'RUF', 'RDF']
  // RNE = 向偶数（半数到偶数）；RNA = 半数远离 0；RTZ = 向零截断
  // RUF = round up (toward +∞)；RDF = round down (toward −∞)

  function doRnd(v, shift, mode) {
    const d = ONE << BigInt(shift)
    const neg = v < 0n
    const a = neg ? -v : v
    const q = a / d
    const r = a % d
    const half = d >> ONE
    let qa = q
    switch (mode) {
      case 'RNE': if (r > half || (r === half && (q & ONE) === ONE)) qa = q + ONE; break
      case 'RNA': if (r >= half) qa = q + ONE; break
      case 'RTZ': break
      case 'RUF': if (!neg ? r > 0n : false) qa = q + ONE; break   // 正数向上；负数向 +∞ 即舍尾
      case 'RDF': if (neg && r > 0n) qa = q + ONE; break
      default: throw new Error('未知舍入模式 ' + mode)
    }
    return neg ? -qa : qa
  }

  function doNeg(raw, w) { return mod(-raw, w) }
  function doNot(raw, w) { return mask(w) ^ raw }

  // ── 整数开根：⌊√a⌋（BigInt，任意位宽；负数报错） ──
  function isqrt(a) {
    if (a < 0n) throw new Error('开根不能为负')
    if (a < 2n) return a
    let x = ONE << BigInt((a.toString(2).length + 1) >> 1)
    let y = (x + a / x) >> ONE
    while (y < x) { x = y; y = (x + a / x) >> ONE }
    return x
  }

  // ── 链式计算 ──
  // nodes: [{type, w, signed, ...}]
  // 返回 [{raw, w, signed, value, info, error}]
  function evalChain(nodes) {
    const out = []
    let prev = null
    for (const n of nodes) {
      let w = Number(n.w) || 1
      let signed = !!n.signed
      try {
        let raw
        let info = ''
        if (n.type === 'input') {
          raw = parseValue(n.value, w, n.radix || 'dec')
        } else if (n.type === 'sat') {
          const v = prev ? (prev.signed ? toSigned(prev.raw, prev.w) : prev.raw) : 0n
          const r = doSat(v, w, signed, !!n.sym)
          raw = mod(r.v, w)
          info = r.clipped ? (r.clipped > 0 ? '↑ 顶到上限' : '↓ 顶到下限') : '未饱和'
        } else if (n.type === 'rnd') {
          const v = prev ? (prev.signed ? toSigned(prev.raw, prev.w) : prev.raw) : 0n
          const r = doRnd(v, Number(n.shift) || 0, n.mode || 'RNE')
          raw = mod(r, w)
          info = '>>' + (Number(n.shift) || 0) + ' · ' + (n.mode || 'RNE')
        } else if (n.type === 'add' || n.type === 'sub' || n.type === 'mul' || n.type === 'div') {
          const a = prev ? (prev.signed ? toSigned(prev.raw, prev.w) : prev.raw) : 0n
          const b = parseOperand(n.b)
          let v
          if (n.type === 'add') v = a + b
          else if (n.type === 'sub') v = a - b
          else if (n.type === 'mul') v = a * b
          else {
            if (b === 0n) throw new Error('除数为 0')
            v = a / b   // BigInt 除法：向零截断
          }
          raw = mod(v, w)
          info = 'a ' + ({ add: '+', sub: '−', mul: '×', div: '÷' }[n.type]) + ' ' + String(n.b)
        } else if (n.type === 'sqr') {
          if (!prev) throw new Error('没有输入')
          const v = prev.signed ? toSigned(prev.raw, prev.w) : prev.raw
          if (n.autoW !== false) { w = 2 * prev.w; signed = prev.signed }
          raw = mod(v * v, w)
          info = 'a²'
        } else if (n.type === 'sqrt') {
          if (!prev) throw new Error('没有输入')
          const v = prev.signed ? toSigned(prev.raw, prev.w) : prev.raw
          if (n.autoW !== false) { w = prev.signed ? (prev.w >> 1) + 1 : (prev.w + 1) >> 1; signed = prev.signed }
          raw = mod(isqrt(v), w)
          info = '⌊√a⌋'
        } else if (n.type === 'twos') {
          const v = prev ? prev.raw : 0n
          raw = (n.op === 'not') ? doNot(v, w) : doNeg(v, w)
          info = n.op === 'not' ? '按位取反' : '取负（补码）'
        } else throw new Error('未知节点 ' + n.type)

        const rec = { raw, w, signed, value: signed ? toSigned(raw, w) : raw, info }
        out.push(rec)
        prev = rec
      } catch (e) {
        out.push({ error: String(e.message || e) })
        prev = null
      }
    }
    return out
  }

  // ── 图（可连线）求值 ──
  // nodes: [{id, type, w, signed, ...}]   edges: [{from, to, toPort}]
  // 返回 { [nodeId]: {raw,w,signed,value,info} | {error} }
  function evalGraph(nodes, edges) {
    const incoming = {}
    for (const n of nodes) incoming[n.id] = {}
    for (const e of edges) { if (incoming[e.to]) incoming[e.to][e.toPort] = e.from }

    const indeg = {}
    for (const n of nodes) indeg[n.id] = 0
    for (const e of edges) indeg[e.to] = (indeg[e.to] || 0) + 1
    const q = nodes.filter(n => indeg[n.id] === 0).map(n => n.id)
    const order = []
    while (q.length) {
      const id = q.shift()
      order.push(id)
      for (const e of edges) if (e.from === id) { indeg[e.to] -= 1; if (indeg[e.to] === 0) q.push(e.to) }
    }

    const res = {}
    const valOf = (rec) => rec.signed ? toSigned(rec.raw, rec.w) : rec.raw
    for (const id of order) {
      const n = nodes.find(x => x.id === id)
      let w = Number(n.w) || 1
      let signed = !!n.signed
      try {
        const ins = incoming[id]
        const getIn = (port) => { const src = ins[port]; const r = src !== undefined ? res[src] : null; return r && !r.error ? r : null }
        let raw, info = ''
        if (n.type === 'input') {
          raw = parseValue(n.value, w, n.radix || 'dec')
        } else if (n.type === 'sat') {
          const p = getIn('in'); if (!p) throw new Error('没有输入')
          const v = valOf(p)
          const r = doSat(v, w, signed, !!n.sym)
          raw = mod(r.v, w); info = r.clipped ? (r.clipped > 0 ? '↑ 顶到上限' : '↓ 顶到下限') : '未饱和'
        } else if (n.type === 'rnd') {
          const p = getIn('in'); if (!p) throw new Error('没有输入')
          const v = valOf(p)
          raw = mod(doRnd(v, Number(n.shift) || 0, n.mode || 'RNE'), w)
          info = '>>' + (Number(n.shift) || 0) + ' · ' + (n.mode || 'RNE')
        } else if (n.type === 'slice') {
          const p = getIn('in'); if (!p) throw new Error('没有输入')
          const hi = n.hi === undefined ? w - 1 : Number(n.hi)
          const lo = n.lo === undefined ? 0 : Number(n.lo)
          if (hi < lo) throw new Error('高位 ' + hi + ' < 低位 ' + lo)
          if (lo < 0) throw new Error('低位不能为负')
          w = hi - lo + 1
          raw = (p.raw >> BigInt(lo)) & mask(w)
          info = '[' + hi + ':' + lo + ']'
        } else if (n.type === 's2u') {
          const p = getIn('in'); if (!p) throw new Error('没有输入')
          const md = n.mode || 'mag'
          const sb = Math.max(1, Number(n.signbits) || 1)
          const v = valOf(p)
          if (md === 'trunc') {
            raw = p.raw & mask(w); info = '舍高位 → 留低' + w + '位'
          } else if (md === 'cutsign') {
            if (p.w <= sb) throw new Error('位宽不够裁符号位')
            w = p.w - sb
            raw = p.raw & mask(w); info = '裁符号位 ' + sb + 'bit'
          } else {
            raw = mod(v < 0n ? -v : v, w); info = '原码幅值 |v|'
          }
        } else if (n.type === 'sm') {
          const p = getIn('in'); if (!p) throw new Error('没有输入')
          const v = valOf(p)
          if ((n.mode || 'sm') === 'oc') {
            if (v < 0n) {
              const mag = -v
              if (mag >= (1n << BigInt(w - 1))) throw new Error('反码表示不了最小值 -2^(w−1)')
              raw = (1n << BigInt(w - 1)) | (((1n << BigInt(w - 1)) - 1n) ^ mag)
            } else raw = p.raw
            info = '反码'
          } else {
            if (v < 0n) {
              const mag = -v
              if (mag >= (1n << BigInt(w - 1))) throw new Error('原码表示不了最小值 -2^(w−1)')
              raw = (1n << BigInt(w - 1)) | mag
            } else raw = p.raw
            info = '原码'
          }
        } else if (n.type === 'twos') {
          const p = getIn('in'); if (!p) throw new Error('没有输入')
          raw = n.op === 'not' ? doNot(p.raw, w) : doNeg(p.raw, w)
          info = n.op === 'not' ? '按位取反' : '取负（补码）'
        } else if (n.type === 'add' || n.type === 'sub' || n.type === 'mul' || n.type === 'div') {
          const pa = getIn('a'); if (!pa) throw new Error('A 没有输入')
          const pb = getIn('b')
          const a = valOf(pa)
          const b = pb ? valOf(pb) : parseOperand(n.b)
          let v
          if (n.type === 'add') v = a + b
          else if (n.type === 'sub') v = a - b
          else if (n.type === 'mul') v = a * b
          else { if (b === 0n) throw new Error('除数为 0'); v = a / b }
          raw = mod(v, w)
          info = 'a ' + ({ add: '+', sub: '−', mul: '×', div: '÷' }[n.type]) + ' ' + (pb ? 'b(节点)' : String(n.b))
        } else if (n.type === 'sqr') {
          const p = getIn('in'); if (!p) throw new Error('没有输入')
          const v = valOf(p)
          if (n.autoW !== false) { w = 2 * p.w; signed = p.signed }
          raw = mod(v * v, w); info = 'a²'
        } else if (n.type === 'sqrt') {
          const p = getIn('in'); if (!p) throw new Error('没有输入')
          const v = valOf(p)
          if (n.autoW !== false) { w = p.signed ? (p.w >> 1) + 1 : (p.w + 1) >> 1; signed = p.signed }
          raw = mod(isqrt(v), w); info = '⌊√a⌋'
        } else throw new Error('未知节点 ' + n.type)
        const rec = { raw, w, signed, value: signed ? toSigned(raw, w) : raw, info }
        res[id] = rec
      } catch (e) { res[id] = { error: String(e.message || e) } }
    }
    for (const n of nodes) if (!(n.id in res)) res[n.id] = { error: '在环路里 / 无法计算' }
    return res
  }

  const api = { mod, toSigned, mask, parseValue, fmt, satRange, doSat, doRnd, doNeg, doNot, isqrt, evalChain, evalGraph, RND_MODES }
  if (typeof module !== 'undefined' && module.exports) module.exports = api
  root.DbgCalc = api
})(typeof globalThis !== 'undefined' ? globalThis : this)
