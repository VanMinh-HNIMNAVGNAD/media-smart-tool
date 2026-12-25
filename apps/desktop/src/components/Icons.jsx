import { useEffect, useState } from 'react'
import alertCircle from 'react-useanimations/lib/alertCircle'
import clock from 'react-useanimations/lib/clock'
import download from 'react-useanimations/lib/download2'
import film from 'react-useanimations/lib/film'
import folder from 'react-useanimations/lib/folder'
import hash from 'react-useanimations/lib/hash'
import image from 'react-useanimations/lib/image'
import lock from 'react-useanimations/lib/lock'
import music from 'react-useanimations/lib/music'
import refresh from 'react-useanimations/lib/refreshCcw'
import save from 'react-useanimations/lib/save'
import settings from 'react-useanimations/lib/settings'
import { iconAnimation } from '../utils/iconAnimation'
import AnimatedIcon from './AnimatedIcon'

/* ── Icon có sẵn của react-useanimations ─────────────────────────────────── */

/**
 * Icon của thư viện vẽ trong khung 32 nhưng hình chỉ nằm ở vùng 24 giữa khung, nên trông nhỏ
 * hơn 25% so với icon tự vẽ. Cắt khung về 24 để mọi icon cùng cỡ với cùng một className.
 */
function cropped(animation) {
  const { animationData } = animation
  const inset = (animationData.w - 24) / 2
  const shift = ([x, y, ...rest]) => [x - inset, y - inset, ...rest]
  const layers = animationData.layers.map((layer) => {
    // Lớp có cha thì toạ độ tính theo cha, dời cha là đủ
    if (layer.parent !== undefined) return layer
    const position = layer.ks.p
    const k = position.a ? position.k.map((key) => (key.s ? { ...key, s: shift(key.s) } : key)) : shift(position.k)
    return { ...layer, ks: { ...layer.ks, p: { ...position, k } } }
  })
  return { ...animation, animationData: { ...animationData, w: 24, h: 24, layers } }
}

const ALERT = cropped(alertCircle)
const CLOCK = cropped(clock)
const DOWNLOAD = cropped(download)
const FILM = cropped(film)
const FOLDER = cropped(folder)
const HASH = cropped(hash)
const IMAGE = cropped(image)
const LOCK = cropped(lock)
const MUSIC = cropped(music)
const REFRESH = cropped(refresh)
const SAVE = cropped(save)
const SETTINGS = cropped(settings)

export const IconDownload = (props) => <AnimatedIcon animation={DOWNLOAD} interaction="hover-replay" {...props} />
export const IconAudio = (props) => <AnimatedIcon animation={MUSIC} interaction="hover-replay" {...props} />
export const IconVideo = (props) => <AnimatedIcon animation={FILM} interaction="hover-replay" {...props} />
export const IconImage = (props) => <AnimatedIcon animation={IMAGE} interaction="hover-replay" {...props} />
export const IconFolder = (props) => <AnimatedIcon animation={FOLDER} interaction="hover" {...props} />
export const IconNumbers = (props) => <AnimatedIcon animation={HASH} interaction="hover-replay" {...props} />
export const IconRefresh = (props) => <AnimatedIcon animation={REFRESH} interaction="hover-replay" {...props} />
export const IconAlertCircle = (props) => <AnimatedIcon animation={ALERT} interaction="hover-replay" {...props} />
export const IconHistory = (props) => <AnimatedIcon animation={CLOCK} interaction="hover-replay" {...props} />
export const IconLock = (props) => <AnimatedIcon animation={LOCK} interaction="hover" {...props} />
export const IconSave = (props) => <AnimatedIcon animation={SAVE} interaction="hover-replay" {...props} />
export const IconSettings = (props) => <AnimatedIcon animation={SETTINGS} interaction="hover" {...props} />

/* ── Icon tự vẽ: thư viện không có hình tương ứng ────────────────────────── */

const X_DOWN = 'M6 6L18 18'
const X_UP = 'M18 6L6 18'
const CHECK_MARK = 'M4 12L9 17L20 6'

