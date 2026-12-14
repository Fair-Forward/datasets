import { useId, useLayoutEffect, useRef, useState } from 'react'

// A filter that takes several values: a squared trigger ("type: any", "type: Voice", "type: 2 selected")
// opening a floating list of checkboxes. The list stays open while ticking; Escape closes it and
// returns focus to the trigger; a click outside or focus leaving it closes it too.
const MultiSelect = ({ name, label, options, selected, onChange }) => {
  const [open, setOpen] = useState(false)
  const [alignRight, setAlignRight] = useState(false)
  const rootRef = useRef(null)
  const triggerRef = useRef(null)
  const panelRef = useRef(null)
  const panelId = useId()

  const labelOf = (value) => options.find(o => o.value === value)?.label || value
  const summary = selected.length === 0 ? 'any'
    : selected.length === 1 ? labelOf(selected[0])
      : `${selected.length} selected`

  const toggle = (value) =>
    onChange(selected.includes(value) ? selected.filter(v => v !== value) : [...selected, value])

  // A list that would run past the right edge of the window opens leftwards instead. Measured from
  // the trigger, so the answer does not depend on which side the list opened on last time.
  useLayoutEffect(() => {
    if (!open || !panelRef.current || !rootRef.current) return
    const { left } = rootRef.current.getBoundingClientRect()
    setAlignRight(left + panelRef.current.offsetWidth > document.documentElement.clientWidth - 8)
  }, [open])

  useLayoutEffect(() => {
    if (!open) return undefined
    const onPointerDown = (e) => { if (!rootRef.current?.contains(e.target)) setOpen(false) }
    document.addEventListener('pointerdown', onPointerDown)
    return () => document.removeEventListener('pointerdown', onPointerDown)
  }, [open])

  const onKeyDown = (e) => {
    if (e.key === 'Escape' && open) {
      e.stopPropagation()
      setOpen(false)
      triggerRef.current?.focus()
    }
  }

  const onBlur = (e) => {
    if (open && e.relatedTarget && !rootRef.current?.contains(e.relatedTarget)) setOpen(false)
  }

  return (
    <div className="multi-select" ref={rootRef} onKeyDown={onKeyDown} onBlur={onBlur}>
      <button
        type="button"
        ref={triggerRef}
        className={`filter-chip multi-select-trigger${selected.length ? ' has-value' : ''}`}
        aria-label={`${label}: ${summary}`}
        aria-expanded={open}
        aria-controls={open ? panelId : undefined}
        onClick={() => setOpen(o => !o)}
      >
        {name}: {summary}
      </button>
      {open && (
        <div
          className={`multi-select-panel${alignRight ? ' align-right' : ''}`}
          id={panelId}
          ref={panelRef}
        >
          <fieldset>
            <legend className="sr-only">{label}</legend>
            {options.map(o => (
              <label key={o.value} className={`multi-select-option${o.depth ? ' nested' : ''}`}>
                <input
                  type="checkbox"
                  checked={selected.includes(o.value)}
                  onChange={() => toggle(o.value)}
                />
                <span>{o.label || o.value}</span>
              </label>
            ))}
          </fieldset>
        </div>
      )}
    </div>
  )
}

export default MultiSelect
