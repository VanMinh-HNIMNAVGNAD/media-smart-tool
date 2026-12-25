import { useEffect, useState } from 'react'
import { createPortal } from 'react-dom'
import { askForDownloadDirectory, renumberFiles } from '../services/api'
import { IconClose, IconFolder, IconNumbers } from './Icons'
import { errorToast } from '../utils/toasts'

/**
 * "Đánh số lại": cộng / trừ một số vào số thứ tự đầu tên ("001_ảnh.jpg") của mọi tệp
 * trong một thư mục. Dùng khi trang ra thêm ảnh: lượt tải mới ra "001_…" lẫn với lượt cũ,
 * bấm +3 là chúng thành "004_…" nối tiếp. Luôn xem trước các tên mới rồi mới áp dụng.
 */
export default function RenumberModal({ isOpen, onClose, onShowToast }) {
  const [dir, setDir] = useState('')
  const [amount, setAmount] = useState('1')
  // Kết quả xem trước gắn với (thư mục, độ lệch) đã tính ra nó — đổi một trong hai thì
  // kết quả cũ tự bị bỏ qua, không cần xoá bằng effect.
  const [result, setResult] = useState(null)
  const [applyError, setApplyError] = useState({ key: '', message: '' })
  const [busy, setBusy] = useState(false)

  const delta = Number.parseInt(amount, 10)
  const validDelta = Number.isInteger(delta) && delta !== 0
  const key = `${dir}\n${delta}`
  const current = result?.key === key ? result : null
  const preview = current?.report || null
  const error = current?.error || (applyError.key === key ? applyError.message : '')

  useEffect(() => {
    if (!isOpen) return
    const onKey = (e) => {
      if (e.key === 'Escape') onClose()
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [isOpen, onClose])

  // Xem trước tự cập nhật khi đã có thư mục và số hợp lệ
  useEffect(() => {
    if (!isOpen || !dir || !validDelta) return
    let active = true
    renumberFiles(dir, delta, true)
      .then((report) => active && setResult({ key, report }))
      .catch((err) => active && setResult({ key, error: err.message }))
    return () => {
      active = false
    }
  }, [isOpen, dir, delta, validDelta, key])

  if (!isOpen) return null

  const handlePick = async () => {
    try {
      const picked = await askForDownloadDirectory()
      if (picked) setDir(picked)
    } catch (err) {
      onShowToast?.(errorToast(err, { title: 'Không chọn được thư mục' }))
    }
  }

  const handleApply = async () => {
    setBusy(true)
    try {
      const report = await renumberFiles(dir, delta, false)
      onShowToast?.({
        type: 'success',
        title: `Đã đổi số thứ tự ${report.renamed} tệp`,
        message: `${delta > 0 ? 'Tăng' : 'Giảm'} ${Math.abs(delta)} — thư mục: ${report.folder}`,
      })
      onClose()
    } catch (err) {
      setApplyError({ key, message: err.message })
    } finally {
      setBusy(false)
    }
  }

  return createPortal(
    <div
      className="history-modal-overlay"
      onPointerDown={(e) => {
        if (e.target === e.currentTarget) onClose()
      }}
      role="dialog"
      aria-modal="true"
      aria-label="Đánh số lại tệp"
    >
      <div className="history-modal-card renumber-modal-card">
        <div className="history-modal-header">
          <div className="history-title-row">
            <IconNumbers appear className="w-4 h-4" />
            <h3 className="history-modal-heading">Đánh số lại tệp trong thư mục</h3>
          </div>
          <button type="button" className="modal-close-icon-btn" onClick={onClose} aria-label="Đóng">
            <IconClose className="w-4 h-4" />
          </button>
        </div>

        <div className="renumber-body">
          <p className="renumber-note">
            Cộng thêm một số vào số đầu tên của mọi tệp dạng <code>001_tên.jpg</code>. Ví dụ trang ra thêm ảnh,
            lượt tải mới lại bắt đầu từ 001: chọn thư mục đó, nhập <strong>3</strong> → <code>001_</code> thành{' '}
            <code>004_</code>, nối tiếp 3 tệp cũ. Nhập số âm để lùi lại.
          </p>

          <div className="renumber-row">
            <button type="button" className="btn-folder-trigger" onClick={handlePick}>
              <IconFolder className="w-4 h-4" />
              <span>{dir ? 'Đổi thư mục' : 'Chọn thư mục'}</span>
            </button>
            <span className="renumber-dir" title={dir}>{dir || 'Chưa chọn thư mục'}</span>
          </div>

          <div className="renumber-row">
            <label className="renumber-amount">
              <span>Tăng thêm</span>
              <input
                type="number"
                step="1"
                className="start-number-input"
                value={amount}
                onChange={(e) => setAmount(e.target.value)}
              />
            </label>
            {[1, 5, 10, -1].map((n) => (
              <button key={n} type="button" className="renumber-quick" onClick={() => setAmount(String(n))}>
                {n > 0 ? `+${n}` : n}
              </button>
            ))}
          </div>

          {error && <p className="renumber-error">{error}</p>}
          {preview && !error && (
            <div className="renumber-preview">
              <strong>
                {preview.renamed} / {preview.numbered} tệp sẽ được đổi tên
              </strong>
              <ul>
                {preview.samples.map((s) => (
                  <li key={s.from}>
                    <code>{s.from}</code> → <code>{s.to}</code>
                  </li>
                ))}
              </ul>
              {preview.renamed > preview.samples.length && <span>… và {preview.renamed - preview.samples.length} tệp khác</span>}
            </div>
          )}
        </div>

        <div className="history-modal-footer">
          <span />
          <div className="renumber-actions">
            <button type="button" className="renumber-quick" onClick={onClose}>
              Đóng
            </button>
            <button
              type="button"
              className="renumber-apply"
              onClick={handleApply}
              disabled={busy || !preview || Boolean(error) || preview.renamed === 0}
            >
              {busy ? 'Đang đổi tên...' : 'Áp dụng'}
            </button>
          </div>
        </div>
      </div>
    </div>,
    document.body
  )
}
