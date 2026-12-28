import test from 'node:test'
import assert from 'node:assert/strict'
import { crawlResultToast, crawlStatusText } from './crawl.js'

test('đang quét: báo số tệp đã tìm thấy, chưa có gì thì báo đang quét', () => {
  assert.equal(crawlStatusText(0), 'Đang quét và lấy danh sách phương tiện...')
  assert.equal(crawlStatusText(12), 'Đã tìm thấy 12 tệp, đang quét tiếp...')
})

test('dừng sớm: thông báo giữ lại phần đã quét', () => {
  const result = { media: [{}, {}], name: 'An' }
  assert.deepEqual(crawlResultToast(result, true), {
    type: 'info',
    title: 'Đã dừng quét, giữ lại 2 tệp',
    message: 'Từ tài khoản An',
  })
})

test('quét xong: báo thành công, có ghi chú thì cảnh báo', () => {
  assert.deepEqual(crawlResultToast({ media: [{}] }, false), {
    type: 'success',
    title: 'Đã quét được 1 tệp',
    message: '',
  })
  assert.deepEqual(crawlResultToast({ media: [{}], name: 'An', notice: 'Chỉ có Reels' }, false), {
    type: 'warning',
    title: 'Đã quét được 1 tệp',
    message: 'Chỉ có Reels',
  })
})

test('không có tệp nào: phân biệt đã dừng với tài khoản trống', () => {
  assert.deepEqual(crawlResultToast({ media: [] }, true), { type: 'info', title: 'Đã dừng quét tài khoản' })
  assert.equal(crawlResultToast(null, false).title, 'Không tìm thấy tệp công khai nào')
})
