import { useState, useEffect } from 'react'

// -- Helpers -------------------------------------------------------------------
const SEV_ORDER  = ['Clear', 'Mild', 'Moderate', 'Severe']
const SEV_COLOR  = { Clear: 'text-success-600', Mild: 'text-success-500', Moderate: 'text-warning-600', Severe: 'text-danger-600' }
const FLARE_COLOR = { Low: 'text-success-600', Moderate: 'text-warning-600', High: 'text-warning-700', 'Very High': 'text-danger-600' }

function DeltaChip({ value, invert = false, suffix = '' }) {
  const improved = invert ? value < 0 : value < 0
  const worsened = invert ? value > 0 : value > 0
  if (value === 0) return <span className="text-ink-400 font-semibold">No change</span>
  return (
    <span className={`font-bold tabular-nums ${improved ? 'text-success-600' : 'text-danger-600'}`}>
      {value > 0 ? '+' : '-'} {Math.abs(value)}{suffix}
    </span>
  )
}

function StatCard({ label, value, color = 'text-ink-900', note }) {
  return (
    <div className="bg-muted rounded-md p-4 text-center">
      <p className="text-[10px] uppercase tracking-widest text-ink-400 font-semibold mb-1">{label}</p>
      <p className={`text-2xl font-bold tracking-tight ${color}`}>{value}</p>
      {note && <p className="text-[11px] text-ink-400 mt-0.5">{note}</p>}
    </div>
  )
}

// -- Scan history local storage (keyed by domain) ------------------------------
const STORAGE_KEY = 'acnescope_scan_history'

function loadHistory() {
  try {
    const raw = localStorage.getItem(STORAGE_KEY)
    return raw ? JSON.parse(raw) : []
  } catch { return [] }
}

function saveRecord(record) {
  try {
    const history = loadHistory()
    history.push(record)
    localStorage.setItem(STORAGE_KEY, JSON.stringify(history.slice(-50)))
  } catch {}
}

function clearHistory() {
  try { localStorage.removeItem(STORAGE_KEY) } catch {}
}

// -- Mini line sparkline (pure SVG, no library) ---------------------------------
function Sparkline({ values, color = '#B45F4B', height = 48 }) {
  if (values.length < 2) return null
  const w   = 300
  const h   = height
  const min = Math.min(...values)
  const max = Math.max(...values)
  const pad = max === min ? 1 : 0
  const scaleY = v => h - ((v - min + pad) / (max - min + pad * 2)) * (h - 8) - 4
  const scaleX = i => (i / (values.length - 1)) * w
  const pts = values.map((v, i) => `${scaleX(i)},${scaleY(v)}`).join(' ')
  return (
    <svg viewBox={`0 0 ${w} ${h}`} className="w-full" aria-hidden="true">
      <polyline points={pts} fill="none" stroke={color} strokeWidth="2"
                strokeLinecap="round" strokeLinejoin="round" />
      {values.map((v, i) => (
        <circle key={i} cx={scaleX(i)} cy={scaleY(v)} r="3"
                fill={color} stroke="white" strokeWidth="1.5" />
      ))}
    </svg>
  )
}

