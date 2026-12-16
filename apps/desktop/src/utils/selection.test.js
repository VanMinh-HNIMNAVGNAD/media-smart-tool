import test from 'node:test'
import assert from 'node:assert/strict'
import { batchFilesFor, prepareDownload, splitByDownloader, toggleSelection } from './media.js'

const album = (link, size) => batchFilesFor({
  originalUrl: `https://example.com/${link}`,
  images: Array.from({ length: size }, (_, id) => ({
    type: 'image', id, url: `https://cdn.example.com/${link}/${id}.jpg`,
  })),
})

test('chọn 10 ảnh mỗi link theo thứ tự 1 → 3 → 2, id trùng giữa các link', () => {
  const groups = [1, 2, 3].map((n) => album(n, 10))
  const selected = [0, 2, 1].reduce((prev, i) => toggleSelection(prev, groups[i]), new Set())
  const result = prepareDownload(groups.flat(), selected, 'selection', 1)
  assert.deepEqual(result.map((item) => item.url), [...groups[0], ...groups[2], ...groups[1]].map((item) => item.url))
  assert.deepEqual(result.map((item) => item.filePrefix),
    Array.from({ length: 30 }, (_, i) => String(i + 1).padStart(3, '0') + '_'))
  assert.equal(result[10].referer, 'https://example.com/3')
  assert.equal(result[20].referer, 'https://example.com/2')
})

test('chọn xen kẽ từng tệp, bỏ chọn và chọn lại, chọn thêm cả nhóm rồi bỏ nhóm', () => {
  const [a, b, c] = album(1, 3)
  const [d, e] = album(2, 2)
  const initial = new Set([c, d, b])
  const removed = toggleSelection(initial, [c])
  assert.deepEqual([...initial], [c, d, b])
  assert.deepEqual([...removed], [d, b])
  const again = toggleSelection(removed, [c])
  assert.deepEqual([...again], [d, b, c])
  const group = toggleSelection(again, [a, b, c])
  assert.deepEqual([...group], [d, b, c, a])
  const all = toggleSelection(group, [a, b, c, d, e])
  assert.deepEqual([...all], [d, b, c, a, e])
  assert.deepEqual([...toggleSelection(all, [a, b, c])], [d, e])
  assert.equal(toggleSelection(all, [a, b, c, d, e]).size, 0)
})

test('ảnh, video trực tiếp và video qua yt-dlp dùng chung dãy số trước khi chia cách tải', () => {
  const [photo] = album(1, 1)
  const [video] = batchFilesFor({
    originalUrl: 'https://example.com/post', platform: 'youtube',
    streams: [{ quality: '1080p' }, { quality: '720p' }],
  })
  const direct = { url: 'https://cdn.example.com/video.mp4', type: 'video' }
  const hls = { url: 'https://cdn.example.com/master.m3u8', type: 'video' }
  const items = [photo, video, direct, hls]
  const selected = new Set([hls, direct, video, photo])
  const numbered = prepareDownload(items, selected, 'selection', 998)
  const split = splitByDownloader(numbered)
  assert.deepEqual(split.direct.map((i) => i.filePrefix), ['0999_', '1001_'])
  assert.deepEqual(split.viaYtdlp.map((i) => i.filePrefix), ['0998_', '1000_'])
  assert.equal(split.viaYtdlp[1].url, 'https://example.com/post')
  assert.equal(split.viaYtdlp[1].platform, 'youtube')
  const batch = splitByDownloader(numbered, { allVideosViaYtdlp: true })
  assert.deepEqual(batch.viaYtdlp.map((i) => i.filePrefix), ['0998_', '0999_', '1000_'])
  assert.deepEqual(batch.direct.map((i) => i.filePrefix), ['1001_'])
  assert.deepEqual(prepareDownload(items, selected, 'none', 998).map((i) => i.filePrefix), ['', '', '', ''])
})

test('chế độ thứ tự gốc chỉ lấy mục đã chọn, không thay đổi lựa chọn cho lần tải sau', () => {
  const files = album(1, 3)
  const selected = new Set([files[2], files[0]])
  const result = prepareDownload(files, selected, 'source', 12)
  assert.deepEqual(result.map((i) => [i.id, i.filePrefix]), [[0, '012_'], [2, '013_']])
  assert.deepEqual(prepareDownload(files, selected, 'selection', 1).map((i) => i.id), [2, 0])
  assert.equal(files[0].filePrefix, undefined)
})

test('một tệp cũng có thể chọn đánh số từ 1 hoặc bỏ số, kể cả khi đã đặt số bắt đầu', () => {
  const files = album(1, 1)
  assert.equal(prepareDownload(files, undefined, 'selection', 1)[0].filePrefix, '001_')
  assert.equal(prepareDownload(files, undefined, 'none', 27)[0].filePrefix, '')
})
