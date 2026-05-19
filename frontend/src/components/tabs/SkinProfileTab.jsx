import { useState } from 'react'

// -- Design constants ----------------------------------------------------------
const TYPE_COLORS = {
  Comedone: '#8A817A',
  Papule:   '#B7791F',
  Pustule:  '#C07030',
  Cystic:   '#B42318',
  Nodule:   '#7B1D1D',
}
const STAGE_COLORS = {
  Active:  { text: 'text-danger-600',  bar: 'bg-danger-600',  bg: 'bg-danger-50'  },
  Healing: { text: 'text-warning-600', bar: 'bg-warning-600', bg: 'bg-warning-50' },
  Flat:    { text: 'text-success-600', bar: 'bg-success-600', bg: 'bg-success-50' },
}
const INFL_COLORS = {
  Low:        { text: 'text-success-600', bar: '#2F7D62', bg: 'bg-success-50', border: 'border-success-100' },
  Moderate:   { text: 'text-warning-600', bar: '#B7791F', bg: 'bg-warning-50', border: 'border-warning-100' },
  High:       { text: 'text-warning-700', bar: '#92610E', bg: 'bg-warning-50', border: 'border-warning-100' },
  'Very High':{ text: 'text-danger-600',  bar: '#B42318', bg: 'bg-danger-50',  border: 'border-danger-100'  },
}
const PIH_WIDTH = { Low: '25%', Moderate: '60%', High: '95%' }
const PIH_BAR   = { Low: 'bg-success-600', Moderate: 'bg-warning-600', High: 'bg-danger-600' }
const PIH_TEXT  = { Low: 'text-success-600', Moderate: 'text-warning-600', High: 'text-danger-600' }
const TEX_TEXT  = { Smooth: 'text-success-600', Mild: 'text-warning-600', Moderate: 'text-warning-700', Rough: 'text-danger-600' }
const TEX_BAR   = { Smooth: 'bg-success-600', Mild: 'bg-warning-600', Moderate: 'bg-warning-700', Rough: 'bg-danger-600' }
const PAT_TEXT  = {
  'Active Flare': 'text-danger-600', Chronic: 'text-warning-600',
  Resolving: 'text-success-600', Stable: 'text-success-600', Unclear: 'text-ink-400',
}

// -- Utility components --------------------------------------------------------

/** Two-column property row - used throughout technical appendix */
function PropRow({ label, value, note, mono = true }) {
  return (
    <div className="grid py-2.5 border-b border-ink-100 last:border-0 items-baseline"
         style={{ gridTemplateColumns: '1fr auto', gap: '24px' }}>
      <div>
        <span className="text-sm text-ink-700">{label}</span>
        {note && <span className="text-xs text-ink-400 ml-2"> - {note}</span>}
      </div>
      <span className={`text-sm font-semibold text-ink-800 text-right ${mono ? 'font-mono' : ''}`}>
        {value}
      </span>
    </div>
  )
}

/** Collapsible section for the technical appendix */
function TechAccordion({ title, children }) {
  const [open, setOpen] = useState(false)
  return (
    <div className="border border-ink-200 rounded-md overflow-hidden">
      <button
        onClick={() => setOpen(o => !o)}
        className="w-full flex items-center justify-between px-4 py-3 text-left min-h-[44px]
                   bg-muted/50 hover:bg-muted transition-colors duration-150
                   focus-visible:outline-none focus-visible:ring-2
                   focus-visible:ring-inset focus-visible:ring-brand-500"
        aria-expanded={open}
        aria-controls={`tech-panel-${title.slice(0,20).replace(/\s/g,'-')}`}
      >
        <span className="text-sm font-medium text-ink-700">{title}</span>
        <i className={`ti ${open ? 'ti-chevron-up' : 'ti-chevron-down'} text-ink-400 text-sm flex-shrink-0 ml-3`} />
      </button>
      {open && (
        <div id={`tech-panel-${title.slice(0,20).replace(/\s/g,'-')}`}
             className="px-4 py-4 bg-surface border-t border-ink-100 fade-in">
          {children}
        </div>
      )}
    </div>
  )
}

/**
 * Horizontal lesion-type comparison bars.
 * Always rendered in the inflammation card - the radar is separate and conditional.
 */