const CLOSE = iconAnimation({ strokes: [[X_DOWN], [X_UP]], spin: [0, 90], frames: 20, interaction: 'hover-replay' })

const SUBTITLE = iconAnimation({
  strokes: [
    ['M4 4H20A2 2 0 0 1 22 6V18A2 2 0 0 1 20 20H4A2 2 0 0 1 2 18V6A2 2 0 0 1 4 4Z'],
    ['M7 11H17', 'M7 11H7.5', 'M7 11H17', 'M7 11H17'],
    ['M7 15H10', 'M7 15H7.5', 'M7 15H7.5', 'M7 15H10'],
    ['M14 15H17', 'M14 15H14.5', 'M14 15H14.5', 'M14 15H17'],
  ],
  frames: 48,
  interaction: 'hover-replay',
})

const COOKIE = iconAnimation({
  strokes: [
    ['M12 2A10 10 0 1 0 22 12A4 4 0 0 1 17 7A4 4 0 0 1 12 2'],
    ['M8.5 8.5L8.51 8.5'],
    ['M16 15.5L16.01 15.5'],
    ['M12 12L12.01 12'],
    ['M11 17L11.01 17'],
    ['M7 14L7.01 14'],
  ],
  spin: [0, -16, 12, -6, 0],
  frames: 48,
  interaction: 'hover-replay',
})

const TRASH = iconAnimation({
  strokes: [
    ['M3 6H21', 'M3.2 3.6L21 6'],
    ['M8 6V4A2 2 0 0 1 10 2H14A2 2 0 0 1 16 4V6', 'M8 4.2V3A1.8 1.8 0 0 1 10 1.3L14 1.9A1.8 1.8 0 0 1 16 4V5.3'],
    ['M5 6V20A2 2 0 0 0 7 22H17A2 2 0 0 0 19 20V6', 'M5 9V20A2 2 0 0 0 7 22H17A2 2 0 0 0 19 20V9'],
    ['M10 11V17', 'M10 13V18'],
    ['M14 11V17', 'M14 13V18'],
  ],
  frames: 16,
  interaction: 'hover',
})

const ZIP = iconAnimation({
  strokes: [
    ['M2 3H22V8H2Z', 'M2 1.5H22V5.5H2Z'],
    ['M4 8V21H20V8', 'M4 9V21H20V9'],
    ['M10 12H14', 'M10 15H14'],
  ],
  frames: 16,
  interaction: 'hover',
})

const INFO = iconAnimation({
  strokes: [
    ['M22 12A10 10 0 1 1 2 12A10 10 0 0 1 22 12'],
    ['M12 16V12', 'M12 16V13.5', 'M12 16V11.5', 'M12 16V12'],
    ['M12 8L12.01 8', 'M12 10.5L12.01 10.5', 'M12 7L12.01 7', 'M12 8L12.01 8'],
  ],
  frames: 36,
  interaction: 'hover-replay',
})

// Dấu ✓ tự vẽ ra từ điểm đầu bên trái
const CHECK = iconAnimation({ strokes: [['M4 12L4 12.01L4.01 12', CHECK_MARK]], frames: 22 })

export const IconTrash = (props) => <AnimatedIcon animation={TRASH} {...props} />
export const IconZip = (props) => <AnimatedIcon animation={ZIP} {...props} />
export const IconInfo = (props) => <AnimatedIcon animation={INFO} {...props} />
export const IconClose = (props) => <AnimatedIcon animation={CLOSE} {...props} />
export const IconSubtitle = (props) => <AnimatedIcon animation={SUBTITLE} {...props} />
export const IconCookie = (props) => <AnimatedIcon animation={COOKIE} {...props} />

/* ── Icon biến hình: một icon tự chuyển hình theo trạng thái ─────────────── */

const ARROW_HEAD = 'M7 10L12 15L17 10'
const ARROW_SHAFT = 'M12 3L12 15'
const TRAY = 'M3 15V19A2 2 0 0 0 5 21H19A2 2 0 0 0 21 19V15'

