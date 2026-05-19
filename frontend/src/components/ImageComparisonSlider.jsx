import { useState, useRef, useCallback, useEffect } from 'react'

export default function ImageComparisonSlider({ originalB64, annotatedB64 }) {
  const [pos,      setPos]      = useState(50)
  const [dragging, setDragging] = useState(false)
  const [hint,     setHint]     = useState(true)
  const wrapRef = useRef(null)

  const clamp = (v, lo, hi) => Math.max(lo, Math.min(hi, v))

  const move = useCallback((clientX) => {
    if (!wrapRef.current) return
    const { left, width } = wrapRef.current.getBoundingClientRect()
    setPos(clamp(((clientX - left) / width) * 100, 1, 99))
    setHint(false)
  }, [])

  const onMouseDown  = (e) => { setDragging(true);  move(e.clientX) }
  const onMouseMove  = (e) => { if (dragging) move(e.clientX) }
  const onMouseUp    = ()  => setDragging(false)
  const onTouchStart = (e) => { setDragging(true);  move(e.touches[0].clientX) }
  const onTouchMove  = (e) => { e.preventDefault(); if (dragging) move(e.touches[0].clientX) }
  const onTouchEnd   = ()  => setDragging(false)

  // Keyboard: arrow keys when handle is focused
  const onKeyDown = (e) => {
    if (e.key === 'ArrowLeft')  setPos(p => clamp(p - 2, 1, 99))
    if (e.key === 'ArrowRight') setPos(p => clamp(p + 2, 1, 99))
  }

  useEffect(() => {
    window.addEventListener('mouseup',   onMouseUp)
    window.addEventListener('touchend',  onTouchEnd)
    return () => {
      window.removeEventListener('mouseup',  onMouseUp)
      window.removeEventListener('touchend', onTouchEnd)
    }
  }, [])

  const src = (b64) => `data:image/jpeg;base64,${b64}`

  return (
    <div
      ref={wrapRef}
      className="relative w-full overflow-hidden rounded-xl border border-ink-200 shadow-sm
                 select-none touch-none"
      style={{ cursor: dragging ? 'ew-resize' : 'col-resize' }}
      onMouseDown={onMouseDown}
      onMouseMove={onMouseMove}
      onTouchStart={onTouchStart}
      onTouchMove={onTouchMove}
    >
      {/* Annotated (background) */}
      <img
        src={src(annotatedB64)}
        alt="Annotated lesion detection"
        className="w-full block max-h-[540px] object-contain"
        draggable={false}
      />

      {/* Original (clipped overlay) */}
      <img
        src={src(originalB64)}
        alt="Original uploaded photo"
        className="absolute inset-0 w-full h-full object-contain"
        style={{ clipPath: `inset(0 ${100 - pos}% 0 0)` }}
        draggable={false}
      />

      {/* Divider line */}
      <div
        className="absolute top-0 bottom-0 w-[2px] bg-brand-600 pointer-events-none"
        style={{ left: `${pos}%`, transform: 'translateX(-50%)', boxShadow: '0 0 10px rgba(180,95,75,0.45)' }}
      />

      {/* Drag handle */}
      <div
        role="slider"
        aria-label="Comparison slider"
        aria-valuemin={1}
        aria-valuemax={99}
        aria-valuenow={Math.round(pos)}
        tabIndex={0}
        onKeyDown={onKeyDown}
        className="absolute top-1/2 -translate-y-1/2 -translate-x-1/2
                   w-10 h-10 rounded-full bg-brand-600 shadow-brand
                   flex items-center justify-center text-white pointer-events-auto
                   focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-brand-500
                   ring-2 ring-white/60 transition-transform duration-100"
        style={{ left: `${pos}%`, transform: `translate(-50%, -50%) scale(${dragging ? 1.1 : 1})` }}
      >
        <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round">
          <path d="M8 6l-6 6 6 6M16 6l6 6-6 6" />
        </svg>
      </div>

      {/* Corner labels */}
      <div className="absolute top-3 left-3 text-[10px] font-bold uppercase tracking-wider
                      bg-surface/90 backdrop-blur-sm text-ink-700 px-2.5 py-1 rounded-full
                      border border-ink-200 pointer-events-none">
        Original
      </div>
      <div className="absolute top-3 right-3 text-[10px] font-bold uppercase tracking-wider
                      bg-surface/90 backdrop-blur-sm text-ink-700 px-2.5 py-1 rounded-full
                      border border-ink-200 pointer-events-none">
        Detected
      </div>

      {/* First-time hint */}
      {hint && (
        <div className="absolute bottom-4 left-1/2 -translate-x-1/2 text-[11px] font-medium
                        bg-ink-900/75 text-white px-3 py-1.5 rounded-full
                        backdrop-blur-sm pointer-events-none animate-pulse">
          Drag to compare
        </div>
      )}
    </div>
  )
}
