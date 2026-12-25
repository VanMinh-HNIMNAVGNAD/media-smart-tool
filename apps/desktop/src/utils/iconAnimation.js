/**
 * Dựng hoạt ảnh icon (Lottie JSON) cho trình phát của `react-useanimations` từ các nét SVG.
 *
 * Mỗi nét được mô tả bằng hình của nó ở từng trạng thái, vd. mũi tên → dấu ✓. Các nét được
 * chia về cùng số đoạn cong nên trình phát nội suy thẳng từ hình này sang hình kia: một icon
 * tự biến hình thay vì đổi qua lại giữa hai icon.
 */

const FRAME_RATE = 60
const SIZE = 24
const CENTER = [SIZE / 2, SIZE / 2]
const EASE = { o: { x: 0.4, y: 0 }, i: { x: 0.2, y: 1 } }

const PARAMS = { M: 2, L: 2, H: 1, V: 1, C: 6, A: 7, Z: 0 }

const mid = (a, b) => [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2]
const lerp = (a, b, t) => [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t]
const lineTo = (from, to) => [lerp(from, to, 1 / 3), lerp(from, to, 2 / 3), to]

/** Đổi cung tròn SVG (rx = ry, không xoay) thành các đoạn cubic, mỗi đoạn tối đa 90°. */
function arcTo(from, radius, largeArc, sweep, to) {
  const chord = Math.hypot(to[0] - from[0], to[1] - from[1])
  if (!chord || !radius) return [lineTo(from, to)]
  const r = Math.max(radius, chord / 2)
  const offset = Math.sqrt(Math.max(r * r - (chord / 2) ** 2, 0))
  // Tâm nằm trên đường trung trực của dây cung; phía nào do cặp cờ large-arc / sweep quyết định
  const side = Boolean(largeArc) === Boolean(sweep) ? 1 : -1
  const m = mid(from, to)
  const cx = m[0] + (side * offset * (to[1] - from[1])) / chord
  const cy = m[1] - (side * offset * (to[0] - from[0])) / chord
  const start = Math.atan2(from[1] - cy, from[0] - cx)
  let delta = Math.atan2(to[1] - cy, to[0] - cx) - start
  if (sweep && delta < 0) delta += 2 * Math.PI
  if (!sweep && delta > 0) delta -= 2 * Math.PI

  const count = Math.max(1, Math.ceil(Math.abs(delta) / (Math.PI / 2) - 1e-9))
  const step = delta / count
  const k = (4 / 3) * Math.tan(step / 4) * r
  const segments = []
  for (let n = 0; n < count; n += 1) {
    const a = start + step * n
    const b = a + step
    const p = [cx + r * Math.cos(a), cy + r * Math.sin(a)]
    const q = n === count - 1 ? to : [cx + r * Math.cos(b), cy + r * Math.sin(b)]
    segments.push([
      [p[0] - k * Math.sin(a), p[1] + k * Math.cos(a)],
      [q[0] + k * Math.sin(b), q[1] - k * Math.cos(b)],
      q,
    ])
  }
  return segments
}

/** Đọc một nét SVG liền mạch (M L H V C A Z, hoa hoặc thường) thành điểm đầu + các đoạn cubic. */
export function parsePath(d) {
  const tokens = d.match(/[a-zA-Z]|-?(?:\d*\.\d+|\d+)/g) || []
  let start = null
  let at = [0, 0]
  let command = ''
  const segments = []
  let i = 0
  while (i < tokens.length) {
    if (/[a-zA-Z]/.test(tokens[i])) command = tokens[i++]
    const type = command.toUpperCase()
    if (!(type in PARAMS)) throw new Error(`Lệnh SVG không hỗ trợ: "${command}" trong "${d}"`)
    const args = tokens.slice(i, i + PARAMS[type]).map(Number)
    if (args.length < PARAMS[type] || args.some(Number.isNaN)) throw new Error(`Nét SVG hỏng: "${d}"`)
    i += PARAMS[type]
    const relative = command !== type
    const [dx, dy] = relative ? at : [0, 0]
    const point = (n) => [args[n] + dx, args[n + 1] + dy]

    if (type === 'M') {
      if (start) throw new Error(`Mỗi nét chỉ được có một lệnh M: "${d}"`)
      at = point(0)
      start = at
      command = relative ? 'l' : 'L'
      continue
    }
    if (!start) throw new Error(`Nét SVG phải bắt đầu bằng M: "${d}"`)
    if (type === 'C') segments.push([point(0), point(2), point(4)])
    else if (type === 'A') segments.push(...arcTo(at, args[0], args[3], args[4], point(5)))
    else if (type === 'Z') {
      if (Math.hypot(at[0] - start[0], at[1] - start[1]) > 1e-6) segments.push(lineTo(at, start))
      if (i < tokens.length) throw new Error(`Không được vẽ tiếp sau Z: "${d}"`)
    } else {
      const to = type === 'H' ? [args[0] + dx, at[1]] : type === 'V' ? [at[0], args[0] + dy] : point(0)
      segments.push(lineTo(at, to))
    }
    if (segments.length) at = segments[segments.length - 1][2]
  }
  if (!start || !segments.length) throw new Error(`Nét SVG rỗng: "${d}"`)
  return { start, segments }
}

const startOf = (path, n) => (n === 0 ? path.start : path.segments[n - 1][2])

