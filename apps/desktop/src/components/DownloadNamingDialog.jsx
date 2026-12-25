import { useEffect, useRef, useState } from 'react'
import { orderPrefix, parseStartNumber } from '../utils/media'
import { IconClose, IconDownload } from './Icons'

/** Xác nhận một lần cho cả lượt tải. Các tuỳ chọn nâng cao chỉ đặt giá trị mặc định. */
export default function DownloadNamingDialog({ count, canReorder, asZip, albumName, numberFiles, startNumber, onFinish }) {
  const dialogRef = useRef(null)
  const [mode, setMode] = useState(numberFiles ? 'selection' : 'none')
  const [start, setStart] = useState(String(startNumber))
  const [name, setName] = useState(albumName || '')
  const first = parseStartNumber(start)
  const last = first + count - 1

  useEffect(() => {
    const dialog = dialogRef.current
    dialog.showModal()
    dialog.querySelector('input:checked')?.focus()
    return () => dialog.close()
  }, [])

  const submit = (event) => {
    event.preventDefault()
    onFinish({ mode, start: first, albumName: name.trim() || albumName })
  }

  return (
    <dialog ref={dialogRef} className="download-naming-dialog" aria-labelledby="naming-title"
      onCancel={() => onFinish(null)}>
      <form className="history-modal-card" onSubmit={submit}>
        <div className="history-modal-header">
          <div className="history-title-row">
            <IconDownload appear className="w-4 h-4" />
            <h3 className="history-modal-heading" id="naming-title">Đánh số đầu tên tệp khi tải về?</h3>
          </div>
          <button type="button" className="modal-close-icon-btn" onClick={() => onFinish(null)} aria-label="Đóng">
            <IconClose className="w-4 h-4" />
          </button>
        </div>
        <div className="renumber-body">
          <label className="naming-choice">
            <input type="radio" name="numbering" value="selection" checked={mode === 'selection'}
              onChange={(e) => setMode(e.target.value)} />
            {canReorder ? 'Theo thứ tự bạn chọn' : 'Đánh số đầu tên tệp'}
          </label>
          {canReorder && (
            <label className="naming-choice">
              <input type="radio" name="numbering" value="source" checked={mode === 'source'}
                onChange={(e) => setMode(e.target.value)} />
              Theo thứ tự gốc trong danh sách
            </label>
          )}
          <label className="naming-choice">
            <input type="radio" name="numbering" value="none" checked={mode === 'none'}
              onChange={(e) => setMode(e.target.value)} />
            Không đánh số
          </label>
          {mode !== 'none' && (
            <div className="renumber-row naming-preview">
              <label className="renumber-amount">
                Bắt đầu từ
                <input className="start-number-input" type="number" required min="1" max="999999"
                  value={start} onChange={(e) => setStart(e.target.value)} />
              </label>
              <code>{orderPrefix(first, last)}{count > 1 && ` … ${orderPrefix(last, last)}`}</code>
            </div>
          )}
          {asZip && (
            <label className="naming-zip">
              Tên tệp ZIP
              <input type="text" value={name} placeholder={albumName} onChange={(e) => setName(e.target.value)} />
            </label>
          )}
        </div>
        <div className="history-modal-footer">
          <span>{count} tệp</span>
          <div className="renumber-actions">
            <button type="button" className="renumber-quick" onClick={() => onFinish(null)}>Huỷ</button>
            <button type="submit" className="renumber-apply">{asZip ? 'Tải ZIP' : 'Tải về'}</button>
          </div>
        </div>
      </form>
    </dialog>
  )
}
