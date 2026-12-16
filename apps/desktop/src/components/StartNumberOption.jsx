import { useState } from 'react'
import { parseStartNumber } from '../utils/media'

/**
 * Ô "Đánh số từ": số thứ tự đầu tên tệp ("001_") bắt đầu từ đâu. Trang ra thêm ảnh thì
 * lượt tải sau nhập số nối tiếp (đã có 001–003 → nhập 4) để tên không bị trùng số cũ.
 * Giữ chữ đang gõ riêng và chỉ chốt khi rời ô / nhấn Enter, để xoá trắng ô gõ lại được.
 */
export default function StartNumberOption({ enabled, onEnabledChange, value = 1, onChange }) {
  const [draft, setDraft] = useState(null)

  const commit = () => {
    if (draft !== null) onChange?.(parseStartNumber(draft))
    setDraft(null)
  }

  return (
    <div className="start-number-opt">
      <label className="checkbox-opt-label">
        <input
          type="checkbox"
          checked={enabled}
          onChange={(e) => onEnabledChange(e.target.checked)}
        />
        <span>Mặc định đánh số đầu tên tệp</span>
      </label>
      {enabled && (
        <label className="checkbox-opt-label start-number-opt">
          <span>Từ số</span>
          <input
            type="number"
            min="1"
            max="999999"
            inputMode="numeric"
            className="start-number-input"
            value={draft ?? value}
            onChange={(e) => setDraft(e.target.value)}
            onBlur={commit}
            onKeyDown={(e) => {
              if (e.key === 'Enter') e.currentTarget.blur()
            }}
          />
        </label>
      )}
    </div>
  )
}
