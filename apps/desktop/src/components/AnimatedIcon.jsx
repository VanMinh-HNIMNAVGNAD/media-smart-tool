import { useCallback, useEffect, useRef, useState } from 'react'
import UseAnimations from 'react-useanimations'

// Icon phản ứng khi rê chuột / focus vào CẢ nút chứa nó, không phải chỉ vào hình 12–16px
const HOST_SELECTOR = 'button, a, label, summary, [role="button"]'

const HOST_EVENTS = {
  click: 'onClick',
  mouseenter: 'onMouseEnter',
  mouseleave: 'onMouseLeave',
  pointerenter: 'onPointerEnter',
  focus: 'onFocus',
  blur: 'onBlur',
}

const prefersReducedMotion = () => window.matchMedia?.('(prefers-reduced-motion: reduce)').matches ?? false

function IconSpan({ handlers, animationProps }) {
  const { ref: attachPlayer, ...props } = animationProps
  const element = useRef(null)
  const latest = useRef(handlers)
  const setElement = useCallback(
    (node) => {
      element.current = node
      attachPlayer(node)
    },
    [attachPlayer]
  )

  useEffect(() => {
    latest.current = handlers
  })

  useEffect(() => {
    const host = element.current?.closest(HOST_SELECTOR)
    if (!host) return undefined
    const forward = (event) => latest.current[HOST_EVENTS[event.type]]?.(event)
    const types = Object.keys(HOST_EVENTS)
    types.forEach((type) => host.addEventListener(type, forward))
    return () => types.forEach((type) => host.removeEventListener(type, forward))
  }, [])

  return <span {...props} ref={setElement} />
}

/**
 * Icon động dùng chung. Mặc định đứng yên và chạy khi rê chuột vào nút chứa nó.
 *
 * - `active`: biến hình sang trạng thái thứ hai (icon dựng bằng `iconAnimation`).
 * - `loop`: chạy lặp, dùng cho việc đang diễn ra.
 * - `appear`: chạy một lần khi icon xuất hiện, dùng cho icon báo kết quả nằm ngoài nút.
 */
export default function AnimatedIcon({ animation, className = 'w-5 h-5', interaction, active, loop = false, appear = false }) {
  const [still] = useState(prefersReducedMotion)
  const autoplay = appear && !loop && !still ? true : undefined
  return (
    <UseAnimations
      animation={animation}
      interaction={loop ? 'loop' : interaction}
      active={active}
      autoplay={autoplay}
      className={`app-icon ${className}`}
      // Kích thước do className quyết định (w-4, browser-check-icon...), bỏ cỡ mặc định của thư viện
      style={{ width: undefined, height: undefined }}
      render={(handlers, animationProps) => <IconSpan handlers={handlers} animationProps={animationProps} />}
    />
  )
}
