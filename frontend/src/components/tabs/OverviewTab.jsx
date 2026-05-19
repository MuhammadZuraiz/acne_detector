import { useState } from 'react'
import ImageComparisonSlider from '../ImageComparisonSlider.jsx'
import GradCamViewer         from '../GradCamViewer.jsx'

// -- Severity helpers ----------------------------------------------------------
const SEV_GRADES = ['Clear', 'Mild', 'Moderate', 'Severe']
const SEV_COLORS = ['bg-success-600', 'bg-success-400', 'bg-warning-600', 'bg-danger-600']
const SEV_TEXT   = ['text-success-600', 'text-success-500', 'text-warning-600', 'text-danger-600']

// -- Severity scale with visual bar -------------------------------------------
function SeverityScale({ grade, severity }) {
  return (
    <div className="mb-4">
      <div className="flex gap-1.5 h-2.5 mb-2" role="img"
           aria-label={`Severity scale: currently ${severity}`}>
        {SEV_GRADES.map((_, i) => (
          <div key={i}
               className={`flex-1 rounded-full transition-all duration-300
                 ${i === grade ? SEV_COLORS[grade] : i < grade ? `${SEV_COLORS[grade]} opacity-30` : 'bg-ink-200'}`} />
        ))}
      </div>
      <div className="flex justify-between text-[11px] font-semibold">
        {SEV_GRADES.map((s, i) => (
          <span key={s}
                className={i === grade
                  ? `${SEV_TEXT[grade]} font-bold`
                  : 'text-ink-300'}>
            {s}
          </span>
        ))}
      </div>
      <p className="mt-1.5 text-xs text-ink-500">
        Current estimate: <strong className={SEV_TEXT[grade]}>{severity}</strong>
      </p>
    </div>
  )
}

// -- Confidence histogram ------------------------------------------------------
function ConfidenceHistogram({ detections }) {
  const [hovered, setHovered] = useState(null)
  if (!detections?.length) return null

  const confs  = detections.map(d => d.confidence)
  const bins   = [[0.40, 0.55], [0.55, 0.70], [0.70, 0.85], [0.85, 1.01]]
  const labels = ['0.40-0.55', '0.55-0.70', '0.70-0.85', '0.85+']
  const counts = bins.map(([lo, hi]) => confs.filter(c => c >= lo && c < hi).length)
  const maxC   = Math.max(...counts, 1)
  const COLORS = [
    { bar: 'bg-ink-300',    text: 'text-ink-500',    label: 'Borderline' },
    { bar: 'bg-warning-500',text: 'text-warning-700', label: 'Moderate'  },
    { bar: 'bg-success-500',text: 'text-success-600', label: 'High'      },
    { bar: 'bg-success-700',text: 'text-success-700', label: 'Very high' },
  ]

  const highCount       = counts[2] + counts[3]
  const borderlineCount = counts[0]

  return (
    <div>
      {/* Chart */}
      <div className="flex items-end gap-2.5 h-28 mb-1" role="img"
           aria-label="Bar chart of detection confidence distribution">
        {counts.map((n, i) => {
          const barH = n ? Math.max((n / maxC) * 88, 8) : 0
          const isHov = hovered === i
          return (
            <div key={i} className="flex-1 flex flex-col items-center gap-1.5"
                 onMouseEnter={() => setHovered(i)}
                 onMouseLeave={() => setHovered(null)}>
              <span className={`text-xs font-bold tabular-nums transition-opacity ${n ? COLORS[i].text : 'opacity-0'}`}>
                {n || ''}
              </span>
              <div
                className={`w-full rounded-t-sm transition-all duration-200 ${COLORS[i].bar}
                            ${isHov ? 'opacity-100 scale-y-105' : 'opacity-85'}`}
                style={{ height: barH, transformOrigin: 'bottom' }}
              />
            </div>
          )
        })}
      </div>

      {/* X-axis labels */}
      <div className="flex gap-2.5 mb-3">
        {labels.map((l, i) => (
          <div key={l} className={`flex-1 text-center text-[10px] leading-tight transition-colors
                                   ${hovered === i ? 'text-ink-700 font-semibold' : 'text-ink-400'}`}>
            {l}
          </div>
        ))}
      </div>

      {/* Legend */}
      <div className="flex flex-wrap gap-3 mb-3 text-[11px]">
        {COLORS.map((c, i) => (
          <span key={i} className="flex items-center gap-1.5 text-ink-500">
            <span className={`w-2 h-2 rounded-sm inline-block ${c.bar}`} />
            {c.label}
          </span>
        ))}
      </div>

      {/* Interpretation */}
      <p className="text-xs text-ink-500 leading-relaxed">
        <strong className="text-success-600">{highCount}</strong> high-confidence
        detection{highCount !== 1 ? 's' : ''}.{' '}
        <strong className={borderlineCount > 0 ? 'text-warning-600' : 'text-ink-500'}>
          {borderlineCount}
        </strong> borderline detection{borderlineCount !== 1 ? 's' : ''}
        {borderlineCount > 0 ? ' may include false positives - review before relying on this result.' : '.'}
      </p>
    </div>
  )
}