function LesionTypeBars({ radarData }) {
  const { labels, conf_scores, infl_scores, counts } = radarData
  const total = Math.max(counts.reduce((a, b) => a + b, 0), 1)
  return (
    <div className="space-y-2">
      {labels.map((label, i) => {
        const count   = counts[i]
        const color   = TYPE_COLORS[label] ?? '#8A817A'
        const hasData = count > 0
        return (
          <div key={label}
               className={`rounded-md p-3 border transition-colors
                 ${hasData ? 'border-ink-200 bg-surface' : 'border-ink-100 bg-muted/20'}`}>
            <div className="flex items-center justify-between mb-1">
              <span className={`font-semibold text-sm ${!hasData ? 'text-ink-300' : ''}`}
                    style={{ color: hasData ? color : undefined }}>
                {label}
              </span>
              <span className="text-xs text-ink-400 font-medium tabular-nums">
                {hasData
                  ? `${count} lesion${count !== 1 ? 's' : ''} | ${Math.round((count / total) * 100)}%`
                  : ' - '}
              </span>
            </div>
            {hasData && (
              <>
                <div className="pb-track mb-1.5">
                  <div className="h-1.5 rounded-full"
                       style={{ width: `${(count / total) * 100}%`, background: color }} />
                </div>
                <div className="flex gap-4 text-xs text-ink-400">
                  <span>
                    Confidence avg: <strong className="text-ink-600 tabular-nums">
                      {Math.round(conf_scores[i] * 100)}%
                    </strong>
                  </span>
                  <span>
                    Inflammation avg: <strong className="text-ink-600 tabular-nums">
                      {Math.round(infl_scores[i] * 100)}%
                    </strong>
                  </span>
                </div>
              </>
            )}
          </div>
        )
      })}
    </div>
  )
}

/** SVG radar - only rendered when result has >=3 non-zero lesion types */
function RadarChart({ data }) {
  const { labels, count_scores, conf_scores, infl_scores } = data
  const N = labels.length
  const R = 88, cx = 110, cy = 110
  const angle = (i) => (i / N) * 2 * Math.PI - Math.PI / 2
  const pt    = (r, i) => [cx + r * Math.cos(angle(i)), cy + r * Math.sin(angle(i))]
  const poly  = (scores) =>
    scores.map((s, i) => pt(s * R, i)).map(([x, y]) => `${x},${y}`).join(' ')
  const series = [
    { scores: count_scores, color: '#B45F4B', fill: 'rgba(180,95,75,0.12)',  label: 'Count'        },
    { scores: conf_scores,  color: '#B7791F', fill: 'rgba(183,121,31,0.12)', label: 'Confidence'   },
    { scores: infl_scores,  color: '#2F7D62', fill: 'rgba(47,125,98,0.12)',  label: 'Inflammation' },
  ]
  return (
    <div className="flex flex-col items-center gap-3">
      <svg viewBox="0 0 220 220" className="w-full max-w-[220px]">
        {[0.25, 0.5, 0.75, 1].map(r => (
          <polygon key={r} fill="none" stroke="#E8E0D8" strokeWidth="0.6"
            points={labels.map((_, i) => pt(r * R, i).join(',')).join(' ')} />
        ))}
        {labels.map((_, i) => (
          <line key={i} stroke="#E8E0D8" strokeWidth="0.6"
            x1={cx} y1={cy} x2={pt(R, i)[0]} y2={pt(R, i)[1]} />
        ))}
        {series.map(s => (
          <g key={s.label}>
            <polygon points={poly(s.scores)}
                     fill={s.fill} stroke={s.color}
                     strokeWidth="1.5" strokeLinejoin="round" />
          </g>
        ))}
        {labels.map((l, i) => {
          const [x, y] = pt(R + 18, i)
          return (
            <text key={l} x={x} y={y} textAnchor="middle" dominantBaseline="middle"
              fontSize="7.5" fill="#6F665F"
              fontFamily="Plus Jakarta Sans, sans-serif" fontWeight="500">
              {l}
            </text>
          )
        })}
      </svg>
      <div className="flex gap-4 text-xs justify-center flex-wrap">
        {series.map(s => (
          <span key={s.label} className="flex items-center gap-1.5 text-ink-500">
            <span className="w-2 h-2 rounded-full inline-block flex-shrink-0"
                  style={{ background: s.color }} />
            {s.label}
          </span>
        ))}
      </div>
    </div>
  )
}