const DOWNLOAD_TO_CHECK = iconAnimation({
  strokes: [[ARROW_HEAD, CHECK_MARK], [ARROW_SHAFT, null], [TRAY, null]],
  frames: 28,
})
const DOWNLOAD_TO_CLOSE = iconAnimation({
  strokes: [[ARROW_HEAD, X_UP], [ARROW_SHAFT, X_DOWN], [TRAY, null]],
  frames: 28,
})

const THEME = iconAnimation({
  strokes: [
    // Mặt trời → mặt trăng: cùng điểm đầu bên phải và cùng chiều vẽ nên lõi "khuyết" dần
    ['M16 12A4 4 0 1 1 8 12A4 4 0 0 1 16 12', 'M21 12.79A9 9 0 1 1 11.21 3A7 7 0 0 0 21 12.79'],
    ['M12 2V4', null],
    ['M17.66 6.34L19.07 4.93', null],
    ['M20 12H22', null],
    ['M17.66 17.66L19.07 19.07', null],
    ['M12 20V22', null],
    ['M6.34 17.66L4.93 19.07', null],
    ['M4 12H2', null],
    ['M6.34 6.34L4.93 4.93', null],
  ],
  spin: [-90, 0],
  frames: 32,
})

const PASTE_TO_CLEAR = iconAnimation({
  strokes: [
    ['M8 4H6A2 2 0 0 0 4 6V20A2 2 0 0 0 6 22H18A2 2 0 0 0 20 20V6A2 2 0 0 0 18 4H16', X_DOWN],
    ['M9 2H15A1 1 0 0 1 16 3V5A1 1 0 0 1 15 6H9A1 1 0 0 1 8 5V3A1 1 0 0 1 9 2Z', X_UP],
  ],
  frames: 26,
})

const COPY_TO_CHECK = iconAnimation({
  strokes: [
    ['M11 9H20A2 2 0 0 1 22 11V20A2 2 0 0 1 20 22H11A2 2 0 0 1 9 20V11A2 2 0 0 1 11 9Z', CHECK_MARK],
    ['M5 15H4A2 2 0 0 1 2 13V4A2 2 0 0 1 4 2H13A2 2 0 0 1 15 4V5', null],
  ],
  frames: 26,
})

const CHEVRON = iconAnimation({ strokes: [['M6 9L12 15L18 9', 'M6 15L12 9L18 15']], frames: 18 })

const SCISSORS_TO_CLOSE = iconAnimation({
  strokes: [
    ['M20 4L8.12 15.88', X_UP],
    ['M8.12 8.12L12 12', 'M6 6L12 12'],
    ['M14.47 14.48L20 20', 'M12 12L18 18'],
    ['M9 6A3 3 0 1 1 3 6A3 3 0 0 1 9 6', null],
    ['M9 18A3 3 0 1 1 3 18A3 3 0 0 1 9 18', null],
  ],
  frames: 26,
})

const OPTIONS_TO_CLOSE = iconAnimation({
  strokes: [
    ['M12 7H21', X_UP],
    ['M3 17H12', X_DOWN],
    ['M3 7H6', null],
    ['M18 17H21', null],
    ['M12 7A3 3 0 1 1 6 7A3 3 0 0 1 12 7', null],
    ['M18 17A3 3 0 1 1 12 17A3 3 0 0 1 18 17', null],
  ],
  frames: 26,
})

/** Mặt trời ↔ mặt trăng. `moon` = hiện mặt trăng. */
export const IconTheme = ({ moon, ...props }) => <AnimatedIcon animation={THEME} active={Boolean(moon)} {...props} />

/** Dán ↔ ✕ của ô nhập. `filled` = ô đã có nội dung, bấm vào để xoá. */
export const IconPasteClear = ({ filled, ...props }) => (
  <AnimatedIcon animation={PASTE_TO_CLEAR} active={Boolean(filled)} {...props} />
)

/** Sao chép → ✓. */
export const IconCopy = ({ copied, ...props }) => (
  <AnimatedIcon animation={COPY_TO_CHECK} active={Boolean(copied)} {...props} />
)

/** Mũi tên xuống ↔ lên của danh sách thả. */
export const IconChevron = ({ open, ...props }) => <AnimatedIcon animation={CHEVRON} active={Boolean(open)} {...props} />