// -- Zone bars -----------------------------------------------------------------
function ZoneBars({ zones }) {
  const entries = Object.entries(zones).filter(([, v]) => v > 0).sort((a, b) => b[1] - a[1])
  if (!entries.length) {
    return <p className="text-sm text-ink-400">No zones with active lesions detected.</p>
  }
  const max = entries[0][1]
  return (
    <div className="space-y-2.5" role="list" aria-label="Face zone lesion distribution">
      {entries.map(([zone, count]) => (
        <div key={zone} role="listitem">
          <div className="flex justify-between mb-1 text-sm">
            <span className="font-medium text-ink-700">{zone}</span>
            <span className="text-ink-400 tabular-nums">{count} lesion{count !== 1 ? 's' : ''}</span>
          </div>
          <div className="pb-track">
            <div className="pb-fill" style={{ width: `${(count / max) * 100}%` }} />
          </div>
        </div>
      ))}
    </div>
  )
}

// -- Insight row ---------------------------------------------------------------
function InsightRow({ dot, label, value, note, color = 'bg-brand-400' }) {
  return (
    <div className="flex items-start gap-2.5 text-sm py-1">
      <span className={`w-2 h-2 rounded-full flex-shrink-0 mt-1.5 ${color}`} aria-hidden="true" />
      <span className="text-ink-500 flex-1">{label}</span>
      {value && <span className="font-semibold text-ink-700 text-right">{value}</span>}
      {note  && <span className="text-ink-400 text-xs">{note}</span>}
    </div>
  )
}