// -- Zone label from detection coordinates -------------------------------------
function zoneFromDet(det, imageSize) {
  if (!det || !imageSize) return 'Unknown'
  const [w, h] = imageSize
  const cxN = det.cx / w
  const cyN = det.cy / h
  if (cyN < 0.30) return 'Forehead'
  if (cyN < 0.55) return 'T-Zone'
  if (cyN < 0.75) return cxN < 0.5 ? 'L. Cheek' : 'R. Cheek'
  return 'Chin/Jaw'
}

// -- Main component ------------------------------------------------------------
export default function SkinProfileTab({ result }) {
  const {
    skin_tone, inflammation, texture,
    progression, radar_data, detections, image_size,
  } = result

  const [hoveredLesion, setHoveredLesion] = useState(null)

  // Radar only if 3+ lesion types have non-zero counts
  const nonZeroTypes = radar_data.counts.filter(c => c > 0).length
  const showRadar    = nonZeroTypes >= 3

  // Trend language: always "more data needed" for a single scan
  const trendLabel = 'More data needed'
  const trendNote  = 'Trend requires >=3 comparable scans.'

  const inflC = INFL_COLORS[inflammation.overall_label] ?? INFL_COLORS.Moderate

  // Full recommendation text - never truncated
  const treatmentText =
    (inflammation.recommendation?.length ?? 0) > 30
      ? inflammation.recommendation
      : 'Active flare detected. Avoid heavy products. Use a gentle cleanser, ' +
        'moisturiser, and SPF 50+. Consider anti-inflammatory ingredients such as ' +
        'zinc, centella asiatica, azelaic acid, or niacinamide. ' +
        'Introduce one active at a time and patch-test before use.'

  // Detection lookup by index
  const detMap = Object.fromEntries((detections ?? []).map(d => [d.index, d]))

  return (
    <div className="space-y-8">

      {/* === ROW 1: Estimated skin tone + Inflammation === */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">

        {/* Skin tone */}
        <div className="card p-5">
          <p className="card-title">Estimated Skin Tone</p>

          <div className="flex items-center gap-4 mb-3">
            <div className="w-14 h-14 rounded-full border-[2.5px] border-ink-200 shadow-sm flex-shrink-0"
                 style={{ background: skin_tone.hex_color }}
                 role="img" aria-label={`Estimated skin tone: ${skin_tone.label}`} />
            <div>
              <p className="font-semibold text-ink-900 text-[15px] tracking-tight leading-tight">
                {skin_tone.label}
              </p>
              <p className="text-xs text-ink-400 mt-1">ITA: {skin_tone.ita} deg | Confidence: {skin_tone.confidence}</p>
              <p className="text-xs text-ink-400">Image-based estimate | lighting-sensitive</p>
            </div>
          </div>

          <div className="banner-info rounded-r-md text-xs mb-4 leading-relaxed">
            Skin tone is estimated from image lighting and visible face regions.
            It is used only to adjust PIH risk and routine guidance - not as a fixed identity attribute.
          </div>

          <div className="grid grid-cols-3 gap-2 mb-4">
            {[
              ['Fitzpatrick', `Type ${skin_tone.fitzpatrick}`],
              ['ITA value',   `${skin_tone.ita} deg`],
              ['Detection',   skin_tone.confidence],
            ].map(([lbl, val]) => (
              <div key={lbl} className="bg-muted rounded-md p-3 text-center">
                <p className="text-[10px] uppercase tracking-widest text-ink-400 font-semibold mb-1">{lbl}</p>
                <p className="font-bold text-sm text-ink-800">{val}</p>
              </div>
            ))}
          </div>

          <p className="text-sm text-ink-500 leading-relaxed mb-3">{skin_tone.description}</p>

          {Object.keys(skin_tone.region_itas).length > 0 && (
            <div className="flex flex-wrap gap-1.5 mb-3">
              {Object.entries(skin_tone.region_itas).map(([r, v]) => (
                <span key={r} className="tag text-[11px]">{r}: {v} deg</span>
              ))}
            </div>
          )}

          {skin_tone.note && (
            <div className="banner-caution rounded-md text-xs leading-relaxed mt-2">
              {skin_tone.note}
            </div>
          )}
        </div>

        {/* Inflammation */}
        <div className="card p-5">
          <p className="card-title">Inflammation Analysis</p>

          {/* Score bar - calm, not alarming */}
          <div className={`rounded-lg p-4 mb-4 border ${inflC.bg} ${inflC.border}`}>
            <div className="flex items-center justify-between mb-2">
              <span className="text-sm font-semibold text-ink-700">Inflammation level</span>
              <span className={`text-base font-bold ${inflC.text}`}>{inflammation.overall_label}</span>
            </div>
            <div className="flex items-center gap-3">
              <div className="flex-1 pb-track">
                <div className="h-2 rounded-full"
                     style={{ width: `${Math.round(inflammation.overall_score * 100)}%`, background: inflC.bar }} />
              </div>
              <span className={`text-sm font-bold w-9 text-right tabular-nums ${inflC.text}`}>
                {Math.round(inflammation.overall_score * 100)}%
              </span>
            </div>
          </div>

          {/* Pattern + dominant */}
          <div className="grid grid-cols-2 gap-2 mb-4">
            <div className="bg-muted rounded-md p-3">
              <p className="text-[10px] uppercase tracking-widest text-ink-400 font-semibold mb-1">Pattern</p>
              <p className="font-semibold text-sm text-ink-800">{inflammation.acne_stage}</p>
              <p className="text-[10px] text-ink-400 mt-0.5">Based on this image</p>
            </div>
            <div className="bg-muted rounded-md p-3">
              <p className="text-[10px] uppercase tracking-widest text-ink-400 font-semibold mb-1">Dominant type</p>
              <p className="font-semibold text-sm"
                 style={{ color: TYPE_COLORS[inflammation.dominant_type] ?? '#1C1917' }}>
                {inflammation.dominant_type}
              </p>
            </div>
          </div>

          {/* Lesion type breakdown - always horizontal bars */}
          <p className="text-[10px] uppercase tracking-widest text-ink-400 font-semibold mb-2">
            Lesion type breakdown
          </p>
          <LesionTypeBars radarData={radar_data} />
        </div>
      </div>

      {/* === ROW 2: PIH + Texture as separate semantic cards === */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">

        {/* PIH */}
        <div className="card p-5">
          <p className="card-title">Post-Inflammatory Hyperpigmentation Risk</p>

          <div className="flex items-center justify-between mb-2">
            <span className="text-sm text-ink-600">PIH risk level</span>
            <span className={`text-base font-bold ${PIH_TEXT[skin_tone.hyperpig_risk] ?? 'text-ink-800'}`}>
              {skin_tone.hyperpig_risk}
            </span>
          </div>
          <div className="pb-track mb-4">
            <div className={`pb-fill ${PIH_BAR[skin_tone.hyperpig_risk] ?? 'bg-warning-600'}`}
                 style={{ width: PIH_WIDTH[skin_tone.hyperpig_risk] ?? '60%' }} />
          </div>

          <p className="text-sm text-ink-500 leading-relaxed mb-4">
            <strong className="text-ink-700">Why it matters: </strong>
            {skin_tone.hyperpig_risk === 'High'
              ? 'Deeper skin tones are more prone to dark marks after acne heals. These marks can persist for months without active prevention.'
              : skin_tone.hyperpig_risk === 'Moderate'
              ? 'Medium skin tones carry moderate risk of post-acne dark spots, especially with picking or unprotected sun exposure.'
              : 'Lower risk of post-acne dark marks, though daily sun protection is still a baseline recommendation.'}
          </p>

          <div className="bg-soft border border-ink-200 rounded-md p-4 space-y-1.5 text-sm text-ink-600">
            <p className="text-[10px] font-bold uppercase tracking-widest text-ink-400 mb-2">
              Recommended actions
            </p>
            <p><span className="text-brand-500 font-bold mr-1.5">{'->'}</span>SPF 50+ daily - prevents marks from deepening</p>
            <p><span className="text-brand-500 font-bold mr-1.5">{'->'}</span>Avoid picking or squeezing lesions</p>
            <p><span className="text-brand-500 font-bold mr-1.5">{'->'}</span>Consider niacinamide or azelaic acid to fade post-acne marks</p>
          </div>
        </div>

        {/* Texture */}
        <div className="card p-5">
          <p className="card-title">Skin Texture Roughness</p>

          <div className="flex items-center justify-between mb-2">
            <span className={`text-xl font-bold tracking-tight ${TEX_TEXT[texture.roughness_label] ?? 'text-ink-800'}`}>
              {texture.roughness_label}
            </span>
            <span className="text-sm font-bold text-ink-600 tabular-nums">
              {texture.roughness_score} / 100
            </span>
          </div>
          <div className="pb-track mb-4">
            <div className={`pb-fill ${TEX_BAR[texture.roughness_label] ?? 'bg-warning-600'}`}
                 style={{ width: `${texture.roughness_score}%` }} />
          </div>

          <p className="text-sm text-ink-500 leading-relaxed mb-3">{texture.interpretation}</p>
          <div className="banner-info rounded-r-md text-sm mb-3">{texture.recommendation}</div>
          <p className="text-xs text-ink-400 leading-relaxed">
            Score based on GLCM + LBP texture analysis across {texture.pixel_count?.toLocaleString()} clean
            skin pixels (lesion regions excluded). See Technical Appendix for raw GLCM values.
          </p>
        </div>
      </div>

      {/* === ROW 3: Lesion progression === */}
      <section>
        <p className="sec-label">Lesion Progression Indicators</p>
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">

          {/* Pattern + trend */}
          <div className="card p-5">
            <p className="card-title">Pattern &amp; Trajectory</p>
            <div className="grid grid-cols-2 gap-3 mb-4">
              <div className="bg-muted rounded-md p-3">
                <p className="text-[10px] uppercase tracking-widest text-ink-400 font-semibold mb-1">
                  Current pattern
                </p>
                <p className={`font-semibold text-sm ${PAT_TEXT[progression.pattern] ?? 'text-ink-800'}`}>
                  {progression.pattern}
                </p>
                <p className="text-[10px] text-ink-400 mt-0.5">Based on this image</p>
              </div>
              <div className="bg-muted rounded-md p-3">
                <p className="text-[10px] uppercase tracking-widest text-ink-400 font-semibold mb-1">
                  Trend
                </p>
                <p className="font-semibold text-sm text-ink-500">{trendLabel}</p>
                <p className="text-[10px] text-ink-400 mt-0.5">{trendNote}</p>
              </div>
            </div>
            <p className="text-sm text-ink-500 leading-relaxed mb-3">{progression.interpretation}</p>
            <div className="banner-info rounded-r-md text-sm">
              <strong>Action: </strong>{progression.action_note}
            </div>
          </div>

          {/* Stage breakdown */}
          <div className="card p-5">
            <p className="card-title">Stage Breakdown</p>
            <p className="text-xs text-ink-400 mb-4 leading-relaxed">
              Stage estimates are derived from lesion redness signals in this image.
              They reflect the current visible state - not a clinical diagnosis.
            </p>
            {[
              { stage: 'Active',  note: 'Visibly inflamed, strong redness signal' },
              { stage: 'Healing', note: 'Reduced redness, resolving activity'     },
              { stage: 'Flat',    note: 'Low or no inflammation signal detected'  },
            ].map(({ stage, note }) => {
              const total = Math.max(Object.values(progression.stage_dist).reduce((a, b) => a + b, 0), 1)
              const n     = progression.stage_dist[stage] ?? 0
              const sc    = STAGE_COLORS[stage]
              return (
                <div key={stage} className="mb-4 last:mb-0">
                  <div className="flex items-center justify-between mb-1">
                    <div className="flex items-center gap-2">
                      <span className={`font-semibold text-sm ${sc.text}`}>{stage}</span>
                      <span className="text-xs text-ink-400"> -  {n} lesion{n !== 1 ? 's' : ''}</span>
                    </div>
                    <span className={`text-xs font-bold px-2 py-0.5 rounded-full ${sc.bg} ${sc.text}`}>
                      {Math.round((n / total) * 100)}%
                    </span>
                  </div>
                  <div className="pb-track mb-1">
                    <div className={`pb-fill ${sc.bar}`} style={{ width: `${(n / total) * 100}%` }} />
                  </div>
                  <p className="text-xs text-ink-400">{note}</p>
                </div>
              )
            })}
          </div>
        </div>

        {/* Signal breakdown */}
        <div className="card p-5 mt-5">
          <p className="card-title">Signal Breakdown</p>
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            {[
              {
                label: 'Size variation',
                val:   Math.min(progression.size_cv / 0.7, 1),
                note:  'Mixed lesion sizes may indicate different healing stages co-existing in the same scan.',
              },
              {
                label: 'Confidence spread',
                val:   Math.min(progression.conf_spread / 0.35, 1),
                note:  'Wide spread means some detections are more certain than others - review borderline boxes.',
              },
              {
                label: 'Inflammation variance',
                val:   Math.min(progression.inflam_variance * 10, 1),
                note:  'Some lesions show stronger redness signals than others, suggesting mixed activity levels.',
              },
            ].map(({ label, val, note }) => {
              const textC = val > 0.65 ? 'text-danger-600' : val > 0.35 ? 'text-warning-600' : 'text-success-600'
              const barC  = val > 0.65 ? 'bg-danger-600'  : val > 0.35 ? 'bg-warning-600'  : 'bg-success-600'
              return (
                <div key={label} className="bg-muted rounded-lg p-4">
                  <div className="flex items-center justify-between mb-2">
                    <p className="font-semibold text-sm text-ink-800">{label}</p>
                    <span className={`text-sm font-bold tabular-nums ${textC}`}>
                      {Math.round(val * 100)}%
                    </span>
                  </div>
                  <div className="pb-track mb-2.5">
                    <div className={`pb-fill ${barC}`} style={{ width: `${val * 100}%` }} />
                  </div>
                  <p className="text-xs text-ink-600 leading-snug">{note}</p>
                </div>
              )
            })}
          </div>
        </div>
      </section>

      {/* === ROW 4: Most inflamed lesions === */}
      {inflammation.lesions.length > 0 && (
        <section>
          <p className="sec-label">Most Inflamed Lesions</p>

          <div className="card overflow-hidden mb-3 overflow-x-auto"
               role="region" aria-label="Most inflamed lesions table">
            {/* Desktop header */}
            <div className="hidden md:grid px-5 py-2.5 bg-muted/60 border-b border-ink-200
                            text-[10px] font-bold uppercase tracking-widest text-ink-400"
                 style={{ gridTemplateColumns: '2rem 1fr 5rem 5rem 5rem 5.5rem 4rem', minWidth: 480 }}>
              <span>#</span>
              <span>Type</span>
              <span>Stage</span>
              <span>Inflam.</span>
              <span>Conf.</span>
              <span>Zone</span>
              <span className="text-right">Flare</span>
            </div>

            {[...inflammation.lesions]
              .sort((a, b) => b.inflammation - a.inflammation)
              .slice(0, 6)
              .map((l) => {
                const det     = detMap[l.index]
                const conf    = det?.confidence ?? null
                const zone    = zoneFromDet(det, image_size)
                const inflPct = Math.round(l.inflammation * 100)
                const inflText = l.inflammation > 0.65 ? 'text-danger-600' :
                                 l.inflammation > 0.40 ? 'text-warning-700' : 'text-warning-600'
                const barColor = l.inflammation > 0.65 ? '#B42318' :
                                 l.inflammation > 0.40 ? '#92610E' : '#B7791F'
                const isHov   = hoveredLesion === l.index

                return (
                  <div
                    key={l.index}
                    className={`px-5 py-3 border-b border-ink-100 last:border-0 text-sm
                                transition-colors duration-100 cursor-default
                                ${isHov ? 'bg-brand-50' : 'hover:bg-muted/30'}
                                flex flex-col gap-1 md:grid md:items-center`}
                    style={{ gridTemplateColumns: '2rem 1fr 5rem 5rem 5rem 5.5rem 4rem' }}
                    onMouseEnter={() => setHoveredLesion(l.index)}
                    onMouseLeave={() => setHoveredLesion(null)}
                  >
                    {/* # (desktop only) */}
                    <span className="font-mono text-xs text-ink-400 hidden md:block">
                      #{l.index + 1}
                    </span>

                    {/* Type - mobile shows # inline */}
                    <div className="flex items-center justify-between md:block">
                      <span className="font-semibold text-sm md:hidden"
                            style={{ color: TYPE_COLORS[l.lesion_type] ?? '#1C1917' }}>
                        #{l.index + 1} | {l.lesion_type}
                      </span>
                      <span className="font-semibold text-sm hidden md:block"
                            style={{ color: TYPE_COLORS[l.lesion_type] ?? '#1C1917' }}>
                        {l.lesion_type}
                      </span>
                      {/* Stage on mobile */}
                      <span className={`text-xs font-medium md:hidden
                                        ${STAGE_COLORS[l.stage]?.text ?? 'text-ink-500'}`}>
                        {l.stage}
                      </span>
                    </div>

                    {/* Stage - desktop */}
                    <span className={`text-xs font-medium hidden md:block
                                      ${STAGE_COLORS[l.stage]?.text ?? 'text-ink-500'}`}>
                      {l.stage}
                    </span>

                    {/* Inflammation */}
                    <span className={`text-sm font-bold tabular-nums ${inflText}`}>
                      {inflPct}%
                    </span>

                    {/* Confidence */}
                    <span className="text-sm text-ink-500 tabular-nums">
                      {conf !== null ? `${Math.round(conf * 100)}%` : ' - '}
                    </span>

                    {/* Zone */}
                    <span className="text-xs text-ink-400">{zone}</span>

                    {/* Mini flare bar */}
                    <div className="w-16 pb-track justify-self-end hidden md:block">
                      <div className="h-1.5 rounded-full"
                           style={{ width: `${inflPct}%`, background: barColor }} />
                    </div>
                  </div>
                )
              })}
          </div>

          <p className="text-xs text-ink-400 mb-4">
            Hover a row to highlight it. Zone is estimated from lesion position in the image.
          </p>

          {/* Treatment insight - full text, never truncated */}
          <div className="card p-5">
            <p className="card-title">Treatment Insight</p>
            <p className="text-sm text-ink-600 leading-relaxed">{treatmentText}</p>
          </div>
        </section>
      )}

      {/* === Radar - only if 3+ non-zero lesion types === */}
      {showRadar && (
        <section>
          <p className="sec-label">Acne Type Confidence Radar</p>
          <div className="card p-5">
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 items-center">
              <RadarChart data={radar_data} />
              <div className="space-y-3">
                <p className="text-sm text-ink-500 leading-relaxed">
                  Each axis represents one acne lesion type. Three series show prevalence,
                  detection confidence, and inflammation per type across the current image.
                </p>
                <div className="space-y-0">
                  {radar_data.labels.map((lbl, i) => radar_data.counts[i] > 0 && (
                    <div key={lbl}
                         className="flex justify-between text-xs border-b border-ink-100 py-2">
                      <span className="font-medium" style={{ color: TYPE_COLORS[lbl] ?? '#8A817A' }}>
                        {lbl}
                      </span>
                      <span className="text-ink-400 tabular-nums">
                        {radar_data.counts[i]} |
                        Conf {Math.round(radar_data.conf_scores[i] * 100)}% |
                        Infl {Math.round(radar_data.infl_scores[i] * 100)}%
                      </span>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          </div>
        </section>
      )}

      {/* === Technical appendix - all collapsed by default === */}
      <section>
        <p className="sec-label">Research / Technical Details</p>
        <p className="text-xs text-ink-400 mb-3">
          Collapsed by default. For academic review, model diagnostics, and research use.
        </p>

        <div className="space-y-2">

          <TechAccordion title="Inflammation scoring - raw redness values">
            <p className="text-xs text-ink-500 mb-3 leading-relaxed">
              Per-lesion redness index (R/G pixel ratio inside each segmentation mask),
              filtered to exclude specular highlights and shadows.
              Normalised: clip((RI - 1.10) / (1.40 - 1.10), 0, 1).
              Area-weighted mean gives the overall score.
            </p>
            <div className="grid text-[10px] font-bold uppercase tracking-widest text-ink-400
                            pb-1.5 border-b border-ink-200 mb-1"
                 style={{ gridTemplateColumns: '1.5rem 1fr 1fr 1fr 1fr' }}>
              <span>#</span>
              <span>Type</span>
              <span>Redness</span>
              <span>Score</span>
              <span>Stage</span>
            </div>
            {inflammation.lesions.map((l, i) => (
              <div key={l.index}
                   className={`grid py-2 text-xs items-center border-b border-ink-100 last:border-0
                               ${i % 2 === 0 ? 'bg-surface' : 'bg-muted/20'}`}
                   style={{ gridTemplateColumns: '1.5rem 1fr 1fr 1fr 1fr' }}>
                <span className="text-ink-400 font-mono">{l.index + 1}</span>
                <span className="text-ink-700">{l.lesion_type}</span>
                <span className="font-mono text-ink-600">{l.redness_index.toFixed(3)}</span>
                <span className="font-bold font-mono"
                      style={{ color: l.inflammation > 0.65 ? '#B42318' : l.inflammation > 0.4 ? '#92610E' : '#B7791F' }}>
                  {l.inflammation.toFixed(3)}
                </span>
                <span className="text-ink-400">{l.stage}</span>
              </div>
            ))}
            <p className="text-[10px] text-ink-400 mt-2">
              Overall score: area-weighted mean = {inflammation.overall_score.toFixed(4)} |
              RI low: 1.10 | RI high: 1.40
            </p>
          </TechAccordion>

          <TechAccordion title="Texture analysis - GLCM + LBP properties">
            <p className="text-xs text-ink-500 mb-3 leading-relaxed">
              Texture roughness uses Gray-Level Co-occurrence Matrix (GLCM) at d=1 and d=2 across
              4 angles (0 deg, 45 deg, 90 deg, 135 deg), averaged. Combined with multi-scale Local Binary Pattern
              (LBP) entropy at radii 1, 2, 3. Higher contrast and entropy indicate more irregular texture.
            </p>
            {[
              ['Contrast',        texture.contrast?.toFixed(4),        'Large local intensity variation'        ],
              ['Homogeneity',     texture.homogeneity?.toFixed(4),     'Low = more irregular surface'           ],
              ['Energy (ASM)',    texture.energy?.toFixed(4),          'Low = less uniform texture'             ],
              ['Correlation',     texture.correlation?.toFixed(4),     'Linear grey-level dependency'           ],
              ['LBP entropy',     texture.lbp_entropy?.toFixed(4),     'Higher = more micro-texture complexity' ],
              ['GLCM score',      `${texture.glcm_score} / 100`,       'Normalised roughness from GLCM'         ],
              ['LBP score',       `${texture.lbp_score} / 100`,        'Normalised roughness from LBP'          ],
              ['Final score',     `${texture.roughness_score} / 100`,  '0.55 x GLCM + 0.45 x LBP'              ],
              ['Pixels analysed', texture.pixel_count?.toLocaleString(), 'After lesion region exclusion'        ],
            ].map(([label, value, note]) => (
              <PropRow key={label} label={label} value={value} note={note} />
            ))}
          </TechAccordion>

          <TechAccordion title="Skin tone detection - per-region ITA values">
            <p className="text-xs text-ink-500 mb-3 leading-relaxed">
              ITA = arctan((L* - 50) / b*) x (180/pi). Computed from L*a*b* medians in up to 5 face
              regions after YCrCb skin mask, brightness filter (60-210), and dark-pixel exclusion
              (&gt;50 per channel). Outliers beyond 1.5 sigma excluded. Final = weighted median by pixel count.
            </p>
            {Object.entries(skin_tone.region_itas).map(([region, ita]) => (
              <PropRow key={region} label={region} value={`${ita} deg`} />
            ))}
            <PropRow label="Final ITA (weighted median)"  value={`${skin_tone.ita} deg`}           />
            <PropRow label="Fitzpatrick classification"   value={skin_tone.label}  mono={false} />
            <PropRow label="Detection confidence"         value={skin_tone.confidence} mono={false} />
            <PropRow label="Regions used"                 value={`${Object.keys(skin_tone.region_itas).length} / 5`} />
          </TechAccordion>

          <TechAccordion title="Thresholds and detection settings">
            <p className="text-xs text-ink-500 mb-3">Settings used for this analysis session.</p>
            <PropRow label="Model architecture"      value="YOLOv8m-seg"           mono={false} />
            <PropRow label="Task"                    value="Instance Segmentation"  mono={false} />
            <PropRow label="Input size"              value="640 x 640"                           />
            <PropRow label="Lesions detected"        value={String(result.lesion_count)}         />
            <PropRow label="Average confidence"      value={`${Math.round(result.avg_confidence * 100)}%`} />
            <PropRow label="Redness index low"       value="1.10" note="Below = low redness"     />
            <PropRow label="Redness index high"      value="1.40" note="Above = high redness"    />
            <PropRow label="Area small threshold"    value="500 px^2" note="Comedone / Papule"    />
            <PropRow label="Area large threshold"    value="2 000 px^2" note="Cystic / Nodule"    />
            <PropRow label="ITA outlier rejection"   value="1.5 sigma"  note="Per-region skin tone"   />
          </TechAccordion>

        </div>
      </section>

    </div>
  )
}