/** Kéo ↔ ✕ khi khung cắt đoạn đang mở. */
export const IconScissors = ({ open, ...props }) => (
  <AnimatedIcon animation={SCISSORS_TO_CLOSE} active={Boolean(open)} {...props} />
)

/** Thanh trượt ↔ ✕ khi bảng tuỳ chọn đang mở. */
export const IconOptions = ({ open, ...props }) => (
  <AnimatedIcon animation={OPTIONS_TO_CLOSE} active={Boolean(open)} {...props} />
)

/**
 * Trả về `value` trễ một khung hình. Trình phát cần được vẽ ở hình đầu trước rồi mới biến hình;
 * nhận hình mới và trạng thái mới cùng lúc thì nó dựng lại và nhảy thẳng tới hình cuối.
 */
function useNextFrame(value, initial) {
  const [delayed, setDelayed] = useState(initial)
  useEffect(() => {
    const frame = requestAnimationFrame(() => setDelayed(value))
    return () => cancelAnimationFrame(frame)
  }, [value])
  return delayed
}

/** Dấu ✓ tự vẽ một lần khi xuất hiện. */
export function IconCheck({ className = 'w-4 h-4' }) {
  const drawn = useNextFrame(true, false)
  return <AnimatedIcon animation={CHECK} active={drawn} className={className} />
}

/** Mũi tên tải (lặp) → ✓ khi xong, → ✕ khi lỗi / huỷ. `status`: 'running' | 'done' | 'failed'. */
export function IconDownloadStatus({ status, className = 'w-5 h-5' }) {
  const finished = status !== 'running'
  const morphed = useNextFrame(finished, finished)
  return (
    <AnimatedIcon
      animation={status === 'failed' ? DOWNLOAD_TO_CLOSE : DOWNLOAD_TO_CHECK}
      active={finished && morphed}
      className={`${className} ${finished ? '' : 'icon-downloading'}`}
    />
  )
}

/* ── Logo nền tảng: giữ nguyên hình thương hiệu ──────────────────────────── */

export function IconYouTube({ className = 'w-5 h-5' }) {
  return (
    <svg className={className} viewBox="0 0 24 24" fill="currentColor">
      <path d="M23.498 6.186a3.016 3.016 0 0 0-2.122-2.136C19.505 3.545 12 3.545 12 3.545s-7.505 0-9.377.505A3.017 3.017 0 0 0 .502 6.186C0 8.07 0 12 0 12s0 3.93.502 5.814a3.016 3.016 0 0 0 2.122 2.136c1.871.505 9.376.505 9.376.505s7.505 0 9.377-.505a3.015 3.015 0 0 0 2.122-2.136C24 15.93 24 12 24 12s0-3.93-.502-5.814zM9.545 15.568V8.432L15.818 12l-6.273 3.568z" />
    </svg>
  )
}

export function IconInstagram({ className = 'w-5 h-5' }) {
  return (
    <svg className={className} viewBox="0 0 24 24" fill="currentColor">
      <path d="M12 2.163c3.204 0 3.584.012 4.85.07 3.252.148 4.771 1.691 4.919 4.919.058 1.265.069 1.645.069 4.849 0 3.205-.012 3.584-.069 4.849-.149 3.225-1.664 4.771-4.919 4.919-1.266.058-1.644.07-4.85.07-3.204 0-3.584-.012-4.849-.07-3.26-.149-4.771-1.699-4.919-4.92-.058-1.265-.07-1.644-.07-4.849 0-3.204.013-3.583.07-4.849.149-3.227 1.664-4.771 4.919-4.919 1.266-.057 1.645-.069 4.849-.069zm0-2.163c-3.259 0-3.667.014-4.947.072-4.358.2-6.78 2.618-6.98 6.98-.059 1.281-.073 1.689-.073 4.948 0 3.259.014 3.668.072 4.948.2 4.358 2.618 6.78 6.98 6.98 1.281.058 1.689.072 4.948.072 3.259 0 3.668-.014 4.948-.072 4.354-.2 6.782-2.618 6.979-6.98.059-1.28.073-1.689.073-4.948 0-3.259-.014-3.667-.072-4.947-.196-4.354-2.617-6.78-6.979-6.98-1.281-.059-1.69-.073-4.949-.073zm0 5.838c-3.403 0-6.162 2.759-6.162 6.162s2.759 6.163 6.162 6.163 6.162-2.759 6.162-6.163c0-3.403-2.759-6.162-6.162-6.162zm0 10.162c-2.209 0-4-1.79-4-4 0-2.209 1.791-4 4-4s4 1.791 4 4c0 2.21-1.791 4-4 4zm6.406-11.845c-.796 0-1.441.645-1.441 1.44s.645 1.44 1.441 1.44c.795 0 1.439-.645 1.439-1.44s-.644-1.44-1.439-1.44z" />
    </svg>
  )
}