// -- Main component ------------------------------------------------------------
export default function OverviewTab({ result }) {
  const {
    orig_b64, ann_b64, heatmap_b64,
    gc_blended_b64, gc_raw_b64, gc_info, gc_status,
    detections, lesion_count, severity, severity_grade,
    avg_confidence, recommendation, zones, inflammation,
  } = result

  const confs        = detections?.map(d => d.confidence) ?? []
  const highConf     = confs.filter(c => c >= 0.70).length
  const borderline   = confs.filter(c => c <  0.55).length
  const lowConfWarn  = avg_confidence < 0.55

  const zoneText = Object.entries(zones ?? {})
    .filter(([, v]) => v > 0)
    .sort((a, b) => b[1] - a[1])
    .slice(0, 2)
    .map(([z, n]) => `${n} ${z.toLowerCase()}`)
    .join(' | ')

  return (
    <div className="space-y-8">

      {/* -- Low-confidence global warning -- */}
      {lowConfWarn && (
        <div className="banner-caution rounded-r-md" role="alert">
          <strong>Low overall confidence.</strong>{' '}
          Detection results may be less reliable. Consider uploading a clearer photo
          with better lighting before using this plan.
        </div>
      )}

      {/* === 1. Comparison slider + insight panel === */}
      <section aria-labelledby="detection-heading">
        <p className="sec-label" id="detection-heading">Detection View</p>

        {/* Desktop: 8/4 split - Mobile: single column */}
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">

          {/* Slider - 8 cols */}
          <div className="lg:col-span-8">
            <ImageComparisonSlider
              originalB64={orig_b64}
              annotatedB64={ann_b64}
            />
            <p className="text-[11px] text-ink-400 text-center mt-2">
              Drag the handle to compare original and AI-annotated images
            </p>
          </div>

          {/* Insight panel - 4 cols */}
          <div className="lg:col-span-4 card p-5 flex flex-col gap-3">
            <p className="card-title">Detection summary</p>

            <p className="text-2xl font-bold tracking-tight text-brand-600">
              {lesion_count} lesion{lesion_count !== 1 ? 's' : ''} detected
            </p>

            {zoneText && (
              <p className="text-sm text-ink-500 -mt-1">{zoneText}</p>
            )}

            <div className="space-y-0 border-t border-ink-100 pt-2">
              <InsightRow
                label="High-confidence"
                value={`${highConf}`}
                color="bg-success-500"
              />
              <InsightRow
                label="Borderline detections"
                value={`${borderline}`}
                color={borderline > 0 ? 'bg-warning-500' : 'bg-ink-200'}
              />
              <InsightRow
                label="Avg confidence"
                value={`${Math.round(avg_confidence * 100)}%`}
                color="bg-brand-400"
              />
            </div>

            {borderline > 0 && (
              <div className="banner-caution rounded-md text-xs leading-relaxed">
                Review borderline boxes - raise the confidence threshold in settings to filter them.
              </div>
            )}

            <div className="mt-auto pt-2 border-t border-ink-100 text-[11px] text-ink-400 leading-relaxed">
              Box colour: <span className="text-success-600 font-medium">green</span> &gt;= 70% |
              <span className="text-warning-600 font-medium"> amber</span> 55-70% |
              <span className="text-ink-400 font-medium"> grey</span> &lt; 55%
            </div>
          </div>
        </div>
      </section>

      {/* === 2. Heatmap === */}
      <section aria-labelledby="heatmap-heading">
        <p className="sec-label" id="heatmap-heading">Lesion Density Heatmap</p>

        {!detections?.length ? (
          <div className="empty-state">
            <div className="empty-icon">
              <i className="ti ti-map-off text-2xl text-ink-400" aria-hidden="true" />
            </div>
            <p className="empty-title">No heatmap available</p>
            <p className="empty-body">Heatmap requires at least one detected lesion.</p>
          </div>
        ) : (
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
            <div>
              <img
                src={`data:image/jpeg;base64,${heatmap_b64}`}
                alt="Lesion density heatmap showing spatial clustering of detected lesions - warmer colours indicate higher concentration"
                className="w-full rounded-xl border border-ink-200 block"
              />
              {/* Density legend */}
              <div className="flex items-center gap-3 mt-2 text-[11px] text-ink-400">
                <span className="flex-shrink-0">Low</span>
                <div className="flex-1 h-2 rounded-full"
                     style={{ background: 'linear-gradient(to right,#1a1a1a,#7b0000,#ff4000,#ff8c00,#ffff00)' }}
                     role="img" aria-label="Colour gradient from low to high density" />
                <span className="flex-shrink-0">High</span>
              </div>
              <p className="text-[11px] text-ink-400 mt-1">
                Spatial density - not medical severity | dots = detected lesion centres
              </p>
            </div>

            <div className="card p-5 text-sm text-ink-500 space-y-3 leading-relaxed">
              <p className="card-title">How to read this</p>
              <p>
                The heatmap shows <strong className="text-ink-700">where lesions cluster</strong>,
                not how severe they are. A red patch simply means multiple closely-spaced lesions,
                not that those lesions are more inflamed.
              </p>
              <p>
                Each lesion centre is weighted by its area, so larger cysts have more visual
                influence than small comedones.
              </p>
              <p>
                Cross-reference with the <strong className="text-ink-700">Zones tab</strong> to
                see likely associated factors for each concentration area.
              </p>
            </div>
          </div>
        )}
      </section>

      {/* === 3. Grad-CAM === */}
      <section aria-labelledby="gradcam-heading">
        <p className="sec-label" id="gradcam-heading">AI Attention Map</p>
        <GradCamViewer
          gcBlendedB64={gc_blended_b64}
          gcRawB64={gc_raw_b64}
          gcInfo={gc_info}
          gcStatus={gc_status}
        />
      </section>

      {/* === 4. Severity + Zone distribution === */}
      <section aria-labelledby="severity-heading">
        <p className="sec-label" id="severity-heading">Severity &amp; Distribution</p>
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">

          {/* Severity */}
          <div className="card p-5">
            <p className="card-title">Severity Assessment</p>
            <SeverityScale grade={severity_grade} severity={severity} />

            <p className="text-sm text-ink-500 leading-relaxed mb-3">
              Based on {lesion_count} detected lesion{lesion_count !== 1 ? 's' : ''}
              {inflammation?.overall_score
                ? ` and inflammation score (${Math.round(inflammation.overall_score * 100)}%)`
                : ''}.
            </p>

            {/* IGA scale reference */}
            <div className="bg-muted rounded-md p-3 text-xs space-y-1.5 mb-4"
                 role="table" aria-label="IGA severity scale reference">
              {[
                ['Clear',    '0 lesions',  'text-success-600'],
                ['Mild',     '1-5 lesions','text-success-500'],
                ['Moderate', '6-20',       'text-warning-600'],
                ['Severe',   '21+',        'text-danger-600' ],
              ].map(([g, r, c]) => (
                <div key={g} className="flex justify-between" role="row">
                  <span className={`font-semibold ${c}`} role="cell">{g}</span>
                  <span className="text-ink-400" role="cell">{r}</span>
                </div>
              ))}
            </div>

            {/* Educational recommendation */}
            <div className="bg-soft border border-ink-200 rounded-md p-4">
              <p className="text-[10px] font-bold uppercase tracking-widest text-ink-400 mb-1.5">
                Educational routine suggestion
              </p>
              <p className="text-sm text-ink-600 leading-relaxed">{recommendation}</p>
              <p className="text-[11px] text-ink-400 mt-2 leading-snug">
                Not suitable if pregnant, using prescription acne medication, or experiencing
                painful cystic acne. Always patch-test new products.
              </p>
            </div>
          </div>

          {/* Zone distribution */}
          <div className="card p-5">
            <p className="card-title">Face Zone Distribution</p>
            <ZoneBars zones={zones} />
            {Object.keys(zones ?? {}).length > 0 && (
              <p className="text-xs text-ink-400 mt-4 leading-relaxed">
                Zone assignment is based on estimated lesion position. See the{' '}
                <strong className="text-ink-600">Zones tab</strong> for associated factors
                and action guidance per zone.
              </p>
            )}
          </div>
        </div>
      </section>

      {/* === 5. Confidence breakdown === */}
      {detections?.length > 0 && (
        <section aria-labelledby="confidence-heading">
          <div className="card p-5">
            <p className="card-title" id="confidence-heading">Detection Confidence Breakdown</p>
            <ConfidenceHistogram detections={detections} />
          </div>
        </section>
      )}

    </div>
  )
}
