/**
 * Câu chữ cho lượt quét tài khoản: dòng trạng thái khi đang quét và thông báo khi xong.
 * Module thuần JS — chạy test bằng `node --test`.
 */

/** Không biết trước tổng số tệp nên chỉ báo số đã tìm thấy, không có phần trăm. */
export function crawlStatusText(found) {
  return found > 0
    ? `Đã tìm thấy ${found} tệp, đang quét tiếp...`
    : 'Đang quét và lấy danh sách phương tiện...'
}

/** @param stopped Người dùng đã bấm Dừng: kết quả là phần quét được tới lúc đó. */
export function crawlResultToast(result, stopped) {
  const count = result?.media?.length || 0
  if (count === 0) {
    return stopped
      ? { type: 'info', title: 'Đã dừng quét tài khoản' }
      : {
          type: 'warning',
          title: 'Không tìm thấy tệp công khai nào',
          message: 'Tài khoản có thể đang để riêng tư hoặc cần cookie đăng nhập (🍪).',
        }
  }
  // `notice`: chỉ quét được một phần (vd. Instagram đổi API mục Bài viết → chỉ có Reels)
  const message = result.notice || (result.name ? `Từ tài khoản ${result.name}` : '')
  if (stopped) return { type: 'info', title: `Đã dừng quét, giữ lại ${count} tệp`, message }
  return { type: result.notice ? 'warning' : 'success', title: `Đã quét được ${count} tệp`, message }
}