export function IconFacebook({ className = 'w-5 h-5' }) {
  return (
    <svg className={className} viewBox="0 0 24 24" fill="currentColor">
      <path d="M24 12.073c0-6.627-5.373-12-12-12s-12 5.373-12 12c0 5.99 4.388 10.954 10.125 11.854v-8.385H7.078v-3.47h3.047V9.43c0-3.007 1.792-4.669 4.533-4.669 1.312 0 2.686.235 2.686.235v2.953H15.83c-1.491 0-1.956.925-1.956 1.874v2.25h3.328l-.532 3.47h-2.796v8.385C19.612 23.027 24 18.062 24 12.073z" />
    </svg>
  )
}

export function IconX({ className = 'w-5 h-5' }) {
  return (
    <svg className={className} viewBox="0 0 24 24" fill="currentColor">
      <path d="M18.244 2.25h3.308l-7.227 8.26 8.502 11.24H16.17l-5.214-6.817L4.99 21.75H1.68l7.73-8.835L1.254 2.25H8.08l4.713 6.231zm-1.161 17.52h1.833L7.084 4.126H5.117z" />
    </svg>
  )
}

export function IconTikTok({ className = 'w-5 h-5' }) {
  return (
    <svg className={className} viewBox="0 0 24 24" fill="currentColor">
      <path d="M12.525.02c1.31-.02 2.61-.01 3.91-.02.08 1.53.63 3.09 1.75 4.17 1.12 1.11 2.7 1.62 4.24 1.79v4.03c-1.44-.05-2.89-.35-4.2-.97-.57-.26-1.1-.59-1.62-1.01v8.42c-.01 2.37-.9 4.67-2.5 6.32-1.6 1.66-3.87 2.61-6.19 2.63-2.31.02-4.59-.87-6.23-2.5-1.65-1.62-2.58-3.9-2.59-6.22 0-2.32.91-4.6 2.54-6.24 1.63-1.65 3.9-2.58 6.23-2.6.54 0 1.09.05 1.62.15v4.13c-.49-.15-1-.22-1.52-.22-1.17 0-2.33.45-3.17 1.28-.84.83-1.31 1.98-1.32 3.16 0 1.18.47 2.33 1.31 3.16.84.83 2 1.29 3.18 1.28 1.18 0 2.33-.46 3.17-1.29.84-.83 1.31-1.98 1.32-3.16V.02z" />
    </svg>
  )
}

export function IconPinterest({ className = 'w-5 h-5' }) {
  return (
    <svg className={className} viewBox="0 0 24 24" fill="currentColor">
      <path d="M12 0C5.373 0 0 5.372 0 12c0 5.084 3.163 9.426 7.627 11.174-.105-.949-.2-2.405.042-3.441.218-.937 1.407-5.965 1.407-5.965s-.359-.719-.359-1.782c0-1.668.967-2.914 2.171-2.914 1.023 0 1.518.769 1.518 1.69 0 1.029-.655 2.568-.994 3.995-.283 1.194.599 2.169 1.777 2.169 2.133 0 3.772-2.249 3.772-5.495 0-2.873-2.064-4.882-5.012-4.882-3.414 0-5.418 2.561-5.418 5.207 0 1.031.397 2.138.893 2.738a.36.36 0 0 1 .083.345l-.333 1.36c-.053.22-.174.267-.402.161-1.499-.698-2.436-2.889-2.436-4.649 0-3.785 2.75-7.262 7.929-7.262 4.163 0 7.398 2.967 7.398 6.931 0 4.136-2.607 7.464-6.227 7.464-1.216 0-2.359-.631-2.75-1.378l-.748 2.853c-.271 1.043-1.002 2.35-1.492 3.146C9.57 23.812 10.763 24 12 24c6.627 0 12-5.373 12-12 0-6.628-5.373-12-12-12z" />
    </svg>
  )
}

