import { useCallback, useMemo, useState } from 'react'
import { toggleSelection } from '../utils/media'

export function useMediaSelection() {
  const [selected, setSelected] = useState(() => new Set())
  const positions = useMemo(
    () => new Map(Array.from(selected, (item, i) => [item, i + 1])),
    [selected]
  )
  const toggleGroup = useCallback((items) => setSelected((prev) => toggleSelection(prev, items)), [])
  const toggle = useCallback((item) => toggleGroup([item]), [toggleGroup])
  const replace = useCallback((items = []) => setSelected(new Set(items)), [])
  return { selected, positions, toggle, toggleGroup, replace }
}
