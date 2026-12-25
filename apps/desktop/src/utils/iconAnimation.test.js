import test from 'node:test'
import assert from 'node:assert/strict'
import { iconAnimation, parsePath, subdivide } from './iconAnimation.js'

const near = (a, b, eps = 0.02) =>
  assert.ok(Math.hypot(a[0] - b[0], a[1] - b[1]) < eps, `${a} phải gần ${b}`)

const bezier = (p0, [c1, c2, p3], t) => {
  const u = 1 - t
  return [0, 1].map((n) => u ** 3 * p0[n] + 3 * u * u * t * c1[n] + 3 * u * t * t * c2[n] + t ** 3 * p3[n])
}

const sample = (path) => {
  let from = path.start
  return path.segments.flatMap((segment) => {
    const points = [0, 0.25, 0.5, 0.75, 1].map((t) => bezier(from, segment, t))
    from = segment[2]
    return points
  })
}

const strokesOf = (icon) => [...icon.animationData.layers[0].shapes].reverse()

test('đọc lệnh tương đối và tuyệt đối ra cùng một nét', () => {
  const a = parsePath('M6 9l6 6 6-6')
  const b = parsePath('M6 9L12 15L18 9')
  assert.equal(a.segments.length, 2)
  a.segments.forEach((segment, n) => near(segment[2], b.segments[n][2]))
})

test('cung tròn nằm đúng trên đường tròn, đúng chiều với cả 4 cặp cờ', () => {
  // Nửa đường tròn tâm (12,12): sweep=1 đi qua đáy khi vẽ từ phải sang trái
  sample(parsePath('M21 12A9 9 0 0 1 3 12')).forEach((p) => near([Math.hypot(p[0] - 12, p[1] - 12), 0], [9, 0]))
  near(sample(parsePath('M21 12A9 9 0 0 1 3 12'))[4], [12, 21])
  near(sample(parsePath('M21 12A9 9 0 0 0 3 12'))[4], [12, 3])

  // Cung 90° từ (12,3) tới (21,12): bốn cặp cờ cho hai tâm (12,12) và (21,3)
  const centers = { '0 1': [12, 12], '1 0': [12, 12], '0 0': [21, 3], '1 1': [21, 3] }
  for (const [flags, c] of Object.entries(centers)) {
    const path = parsePath(`M12 3A9 9 0 ${flags} 21 12`)
    assert.equal(path.segments.length, flags[0] === '1' ? 3 : 1)
    sample(path).forEach((p) => near([Math.hypot(p[0] - c[0], p[1] - c[1]), 0], [9, 0]))
  }
})

test('chia nhỏ nét không làm đổi hình', () => {
  const path = parsePath('M12 3A9 9 0 0 1 21 12L3 12')
  const split = subdivide(path, 9)
  assert.equal(split.segments.length, 9)
  near(split.start, path.start)
  near(split.segments.at(-1)[2], [3, 12])
  const dense = sample(path)
  // Mỗi điểm góc của nét gốc vẫn nằm trên nét đã chia
  for (const p of [path.start, path.segments[0][2], dense[2]]) {
    assert.ok(sample(split).some((q) => Math.hypot(p[0] - q[0], p[1] - q[1]) < 0.02))
  }
})

test('nét SVG hỏng bị từ chối thay vì vẽ sai', () => {
  assert.throws(() => parsePath(''), /rỗng/)
  assert.throws(() => parsePath('L3 3'), /bắt đầu bằng M/)
  assert.throws(() => parsePath('M0 0Q1 1 2 2'), /không hỗ trợ/)
  assert.throws(() => parsePath('M0 0L1'), /hỏng/)
  assert.throws(() => parsePath('M0 0L1 1M2 2L3 3'), /một lệnh M/)
})

test('hai trạng thái có cùng số đỉnh để nội suy được, đầu và cuối đúng hình', () => {
  const icon = iconAnimation({ strokes: [['M9 9h13v13H9Z', 'M4 12L9 17L20 6']], frames: 20 })
  assert.equal(icon.interaction, 'click-toggle')
  assert.equal(icon.animationData.op, 21)
  const [first, last] = strokesOf(icon)[0].it[0].ks.k
  assert.equal(first.t, 0)
  assert.equal(last.t, 20)
  for (const key of ['v', 'i', 'o']) assert.equal(first.s[0][key].length, last.s[0][key].length)
  near(first.s[0].v[0], [9, 9])
  near(last.s[0].v[0], [4, 12])
  near(last.s[0].v.at(-1), [20, 6])
})

test('nét chỉ có ở một trạng thái thì co về một điểm và mờ đi', () => {
  const icon = iconAnimation({ strokes: [['M2 4L10 4', null]] })
  const [shape, stroke] = strokesOf(icon)[0].it
  shape.ks.k[1].s[0].v.forEach((p) => near(p, [6, 4]))
  assert.deepEqual(stroke.o.k.map((key) => key.s), [[100], [0]])
})

test('nét đứng yên không sinh keyframe thừa', () => {
  const icon = iconAnimation({ strokes: [['M2 4L10 4'], ['M2 8L10 8', 'M2 8L4 8', 'M2 8L10 8']] })
  const [still, moving] = strokesOf(icon)
  assert.equal(still.it[0].ks.a, 0)
  assert.equal(moving.it[0].ks.a, 1)
  assert.throws(() => iconAnimation({ strokes: [['M0 0L1 1', 'M0 0L2 2'], ['M0 0L1 1', null, 'M0 0L1 1']] }), /không khớp/)
})
