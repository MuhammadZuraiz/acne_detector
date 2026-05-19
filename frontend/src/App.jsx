import { useState, useCallback, useEffect, useRef } from 'react'
import Hero           from './components/Hero.jsx'
import UploadPanel    from './components/UploadPanel.jsx'
import MetricsRow     from './components/MetricsRow.jsx'
import ResultDashboard from './components/ResultDashboard.jsx'
import { analyzeImage } from './api.js'

// -- Step labels shown during analysis ----------------------------------------
const STEPS = [
  'Uploading image...',
  'Checking image quality...',
  'Detecting lesions...',
  'Scoring inflammation...',
  'Estimating skin tone...',
  'Analysing texture...',
  'Generating treatment plan...',
  'Preparing report...',
]

// -- Skeleton loader shown while analysis runs ---------------------------------
function SkeletonDashboard({ step, elapsed }) {
  return (
    <div className="mt-6 space-y-5" aria-live="polite" aria-label="Analysing image">
      {/* Step indicator */}
      <div className="flex items-center gap-3 py-3">
        <div className="spinner" />
        <p className="text-ink-600 text-sm font-medium">{step}</p>
        <div className="flex gap-1 ml-auto">
          {[0, 1, 2].map(i => (
            <span key={i} className="dot-bounce w-1.5 h-1.5 rounded-full bg-brand-400 inline-block"
                  style={{ animationDelay: `${i * 0.2}s` }} />
          ))}
        </div>
      </div>

      {/* Long-running fallback */}
      {elapsed >= 16 && (
        <div className="banner-caution rounded-r-md text-sm fade-in">
          This is taking longer than expected. You can keep this page open, or
          try a smaller image (under 5 MB is ideal) for faster results.
        </div>
      )}

      {/* Metric card skeletons */}
      <div className="grid grid-cols-2 md:grid-cols-5 gap-3">
        {Array.from({ length: 5 }).map((_, i) => (
          <div key={i} className="card p-5 min-h-[96px] flex flex-col items-center justify-center gap-3">
            <div className="skeleton h-8 w-14 rounded-md" />
            <div className="skeleton-text w-16" />
          </div>
        ))}
      </div>

      {/* Image + insight panel skeleton */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        <div className="lg:col-span-8 skeleton rounded-xl" style={{ aspectRatio: '4/3', minHeight: 240 }} />
        <div className="lg:col-span-4 card p-5 space-y-4">
          <div className="skeleton-text w-20" />
          <div className="skeleton h-7 w-28 rounded-md" />
          <div className="skeleton-text w-full" />
          <div className="skeleton-text w-4/5" />
          <div className="skeleton-text w-3/5" />
        </div>
      </div>

      {/* Card skeletons */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        {[0, 1].map(i => (
          <div key={i} className="card p-5 space-y-3">
            <div className="skeleton-text w-24" />
            <div className="skeleton h-20 w-full rounded-md" />
            <div className="skeleton-text w-full" />
            <div className="skeleton-text w-2/3" />
          </div>
        ))}
      </div>

      {/* Chart skeleton */}
      <div className="card p-5 space-y-3">
        <div className="skeleton-text w-32" />
        <div className="skeleton h-28 w-full rounded-md" />
      </div>
    </div>
  )
}

// -- Empty state: no lesions detected -----------------------------------------
function NoLesionsState({ onReset }) {
  return (
    <div className="mt-8 empty-state max-w-md mx-auto fade-in">
      <div className="empty-icon">
        <i className="ti ti-circle-check text-2xl text-success-600" aria-hidden="true" />
      </div>
      <p className="empty-title text-success-700">No visible acne lesions detected</p>
      <p className="empty-body mb-6">
        We did not detect clear acne lesions in this image. This may mean your skin is
        clear, or the image quality, lighting, or angle made detection uncertain.
      </p>
      <ul className="text-left text-xs text-ink-400 space-y-1.5 mb-6 w-full max-w-xs">
        {[
          'Try better, more even lighting',
          'Use closer face framing',
          'Avoid blur, filters, or heavy makeup',
          'Lower the confidence threshold in settings',
        ].map(tip => (
          <li key={tip} className="flex gap-2">
            <span className="text-brand-400 flex-shrink-0">{'->'}</span>{tip}
          </li>
        ))}
      </ul>
      <button onClick={onReset} className="btn-primary text-sm">
        Upload another photo
      </button>
    </div>
  )
}

// -- Error state ---------------------------------------------------------------
function ErrorState({ message, onReset }) {
  const isLowConf = message?.toLowerCase().includes('confidence') ||
                    message?.toLowerCase().includes('quality')
  return (
    <div className="mt-8 empty-state max-w-md mx-auto fade-in border-danger-100 bg-danger-50">
      <div className="empty-icon bg-danger-50 border-danger-100">
        <i className="ti ti-alert-circle text-2xl text-danger-600" aria-hidden="true" />
      </div>
      <p className="empty-title text-danger-700">
        {isLowConf ? 'Result needs review' : 'Analysis failed'}
      </p>
      <p className="empty-body mb-2">
        {isLowConf
          ? 'The image quality or lighting made detection uncertain. Try a clearer image before relying on this report.'
          : 'We could not complete the scan. Please try again with a JPG or PNG under 20 MB in good lighting.'}
      </p>
      {message && !isLowConf && (
        <p className="text-xs text-danger-500 font-mono bg-danger-50 rounded px-3 py-2 mb-4 max-w-xs break-all">
          {message}
        </p>
      )}
      <div className="flex gap-3 flex-wrap justify-center mt-4">
        <button onClick={onReset} className="btn-primary text-sm">
          {isLowConf ? 'Upload clearer photo' : 'Try again'}
        </button>
      </div>
    </div>
  )
}

// -- Main App ------------------------------------------------------------------
export default function App() {
  const [result,       setResult]       = useState(null)
  const [loading,      setLoading]      = useState(false)
  const [loadStep,     setLoadStep]     = useState(STEPS[0])
  const [elapsed,      setElapsed]      = useState(0)
  const [error,        setError]        = useState(null)
  const [uploadedFile, setUploadedFile] = useState(null)
  const elapsedRef = useRef(0)

  const [settings, setSettings] = useState({
    conf:      0.40,
    iou:       0.45,
    skinType:  'oily',
    showMasks: true,
  })

  // Elapsed timer while loading
  useEffect(() => {
    if (!loading) { elapsedRef.current = 0; setElapsed(0); return }
    const interval = setInterval(() => {
      elapsedRef.current += 1
      setElapsed(elapsedRef.current)
    }, 1000)
    return () => clearInterval(interval)
  }, [loading])

  const handleAnalyze = useCallback(async (file) => {
    setUploadedFile(file)
    setLoading(true)
    setError(null)
    setResult(null)

    // Cycle through steps
    let stepIdx = 0
    setLoadStep(STEPS[0])
    const stepInterval = setInterval(() => {
      stepIdx = Math.min(stepIdx + 1, STEPS.length - 1)
      setLoadStep(STEPS[stepIdx])
    }, 1200)

    try {
      const data = await analyzeImage(file, settings)
      clearInterval(stepInterval)
      setLoadStep('Preparing report...')
      await new Promise(r => setTimeout(r, 350))
      setResult(data)
    } catch (e) {
      clearInterval(stepInterval)
      setError(e.message ?? 'Unexpected error')
    } finally {
      setLoading(false)
    }
  }, [settings])

  const handleReset = useCallback(() => {
    setResult(null)
    setError(null)
    setUploadedFile(null)
    setLoadStep(STEPS[0])
    setElapsed(0)
  }, [])

  const noLesions = result && result.lesion_count === 0

  return (
    <div className="min-h-screen bg-page font-ui">

      {/* -- Nav -- */}
      <header className="border-b border-ink-200 bg-surface/90 backdrop-blur-sm sticky top-0 z-40">
        <div className="max-w-content mx-auto px-5 md:px-10 flex items-center justify-between h-14">
          <div className="font-display text-xl tracking-tight select-none">
            Acne<span className="text-brand-600">Scope</span>
          </div>
          <div className="flex items-center gap-3">
            {(result || error) && (
              <button onClick={handleReset} className="btn-ghost text-sm h-9 px-3">
                <i className="ti ti-arrow-left mr-1.5" aria-hidden="true" />
                New analysis
              </button>
            )}
            <span className="hidden sm:block text-[10px] font-bold tracking-[0.12em] uppercase
                             text-ink-500 bg-muted border border-ink-200 rounded-full px-3 py-1.5">
              Research Preview
            </span>
          </div>
        </div>
      </header>

      <main className="max-w-content mx-auto px-5 md:px-10 pb-24">

        {/* -- 1. Landing - hero + upload -- */}
        {!result && !loading && !error && (
          <>
            <Hero />
            <UploadPanel
              onAnalyze={handleAnalyze}
              settings={settings}
              onSettingsChange={setSettings}
            />
          </>
        )}

        {/* -- 2. Loading skeleton -- */}
        {loading && (
          <SkeletonDashboard step={loadStep} elapsed={elapsed} />
        )}

        {/* -- 3. Error -- */}
        {error && !loading && (
          <>
            <UploadPanel
              onAnalyze={handleAnalyze}
              settings={settings}
              onSettingsChange={setSettings}
              compact
            />
            <ErrorState message={error} onReset={handleReset} />
          </>
        )}

        {/* -- 4. No lesions -- */}
        {noLesions && !loading && (
          <>
            <MetricsRow result={result} />
            <NoLesionsState onReset={handleReset} />
          </>
        )}

        {/* -- 5. Full results -- */}
        {result && !loading && !noLesions && (
          <div className="fade-in">
            <MetricsRow result={result} />
            <ResultDashboard
              result={result}
              file={uploadedFile}
              settings={settings}
            />
          </div>
        )}
      </main>

      {/* -- Footer -- */}
      <footer className="border-t border-ink-200 mt-16 py-8 text-center text-xs text-ink-400 leading-relaxed">
        <strong className="text-ink-600">AcneScope</strong> | For educational and research use only.
        Not a medical diagnosis or device.
        Results are image-based estimates that should not replace professional dermatological advice.<br />
        <span className="text-ink-300 mt-1 block">(c) 2025 AcneScope | Research Preview</span>
      </footer>
    </div>
  )
}
