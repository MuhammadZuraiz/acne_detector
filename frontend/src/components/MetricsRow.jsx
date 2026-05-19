const SEV_COLOR = {
  Clear:    'text-success-600',
  Mild:     'text-success-600',
  Moderate: 'text-warning-600',
  Severe:   'text-danger-600',
}
const INFL_COLOR = {
  Low:        'text-success-600',
  Moderate:   'text-warning-600',
  High:       'text-warning-700',
  'Very High':'text-danger-600',
}

function confLabel(c) {
  if (c >= 0.70) return { text: 'High confidence',       cls: 'text-success-600' }
  if (c >= 0.55) return { text: 'Moderate confidence',   cls: 'text-warning-600' }
  return               { text: 'Borderline - low confidence', cls: 'text-ink-500'    }
}

function MetricChip({ label, value, color, note }) {
  return (
    <div className="metric-card" role="figure" aria-label={`${label}: ${value}`}>
      <div className={`metric-val ${color}`}>{value}</div>
      <div className="metric-lbl">{label}</div>
      {note && <div className="text-[10px] text-ink-400 mt-1">{note}</div>}
    </div>
  )
}

export default function MetricsRow({ result }) {
  const {
    lesion_count, severity, avg_confidence,
    inflammation, skin_tone,
  } = result

  const inflam   = inflammation
  const lowConf  = avg_confidence < 0.55
  const confInfo = confLabel(avg_confidence)

  // Human-readable summary
  const domType = inflam?.dominant_type && inflam.dominant_type !== 'Unknown'
    ? inflam.dominant_type.toLowerCase() + 's'
    : 'lesions'

  const headline =
    lesion_count === 0
      ? 'No active lesions detected'
      : `${severity} acne detected`

  const desc =
    lesion_count === 0
      ? 'No lesions were found above the detection threshold. Maintain a gentle preventive routine.'
      : `${lesion_count} lesion${lesion_count !== 1 ? 's' : ''} found, predominantly ${domType}, ` +
        `with ${inflam?.overall_label?.toLowerCase() ?? 'unknown'} inflammation signals ` +
        `(${Math.round((inflam?.overall_score ?? 0) * 100)}%).`

  return (
    <div className="mt-6 mb-5 space-y-3 fade-in">

      {/* -- Summary card -- */}
      <div className="card p-5 md:p-6 flex flex-col md:flex-row gap-4 md:items-center shadow-sm">
        <div className="flex-1 min-w-0">
          <p className={`font-display text-xl md:text-2xl tracking-tight mb-1
                         ${SEV_COLOR[severity] ?? 'text-ink-900'}`}>
            {headline}
          </p>
          <p className="text-sm text-ink-500 leading-relaxed">{desc}</p>

          {/* Low confidence banner */}
          {lowConf && (
            <div className="mt-3 text-xs text-warning-700 bg-warning-50 border border-warning-100
                            rounded-md px-3 py-2 leading-relaxed">
              <strong>Result needs review:</strong> average detection confidence is low
              ({Math.round(avg_confidence * 100)}%). The image quality or lighting may have
              affected accuracy. Try a clearer photo before relying on this report.
            </div>
          )}

          {/* Disclaimer line */}
          <p className="text-[11px] text-ink-400 mt-2">
            Image-based estimate only | not a medical diagnosis
          </p>
        </div>

        {/* -- Metric chips - 2-col mobile, 3-col sm, 5-col md+ -- */}
        <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-5 gap-2 md:flex-shrink-0">
          <MetricChip
            label="Lesions"
            value={lesion_count}
            color="text-brand-600"
          />
          <div className="metric-card" role="figure" aria-label={`Severity: ${severity}`}>
            <span
              className={[
                'rounded-full px-3 py-1 text-xs font-bold uppercase tracking-wide',
                severity === 'Clear' || severity === 'Mild'
                  ? 'bg-success-50 text-success-600 border border-success-100'
                  : severity === 'Moderate'
                  ? 'bg-warning-50 text-warning-600 border border-warning-100'
                  : 'bg-danger-50 text-danger-600 border border-danger-100',
              ].join(' ')}
              role="status"
            >
              {severity}
            </span>
            <div className="metric-lbl mt-2">Severity</div>
          </div>
          <MetricChip
            label="Inflammation"
            value={`${Math.round((inflam?.overall_score ?? 0) * 100)}%`}
            color={INFL_COLOR[inflam?.overall_label] ?? 'text-ink-700'}
            note={inflam?.overall_label}
          />
          <MetricChip
            label="Confidence"
            value={`${Math.round(avg_confidence * 100)}%`}
            color={confInfo.cls}
            note={lowConf ? 'Low - review' : 'Avg'}
          />
          <MetricChip
            label="Skin Tone"
            value={`Type ${skin_tone?.fitzpatrick ?? 'Unknown'}`}
            color="text-ink-700"
            note="Estimated"
          />
        </div>
      </div>

      {/* -- Confidence band legend -- */}
      <div className="flex flex-wrap gap-2 items-center text-xs text-ink-400">
        <span className="font-medium text-ink-600">Detection confidence:</span>
        {[
          { label: 'High >= 70%',        cls: 'bg-success-50 text-success-600 border-success-100' },
          { label: 'Moderate 55-70%',    cls: 'bg-warning-50 text-warning-600 border-warning-100' },
          { label: 'Borderline  < 55%',  cls: 'bg-muted text-ink-500 border-ink-200' },
        ].map(({ label, cls }) => (
          <span key={label}
                className={`border rounded-full px-2.5 py-0.5 font-medium ${cls}`}>
            {label}
          </span>
        ))}
        <span className={`ml-auto font-medium ${confInfo.cls}`}>{confInfo.text}</span>
      </div>
    </div>
  )
}