// -- 2-scan comparison card -----------------------------------------------------
function TwoScanComparison({ prev, current }) {
  const lesionDelta = current.lesion_count - prev.lesion_count
  const inflDelta   = Math.round((current.inflammation - prev.inflammation) * 100)
  const improved    = lesionDelta < 0 && inflDelta < 0
  const worsened    = lesionDelta > 0 && inflDelta > 0

  return (
    <div className="card p-5 space-y-4">
      <div className="flex items-center justify-between">
        <p className="font-semibold text-ink-800">Change since previous scan</p>
        <span className="text-xs text-ink-400">{prev.timestamp}</span>
      </div>

      <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
        {[
          {
            label: 'Lesions',
            prev:  prev.lesion_count,
            curr:  current.lesion_count,
            delta: lesionDelta,
            color: SEV_COLOR[current.severity] ?? 'text-ink-800',
          },
          {
            label: 'Severity',
            prev:  prev.severity,
            curr:  current.severity,
            delta: SEV_ORDER.indexOf(current.severity) - SEV_ORDER.indexOf(prev.severity),
            color: SEV_COLOR[current.severity] ?? 'text-ink-800',
            isText: true,
          },
          {
            label: 'Inflammation',
            prev:  `${Math.round(prev.inflammation * 100)}%`,
            curr:  `${Math.round(current.inflammation * 100)}%`,
            delta: inflDelta,
            color: 'text-ink-800',
            suffix: '%',
          },
          {
            label: 'Flare score',
            prev:  `${Math.round(prev.flare_score * 100)}%`,
            curr:  `${Math.round(current.flare_score * 100)}%`,
            delta: Math.round((current.flare_score - prev.flare_score) * 100),
            color: FLARE_COLOR[current.flare_label] ?? 'text-ink-800',
            suffix: '%',
          },
        ].map(({ label, prev: pv, curr: cv, delta, color, isText, suffix }) => (
          <div key={label} className="bg-muted rounded-md p-3 text-center">
            <p className="text-[10px] uppercase tracking-widest text-ink-400 font-semibold mb-1">{label}</p>
            <div className="flex items-baseline justify-center gap-1.5 mb-0.5">
              <span className="text-xs text-ink-400 line-through">{pv}</span>
              <span className="text-ink-400 text-xs">{'->'}</span>
              <span className={`text-base font-bold ${color}`}>{cv}</span>
            </div>
            {!isText && <DeltaChip value={delta} suffix={suffix} />}
          </div>
        ))}
      </div>

      {/* Summary verdict */}
      {improved && (
        <div className="banner-success rounded-r-md text-sm">
          Skin appears to have improved since the previous scan. Keep up your routine.
        </div>
      )}
      {worsened && (
        <div className="banner-warn rounded-md text-sm">
          Skin appears more active compared to the previous scan.
          If this continues over 2-3 weeks, consider a dermatologist visit.
        </div>
      )}
      {!improved && !worsened && (
        <div className="banner-info rounded-r-md text-sm">
          Mixed changes detected - continue your current routine and check again in 2-3 weeks.
        </div>
      )}
    </div>
  )
}

