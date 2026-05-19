import { useState, useRef, useCallback } from 'react'
import { ACCEPTED_IMAGE_TYPES, validateImageFile } from '../api.js'

const SKIN_TYPES = ['oily', 'dry', 'combination', 'sensitive', 'normal']

export default function UploadPanel({ onAnalyze, settings, onSettingsChange }) {
  const [dragging, setDragging] = useState(false)
  const [showDisc, setShowDisc] = useState(false)
  const [showAdv,  setShowAdv]  = useState(false)
  const [uploadError, setUploadError] = useState(null)
  const inputRef = useRef(null)

  const handleFile = useCallback(async (file) => {
    if (!file) return
    setUploadError(null)

    const validationError = await validateImageFile(file)
    if (validationError) {
      setUploadError(validationError)
      return
    }

    onAnalyze(file)
  }, [onAnalyze])

  const onDrop = (e) => {
    e.preventDefault()
    setDragging(false)
    handleFile(e.dataTransfer.files[0])
  }

  // Keyboard activation for the dropzone
  const onDropzoneKeyDown = (e) => {
    if (e.key === 'Enter' || e.key === ' ') {
      e.preventDefault()
      inputRef.current?.click()
    }
  }

  return (
    <section className="grid grid-cols-1 lg:grid-cols-5 gap-5 mb-8" id="upload-section">
      {/* -- Left: Dropzone + settings -- */}
      <div className="lg:col-span-3 flex flex-col gap-3">

        {/* Dropzone - semantic role=button for keyboard access */}
        <div
          role="button"
          tabIndex={0}
          aria-label="Upload a face photo - click or press Enter to browse"
          className={[
            'relative border-[1.5px] border-dashed rounded-xl',
            'flex flex-col items-center justify-center gap-3',
            'min-h-[200px] p-8 text-center cursor-pointer',
            'transition-all duration-200 outline-none',
            'focus-visible:ring-2 focus-visible:ring-brand-500/40 focus-visible:ring-offset-2',
            dragging
              ? 'border-brand-500 bg-brand-50 shadow-[0_0_0_4px_rgba(185,106,85,0.10)]'
              : 'border-ink-300 bg-soft hover:border-brand-500 hover:bg-brand-50 hover:shadow-[0_0_0_4px_rgba(185,106,85,0.08)]',
          ].join(' ')}
          onDragOver={(e) => { e.preventDefault(); setDragging(true) }}
          onDragLeave={() => setDragging(false)}
          onDrop={onDrop}
          onClick={() => inputRef.current?.click()}
          onKeyDown={onDropzoneKeyDown}
        >
          <div className="w-14 h-14 rounded-xl bg-brand-50 border border-brand-100 flex items-center justify-center">
            <i className="ti ti-photo-up text-3xl text-brand-500" aria-hidden="true" />
          </div>
          <div>
            <p className="font-semibold text-[15px] text-ink-700 mb-0.5">Upload a clear face photo</p>
            <p className="text-sm text-ink-500">Drag and drop or click to browse | JPG or PNG</p>
            <p className="text-xs text-ink-400 mt-1">Front or side angle | natural lighting | no filters | under 20 MB</p>
          </div>
          {uploadError && (
            <div role="alert" className="banner-warn rounded-md w-full max-w-md text-left">
              {uploadError}
            </div>
          )}
          <input
            ref={inputRef}
            id="upload-file-input"
            type="file"
            accept={ACCEPTED_IMAGE_TYPES}
            className="hidden"
            aria-hidden="true"
            tabIndex={-1}
            onChange={(e) => {
              handleFile(e.target.files[0])
              e.target.value = ''
            }}
          />
        </div>

        {/* Disclaimer bar */}
        <div className="flex flex-wrap items-center gap-x-3 gap-y-1 px-1 text-xs text-ink-400">
          <span className="font-semibold text-ink-600">Research preview</span>
          <span aria-hidden="true">|</span>
          <span>Educational skin analysis only</span>
          <span aria-hidden="true">|</span>
          <span>Not a medical diagnosis</span>
          <button
            onClick={() => setShowDisc(v => !v)}
            aria-expanded={showDisc}
            aria-controls="disclosure-panel"
            className="text-brand-600 underline underline-offset-2 hover:text-brand-700
                       ml-auto focus-visible:outline-none focus-visible:ring-2
                       focus-visible:ring-brand-500 rounded-sm"
          >
            {showDisc ? 'Close' : 'Learn more'}
          </button>
        </div>

        {/* Disclosure card */}
        {showDisc && (
          <div id="disclosure-panel" className="card p-5 text-sm text-ink-700 leading-relaxed space-y-4 fade-in">
            <p className="font-display text-base font-normal tracking-tight text-ink-900">About AcneScope</p>
            {[
              ['What this tool does',
               'Uses a YOLOv8m-seg model to count and classify visible lesions, estimate inflammation from pixel redness, detect skin tone via ITA from L*a*b* colour space, and score texture roughness (GLCM + LBP). All computed from the uploaded image only.'],
              ['Is this a medical diagnosis?',
               'No. AcneScope is an educational research tool, not a clinical diagnostic system. Severity grades are IGA-inspired but not clinically validated on this model.'],
              ['AI limitations',
               'Detection accuracy varies with lighting, resolution, angle, and skin type. The model may miss lesions or misclassify types under non-ideal conditions.'],
              ['Photo storage & privacy',
               'Photos are processed in-session only. No images are stored server-side. Progress history is saved locally in your browser if you use progress tracking.'],
              ['When to see a dermatologist',
               'Seek professional advice for severe, cystic, or persistent acne; acne causing scarring; or acne unresponsive to OTC treatment after 8-12 weeks.'],
            ].map(([title, body]) => (
              <div key={title}>
                <p className="font-semibold text-ink-800 mb-0.5">{title}</p>
                <p className="text-ink-600 text-[13px] leading-relaxed">{body}</p>
              </div>
            ))}
          </div>
        )}

        {/* Advanced settings */}
        <div>
          <button
            onClick={() => setShowAdv(v => !v)}
            aria-expanded={showAdv}
            aria-controls="advanced-settings-panel"
            className="text-xs text-ink-500 hover:text-ink-700 flex items-center gap-1.5
                       transition-colors focus-visible:outline-none focus-visible:ring-2
                       focus-visible:ring-brand-500 rounded-sm"
          >
            <i className={`ti ${showAdv ? 'ti-chevron-up' : 'ti-chevron-down'} text-sm`} aria-hidden="true" />
            Detection settings
          </button>

          {showAdv && (
            <div id="advanced-settings-panel" className="mt-3 card p-4 grid grid-cols-2 gap-4 fade-in">
              <label className="flex flex-col gap-1.5">
                <span className="text-[11px] font-semibold text-ink-500">
                  Confidence threshold: <strong>{settings.conf.toFixed(2)}</strong>
                </span>
                <input type="range" min="0.10" max="0.90" step="0.05"
                       value={settings.conf}
                       onChange={e => onSettingsChange(s => ({ ...s, conf: +e.target.value }))}
                       className="accent-brand-600 w-full h-5" />
              </label>
              <label className="flex flex-col gap-1.5">
                <span className="text-[11px] font-semibold text-ink-500">
                  IoU threshold: <strong>{settings.iou.toFixed(2)}</strong>
                </span>
                <input type="range" min="0.10" max="0.90" step="0.05"
                       value={settings.iou}
                       onChange={e => onSettingsChange(s => ({ ...s, iou: +e.target.value }))}
                       className="accent-brand-600 w-full h-5" />
              </label>
              <label className="flex flex-col gap-1.5">
                <span className="text-[11px] font-semibold text-ink-500">Skin type</span>
                <select value={settings.skinType}
                        onChange={e => onSettingsChange(s => ({ ...s, skinType: e.target.value }))}
                        className="border border-ink-200 rounded-md text-sm px-3 py-1.5 bg-surface
                                   focus-visible:outline-none focus-visible:border-brand-500 focus-visible:ring-2 focus-visible:ring-brand-500/20">
                  {SKIN_TYPES.map(t => (
                    <option key={t} value={t}>{t.charAt(0).toUpperCase() + t.slice(1)}</option>
                  ))}
                </select>
              </label>
              <label className="flex items-center gap-2 mt-4 cursor-pointer">
                <input type="checkbox" checked={settings.showMasks}
                       onChange={e => onSettingsChange(s => ({ ...s, showMasks: e.target.checked }))}
                       className="accent-brand-600 w-4 h-4 rounded" />
                <span className="text-sm text-ink-700">Segmentation masks</span>
              </label>
            </div>
          )}
        </div>
      </div>

      {/* -- Right: Photo guidelines -- */}
      <div className="lg:col-span-2 card p-5" role="complementary" aria-label="Photo guidelines">
        <p className="card-title">Photo guidelines</p>

        <p className="text-[11px] font-bold uppercase tracking-wider text-success-600 mb-2">Good photo</p>
        {[
          'Natural, even lighting - no harsh flash',
          'Face clearly visible, front or side angle',
          '640 px resolution or higher',
          'One person in frame',
        ].map(g => (
          <div key={g} className="flex gap-2 mb-1.5 text-[13px]">
            <i className="ti ti-check text-success-600 flex-shrink-0 mt-0.5" aria-hidden="true" />
            <span className="text-ink-600">{g}</span>
          </div>
        ))}

        <p className="text-[11px] font-bold uppercase tracking-wider text-danger-600 mt-4 mb-2">Avoid</p>
        {[
          'Heavy filters or beauty modes',
          'Very dark or overexposed lighting',
          'Blurry or obstructed face',
          'Makeup covering lesions',
        ].map(g => (
          <div key={g} className="flex gap-2 mb-1.5 text-[13px]">
            <i className="ti ti-x text-danger-600 flex-shrink-0 mt-0.5" aria-hidden="true" />
            <span className="text-ink-600">{g}</span>
          </div>
        ))}
      </div>
    </section>
  )
}