export function IconReddit({ className = 'w-5 h-5' }) {
  return (
    <svg className={className} viewBox="0 0 24 24" fill="currentColor">
      <path d="M12 0A12 12 0 0 0 0 12a12 12 0 0 0 12 12 12 12 0 0 0 12-12A12 12 0 0 0 12 0zm5.01 4.744c.688 0 1.25.561 1.25 1.249a1.25 1.25 0 0 1-2.498.056l-2.597-.547-.8 3.747c1.824.07 3.48.632 4.674 1.488.308-.309.73-.491 1.207-.491.968 0 1.754.786 1.754 1.754 0 .716-.435 1.333-1.01 1.614a3.111 3.111 0 0 1 .042.52c0 2.694-3.13 4.87-7.004 4.87-3.874 0-7.004-2.176-7.004-4.87 0-.183.015-.366.043-.534A1.748 1.748 0 0 1 4.028 12c0-.968.786-1.754 1.754-1.754.463 0 .898.196 1.207.49 1.207-.883 2.878-1.43 4.744-1.487l.885-4.182a.342.342 0 0 1 .14-.197.35.35 0 0 1 .238-.042l2.906.617a1.214 1.214 0 0 1 1.108-.701zM9.25 12C8.561 12 8 12.562 8 13.25c0 .687.561 1.248 1.25 1.248.687 0 1.248-.561 1.248-1.249 0-.688-.561-1.249-1.249-1.249zm5.5 0c-.687 0-1.248.561-1.248 1.25 0 .687.561 1.248 1.249 1.248.688 0 1.249-.561 1.249-1.249 0-.687-.562-1.249-1.25-1.249zm-5.466 3.99a.327.327 0 0 0-.231.094.33.33 0 0 0 0 .463c.842.842 2.484.913 2.961.913.477 0 2.105-.056 2.961-.913a.361.361 0 0 0 .029-.463.33.33 0 0 0-.464 0c-.547.533-1.684.73-2.512.73-.828 0-1.979-.196-2.512-.73a.326.326 0 0 0-.232-.095z" />
    </svg>
  )
}

export function IconSoundcloud({ className = 'w-5 h-5' }) {
  return (
    <svg className={className} viewBox="0 0 24 24" fill="currentColor">
      <path d="M11.56 8.87V17h8.77c2.03 0 3.67-1.64 3.67-3.67 0-1.93-1.49-3.52-3.38-3.65-.21-2.68-2.45-4.81-5.18-4.81-1.35 0-2.59.52-3.53 1.37-.12.87-.27 1.78-.35 2.63zm-1.81.93c-.11-1.04-.3-1.89-.54-2.43-.1-.23-.3-.37-.53-.37-.16 0-.32.08-.41.22-.44.69-.73 1.95-.87 3.32l.24 6.46h1.79l.32-7.2zm-3.59.9c-.08-.73-.2-1.33-.37-1.74-.09-.22-.28-.36-.51-.36-.15 0-.3.07-.39.2-.35.53-.59 1.45-.72 2.45l.23 5.55h1.53l.23-6.1zm-3.47 1.2c-.06-.51-.15-.94-.27-1.24-.08-.21-.26-.34-.48-.34-.14 0-.28.06-.37.18-.28.4-.48 1.07-.6 1.8l.21 4.71h1.3l.21-5.11zm-3.27 1.4c-.05-.36-.11-.67-.2-.88-.07-.19-.24-.31-.44-.31-.13 0-.25.06-.34.16-.21.29-.37.76-.46 1.28l.19 3.86h1.07l.18-4.11z" />
    </svg>
  )
}