/** Chia đôi dần đoạn dài nhất tới khi đủ `count` đoạn; hình dạng nét không đổi. */
export function subdivide(path, count) {
  const segments = [...path.segments]
  const result = { start: path.start, segments }
  while (segments.length < count) {
    let longest = 0
    let best = -1
    segments.forEach((segment, n) => {
      const from = startOf(result, n)
      const length = Math.hypot(segment[2][0] - from[0], segment[2][1] - from[1])
      if (length > best + 1e-9) {
        best = length
        longest = n
      }
    })
    const p0 = startOf(result, longest)
    const [c1, c2, p3] = segments[longest]
    const a = mid(p0, c1)
    const b = mid(c1, c2)
    const c = mid(c2, p3)
    const ab = mid(a, b)
    const bc = mid(b, c)
    const m = mid(ab, bc)
    segments.splice(longest, 1, [a, ab, m], [bc, c, p3])
  }
  return result
}

const round = (value) => Math.round(value * 1000) / 1000
const minus = (a, b) => [round(a[0] - b[0]), round(a[1] - b[1])]

/** Đổi sang dạng đường của Lottie: đỉnh + tiếp tuyến tương đối so với đỉnh. */
function toLottiePath(path) {
  const v = [path.start, ...path.segments.map((segment) => segment[2])]
  return {
    c: false,
    v: v.map((p) => [round(p[0]), round(p[1])]),
    o: v.map((p, n) => (n < path.segments.length ? minus(path.segments[n][0], p) : [0, 0])),
    i: v.map((p, n) => (n > 0 ? minus(path.segments[n - 1][1], p) : [0, 0])),
  }
}

/** Nét ẩn ở một trạng thái: thu về một điểm (tâm của hình liền kề) để co lại / mọc ra. */
function collapsed(path) {
  const points = [path.start, ...path.segments.map((segment) => segment[2])]
  const xs = points.map((p) => p[0])
  const ys = points.map((p) => p[1])
  const c = mid([Math.min(...xs), Math.min(...ys)], [Math.max(...xs), Math.max(...ys)])
  return { start: c, segments: path.segments.map(() => [c, c, c]) }
}

const keyframes = (values, times) =>
  values.map((s, n) => (n < values.length - 1 ? { t: times[n], s, ...EASE } : { t: times[n], s }))

const isConstant = (values) => values.every((value) => JSON.stringify(value) === JSON.stringify(values[0]))

const property = (values, times, unwrap = (value) => value) =>
  isConstant(values) ? { a: 0, k: unwrap(values[0]) } : { a: 1, k: keyframes(values, times) }

/**
 * @param {object} options
 * @param {(string|null)[][]} options.strokes Mỗi nét là danh sách hình ở từng trạng thái; `null` = ẩn.
 * @param {number[]} [options.spin] Góc xoay cả icon (độ) ở từng trạng thái.
 * @param {number} [options.frames] Tổng số khung hình (60 khung/giây).
 * @param {string} [options.interaction] Kiểu tương tác của react-useanimations.
 */
export function iconAnimation({ strokes, spin, frames = 24, interaction = 'click-toggle' }) {
  const count = Math.max(spin?.length ?? 1, ...strokes.map((states) => states.length))
  const times = Array.from({ length: count }, (_, n) => (count === 1 ? 0 : Math.round((frames * n) / (count - 1))))
  const fill = (states) => {
    if (states.length !== 1 && states.length !== count) throw new Error('Số trạng thái của các nét không khớp')
    return states.length === 1 ? Array(count).fill(states[0]) : states
  }

  const groups = strokes.map((raw) => {
    const states = fill(raw)
    const parsed = states.map((d) => (d === null ? null : parsePath(d)))
    const visible = parsed.filter(Boolean)
    if (!visible.length) throw new Error('Nét phải hiện ở ít nhất một trạng thái')
    const segments = Math.max(...visible.map((path) => path.segments.length))
    const shapes = parsed.map((path, n) => {
      if (path) return subdivide(path, segments)
      const neighbour = parsed[n - 1] || parsed[n + 1] || visible[0]
      return collapsed(subdivide(neighbour, segments))
    })
    const paths = shapes.map((shape) => [toLottiePath(shape)])
    const opacity = states.map((d) => [d === null ? 0 : 100])
    return {
      ty: 'gr',
      it: [
        { ty: 'sh', ks: property(paths, times, (value) => value[0]) },
        {
          ty: 'st',
          c: { a: 0, k: [0, 0, 0, 1] },
          o: property(opacity, times, (value) => value[0]),
          w: { a: 0, k: 2 },
          lc: 2,
          lj: 2,
        },
        { ty: 'tr', p: { a: 0, k: [0, 0] }, a: { a: 0, k: [0, 0] }, s: { a: 0, k: [100, 100] }, r: { a: 0, k: 0 }, o: { a: 0, k: 100 } },
      ],
    }
  })

  const rotation = spin ? property(fill(spin).map((r) => [r]), times, (value) => value[0]) : { a: 0, k: 0 }
  return {
    interaction,
    animationData: {
      v: '5.7.0',
      fr: FRAME_RATE,
      ip: 0,
      // Khung cuối (`op - 1`) phải là đúng trạng thái cuối
      op: frames + 1,
      w: SIZE,
      h: SIZE,
      assets: [],
      layers: [
        {
          ty: 4,
          ind: 1,
          ip: 0,
          op: frames + 1,
          st: 0,
          sr: 1,
          ks: { o: { a: 0, k: 100 }, r: rotation, p: { a: 0, k: [...CENTER, 0] }, a: { a: 0, k: [...CENTER, 0] }, s: { a: 0, k: [100, 100, 100] } },
          // Lottie vẽ từ cuối danh sách lên: đảo lại để thứ tự <g> trong DOM đúng thứ tự khai báo
          shapes: [...groups].reverse(),
        },
      ],
    },
  }
}