// -- Trend chart (3+ scans) -----------------------------------------------------
function TrendChart({ history }) {
  const labels  = history.map(r => r.timestamp.slice(5, 16)) // "MM-DD HH:MM"
  const lesions = history.map(r => r.lesion_count)
  const inflams = history.map(r => Math.round(r.inflammation * 100))

  return (
    <div className="card p-5 space-y-5">
      <p className="font-semibold text-ink-800">Trend over {history.length} scans</p>

      <div>
        <p className="text-[10px] uppercase tracking-widest text-ink-400 font-semibold mb-2">
          Lesion count
        </p>
        <Sparkline values={lesions} color="#B45F4B" height={52} />
        <div className="flex justify-between text-[10px] text-ink-400 mt-1">
          {labels.map((l, i) => (
            <span key={i} className="truncate max-w-[60px] text-center">{l}</span>
          ))}
        </div>
      </div>

      <div>
        <p className="text-[10px] uppercase tracking-widest text-ink-400 font-semibold mb-2">
          Inflammation (%)
        </p>
        <Sparkline values={inflams} color="#B7791F" height={52} />
        <div className="flex justify-between text-[10px] text-ink-400 mt-1">
          {labels.map((l, i) => (
            <span key={i} className="truncate max-w-[60px] text-center">{l}</span>
          ))}
        </div>
      </div>

      {/* History table */}
      <div className="overflow-x-auto">
        <table className="w-full text-xs border-collapse">
          <thead>
            <tr className="border-b border-ink-200">
              {['Timestamp','Lesions','Severity','Inflammation','Pattern','Stage'].map(h => (
                <th key={h} className="text-left py-2 pr-4 text-[10px] font-bold uppercase tracking-widest text-ink-400">
                  {h}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {[...history].reverse().map((r, i) => (
              <tr key={i} className="border-b border-ink-100 last:border-0">
                <td className="py-2 pr-4 text-ink-400 font-mono whitespace-nowrap">{r.timestamp}</td>
                <td className="py-2 pr-4 font-bold text-brand-600">{r.lesion_count}</td>
                <td className={`py-2 pr-4 font-semibold ${SEV_COLOR[r.severity] ?? 'text-ink-700'}`}>
                  {r.severity}
                </td>
                <td className="py-2 pr-4 text-ink-600">{Math.round(r.inflammation * 100)}%</td>
                <td className="py-2 pr-4 text-ink-500">{r.pattern}</td>
                <td className="py-2 pr-4 text-ink-500">{r.acne_stage}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  )
}

// -- Main component ------------------------------------------------------------
export default function ProgressTab({ result }) {
  const { progression, lesion_count, severity, inflammation } = result
  const p = progression
  const [history,    setHistory]    = useState([])
  const [justSaved,  setJustSaved]  = useState(false)
  const [showClearConfirm, setShowClearConfirm] = useState(false)

  // Load history on mount and save current scan
  useEffect(() => {
    const h = loadHistory()
    setHistory(h)

    // Only save if this is a new scan (compare with last record)
    const last = h[h.length - 1]
    const record = {
      timestamp:    new Date().toISOString().slice(0, 16).replace('T', ' '),
      lesion_count: lesion_count,
      severity:     severity,
      inflammation: inflammation?.overall_score ?? 0,
      flare_score:  p.flare_score,
      flare_label:  p.flare_label,
      pattern:      p.pattern,
      acne_stage:   inflammation?.acne_stage ?? 'Unknown',
    }
    const isDuplicate = last &&
      last.lesion_count === record.lesion_count &&
      last.acne_stage   === record.acne_stage &&
      Math.abs(last.inflammation - record.inflammation) < 0.01

    if (!isDuplicate) {
      saveRecord(record)
      setHistory(loadHistory())
      setJustSaved(true)
    }
  }, []) // eslint-disable-line

  const scanCount = history.length

  // -- Progressive states ----------------------------------------------------

  // 0 scans
  const ZeroState = () => (
    <div className="card p-10 text-center">
      <div className="w-14 h-14 rounded-xl bg-muted border border-ink-200
                      flex items-center justify-center mx-auto mb-4">
        <i className="ti ti-chart-line text-2xl text-ink-400" />
      </div>
      <p className="font-semibold text-ink-700 mb-1">No scan history yet</p>
      <p className="text-sm text-ink-400 max-w-xs mx-auto leading-relaxed">
        Your first scan has been saved. Upload another scan to start comparing changes over time.
      </p>
    </div>
  )

  // 1 scan
  const OneScanState = () => (
    <div className="card p-8 text-center space-y-3">
      <div className="w-14 h-14 rounded-xl bg-brand-50 border border-brand-100
                      flex items-center justify-center mx-auto">
        <i className="ti ti-clock text-2xl text-brand-500" />
      </div>
      <p className="font-semibold text-ink-700">Progress tracking starts after 2 scans</p>
      <p className="text-sm text-ink-400 max-w-sm mx-auto leading-relaxed">
        Upload another scan under similar lighting conditions to compare changes.
        Lesion count, inflammation, and severity will be compared side by side.
      </p>
      <div className="inline-flex items-center gap-2 text-xs text-ink-400 bg-muted
                      rounded-full px-4 py-2 mt-2">
        <i className="ti ti-camera text-ink-400" />
        Use consistent lighting and camera distance for accurate comparison
      </div>
    </div>
  )

  const flareC = FLARE_COLOR[p.flare_label] ?? 'text-ink-700'

  return (
    <div className="space-y-8">

      {/* -- Current session metrics -- */}
      <section>
        <p className="sec-label">Current Session</p>
        {justSaved && (
          <div className="banner-success rounded-r-md text-sm mb-4 fade-in">
            This scan has been saved to your local history.
          </div>
        )}
        <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
          <StatCard label="Lesions"      value={lesion_count} color="text-brand-600" />
          <StatCard label="Severity"     value={severity}
            color={SEV_COLOR[severity] ?? 'text-ink-800'} />
          <StatCard label="Flare score"  value={`${Math.round(p.flare_score * 100)}%`}
            color={flareC} note={p.flare_label} />
          <StatCard label="Inflammation" value={`${Math.round((inflammation?.overall_score ?? 0) * 100)}%`}
            color={
              inflammation?.overall_label === 'Very High' ? 'text-danger-600' :
              inflammation?.overall_label === 'High'      ? 'text-warning-700' :
              'text-warning-600'
            }
            note={inflammation?.overall_label} />
        </div>
      </section>

      {/* -- Progression analysis -- */}
      <section>
        <p className="sec-label">Progression Analysis</p>
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
          <div className="card p-5">
            <div className="flex justify-between mb-3">
              <div>
                <p className="card-title">Pattern</p>
                <p className={`text-xl font-bold tracking-tight ${{
                  'Active Flare': 'text-danger-600', Chronic: 'text-warning-600',
                  Resolving: 'text-success-600', Stable: 'text-success-600', Unclear: 'text-ink-400',
                }[p.pattern] ?? 'text-ink-800'}`}>{p.pattern}</p>
                <p className="text-xs text-ink-400 mt-0.5">Based on this image only</p>
              </div>
              <div className="text-right">
                <p className="card-title">Trajectory</p>
                <p className="text-base font-bold text-ink-600">{p.trajectory}</p>
              </div>
            </div>
            <div className="banner-info rounded-r-md text-xs">
              <strong>Action: </strong>{p.action_note}
            </div>
          </div>

          <div className="card p-5">
            <p className="card-title">Stage breakdown</p>
            {[
              { stage: 'Active',  bar: 'bg-danger-600',  text: 'text-danger-600'  },
              { stage: 'Healing', bar: 'bg-warning-600', text: 'text-warning-600' },
              { stage: 'Flat',    bar: 'bg-success-600', text: 'text-success-600' },
            ].map(({ stage, bar, text }) => {
              const total = Math.max(Object.values(p.stage_dist).reduce((a, b) => a + b, 0), 1)
              const n     = p.stage_dist[stage] ?? 0
              return (
                <div key={stage} className="mb-3 last:mb-0">
                  <div className="flex justify-between text-sm mb-1">
                    <span className={`font-medium ${text}`}>{stage}</span>
                    <span className="text-ink-400">{n} | {Math.round((n / total) * 100)}%</span>
                  </div>
                  <div className="pb-track">
                    <div className={`pb-fill ${bar}`} style={{ width: `${(n / total) * 100}%` }} />
                  </div>
                </div>
              )
            })}
          </div>
        </div>
      </section>

      {/* -- History section - progressive rendering -- */}
      <section>
        <div className="flex items-center justify-between mb-4">
          <p className="sec-label mb-0">Scan History</p>
          <div className="flex items-center gap-3">
            <span className="text-xs text-ink-400">{scanCount} scan{scanCount !== 1 ? 's' : ''} recorded</span>
            {scanCount > 0 && (
              <button
                onClick={() => setShowClearConfirm(true)}
                className="text-xs text-ink-400 hover:text-danger-600 underline transition-colors"
              >
                Clear history
              </button>
            )}
          </div>
        </div>

        {/* Clear confirmation */}
        {showClearConfirm && (
          <div className="banner-warn rounded-md mb-4 flex items-center justify-between gap-4 fade-in">
            <span className="text-sm">Clear all scan history? This cannot be undone.</span>
            <div className="flex gap-2 flex-shrink-0">
              <button
                onClick={() => {
                  clearHistory()
                  setHistory([])
                  setShowClearConfirm(false)
                }}
                className="text-xs font-bold text-danger-600 hover:text-danger-700 underline"
              >
                Clear
              </button>
              <button
                onClick={() => setShowClearConfirm(false)}
                className="text-xs text-ink-500 hover:text-ink-700 underline"
              >
                Cancel
              </button>
            </div>
          </div>
        )}

        {/* Progressive states */}
        {scanCount === 0 && <ZeroState />}
        {scanCount === 1 && <OneScanState />}

        {/* 2 scans -> compact comparison, no line chart */}
        {scanCount === 2 && (
          <>
            <TwoScanComparison
              prev={history[0]}
              current={history[1]}
            />
            <div className="banner-info rounded-r-md text-sm mt-4">
              Add a third scan to unlock trend charts and pattern tracking over time.
            </div>
          </>
        )}

        {/* 3+ scans -> trend chart */}
        {scanCount >= 3 && (
          <>
            <TrendChart history={history} />

            {/* Also show latest comparison */}
            {scanCount >= 2 && (
              <div className="mt-5">
                <p className="sec-label">Latest vs Previous</p>
                <TwoScanComparison
                  prev={history[history.length - 2]}
                  current={history[history.length - 1]}
                />
              </div>
            )}
          </>
        )}
      </section>

    </div>
  )
}