export function IconTwitch({ className = 'w-5 h-5' }) {
  return (
    <svg className={className} viewBox="0 0 24 24" fill="currentColor">
      <path d="M11.571 4.714h1.715v5.143H11.57zm4.715 0H18v5.143h-1.714zM6 0L1.714 4.286v15.428h5.143V24l4.286-4.286h3.428L22.286 12V0zm14.571 11.143l-3.428 3.428h-3.429l-3 3v-3H6.857V1.714h13.714Z" />
    </svg>
  )
}

export function IconDailymotion({ className = 'w-5 h-5' }) {
  return (
    <svg className={className} viewBox="0 0 24 24" fill="currentColor">
      <path d="M19.98 16.275c-.886.784-2.012 1.176-3.38 1.176-1.036 0-1.923-.23-2.66-.692-.738-.46-1.282-1.11-1.634-1.947V24H8.384V6.549h3.922v2.09c.352-.837.896-1.486 1.634-1.948.737-.46 1.624-.691 2.66-.691 1.368 0 2.494.392 3.38 1.176.886.784 1.329 1.954 1.329 3.51v2.079c0 1.556-.443 2.726-1.329 3.51zm-4.045-2.585v-3.38c0-.608-.135-1.06-.405-1.359-.27-.298-.67-.447-1.199-.447-.53 0-.93.149-1.2.447-.27.298-.405.751-.405 1.36v3.379c0 .608.135 1.061.405 1.36.27.298.67.447 1.2.447.53 0 .93-.149 1.2-.447.27-.299.404-.752.404-1.36z" />
    </svg>
  )
}

export function IconBilibili({ className = 'w-5 h-5' }) {
  return (
    <svg className={className} viewBox="0 0 24 24" fill="currentColor">
      <path d="M17.813 4.653h.854c1.51.054 2.769.578 3.774 1.574 1.004.995 1.524 2.249 1.56 3.76v7.36c-.036 1.51-.556 2.769-1.56 3.773s-2.264 1.524-3.774 1.56H5.333c-1.51-.036-2.769-.556-3.773-1.56S.036 18.857 0 17.347V9.987c.036-1.511.556-2.765 1.56-3.76 1.004-.996 2.263-1.52 3.773-1.574h.774l-1.174-1.12a1.234 1.234 0 0 1-.373-.906c0-.356.124-.658.373-.907l.027-.027c.267-.249.573-.373.92-.373.347 0 .653.124.92.373L9.653 4.44c.071.071.134.142.187.213h4.32c.053-.071.116-.142.187-.213l2.827-2.787c.266-.249.573-.373.92-.373.347 0 .653.124.92.373l.027.027c.249.249.373.551.373.907 0 .355-.124.657-.373.906zM5.333 7.24c-.746.018-1.373.276-1.88.773-.506.498-.769 1.12-.786 1.867v7.573c.017.747.28 1.373.786 1.88.507.507 1.134.764 1.88.773h13.334c.746-.009 1.373-.266 1.88-.773.506-.507.769-1.133.786-1.88V9.88c-.017-.747-.28-1.369-.786-1.867-.507-.497-1.134-.755-1.88-.773zm2.56 3.947c.569 0 1.031.462 1.031 1.031v1.898c0 .57-.462 1.031-1.031 1.031s-1.031-.462-1.031-1.031v-1.898c0-.57.462-1.031 1.031-1.031zm8.214 0c.568 0 1.031.462 1.031 1.031v1.898c0 .57-.463 1.031-1.031 1.031-.57 0-1.031-.462-1.031-1.031v-1.898c0-.57.462-1.031 1.031-1.031z" />
    </svg>
  )
}

export function IconMovie({ className = 'w-5 h-5' }) {
  return (
    <svg className={className} viewBox="0 0 24 24" fill="currentColor">
      <path d="M18 4l2 4h-3l-2-4h-2l2 4h-3l-2-4H8l2 4H7L5 4H4c-1.1 0-1.99.9-1.99 2L2 18c0 1.1.9 2 2 2h16c1.1 0 2-.9 2-2V4h-4z" />
    </svg>
  )
}
