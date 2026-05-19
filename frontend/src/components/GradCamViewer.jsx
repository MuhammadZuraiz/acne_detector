import { useState } from 'react'

const SUBTABS = [
  { id: 'blended',   label: 'Blended Overlay'    },
  { id: 'raw',       label: 'Raw Activation Map' },
  { id: 'technical', label: 'Technical Details'  },
]

export default function GradCamViewer({ gcBlendedB64, gcRawB64, gcInfo, gcStatus }) {
  const [sub, setSub] = useState('blended')

  const src = (b64) => `data:image/jpeg;base64,${b64}`
  const ok  = gcStatus === 'ok'

  return (
    <div className="card overflow-hidden">
      {/* Header */}
      <div className="px-5 pt-5 pb-3 border-b border-ink-200">
        <p className="font-semibold text-ink-900 text-[15px] mb-0.5">AI Attention Map</p>
        <p className="text-xs text-ink-500 leading-relaxed">
          Shows which image regions influenced detection most strongly.
          Warmer colours (red/orange) indicate higher model attention;
          cooler colours (blue) indicate lower attention. Activation outside
          detection boxes may indicate subtle texture signals below the confidence threshold.
        </p>
      </div>

      {/* Sub-tab nav - proper tablist ARIA */}
      <div
        role="tablist"
        aria-label="Attention map views"
        className="flex border-b border-ink-200 bg-muted/40 overflow-x-auto scrollbar-hide"
      >
        {SUBTABS.map(t => {
          const isActive = sub === t.id
          return (
            <button
              key={t.id}
              role="tab"
              aria-selected={isActive}
              aria-controls={`gradcam-panel-${t.id}`}
              id={`gradcam-tab-${t.id}`}
              onClick={() => setSub(t.id)}
              className={[
                'px-5 py-3 text-sm font-medium whitespace-nowrap',
                'transition-colors duration-150 min-h-[44px] border-b-2 -mb-px',
                'focus-visible:outline-none focus-visible:ring-2',
                'focus-visible:ring-inset focus-visible:ring-brand-500',
                isActive
                  ? 'text-brand-600 border-brand-600 bg-surface font-semibold'
                  : 'text-ink-500 border-transparent hover:text-ink-800 hover:bg-muted',
              ].join(' ')}
            >
              {t.label}
            </button>
          )
        })}
      </div>

      {/* Content */}
      <div className="p-5">
        {!ok && (
          <div className="banner-warn rounded-md" role="alert">
            AI attention map unavailable: {gcStatus}
          </div>
        )}

        {ok && (
          <>
            {/* Blended panel */}
            <div
              id="gradcam-panel-blended"
              role="tabpanel"
              aria-labelledby="gradcam-tab-blended"
              hidden={sub !== 'blended'}
            >
              {sub === 'blended' && gcBlendedB64 && (
                <img
                  src={src(gcBlendedB64)}
                  alt="AI attention map blended over the face photo - red areas show highest model focus, blue areas lowest"
                  className="w-full rounded-lg border border-ink-200 block"
                />
              )}
            </div>

            {/* Raw panel */}
            <div
              id="gradcam-panel-raw"
              role="tabpanel"
              aria-labelledby="gradcam-tab-raw"
              hidden={sub !== 'raw'}
            >
              {sub === 'raw' && (
                gcRawB64
                  ? <img
                      src={src(gcRawB64)}
                      alt="Raw backbone activation heatmap showing feature map channel activations"
                      className="w-full rounded-lg border border-ink-200 block"
                    />
                  : <div className="empty-state py-10">
                      <p className="empty-title">Raw map not available</p>
                      <p className="empty-body">The raw activation map could not be generated for this image.</p>
                    </div>
              )}
            </div>

            {/* Technical panel */}
            <div
              id="gradcam-panel-technical"
              role="tabpanel"
              aria-labelledby="gradcam-tab-technical"
              hidden={sub !== 'technical'}
            >
              {sub === 'technical' && (
                <div>
                  <p className="text-xs text-ink-500 mb-4 leading-relaxed">
                    Pipeline: forward hook on backbone layer {'->'} lesion-guided channel selection
                    {'->'} ReLU {'->'} normalise {'->'} bicubic upsample {'->'} JET colormap {'->'} 50/50 alpha blend.
                  </p>
                  {gcInfo && Object.entries(gcInfo).map(([k, v]) => (
                    <div key={k}
                         className="grid py-2.5 border-b border-ink-100 last:border-0 items-start"
                         style={{ gridTemplateColumns: '1fr auto', gap: '24px' }}>
                      <span className="text-sm text-ink-500 capitalize">{k.replace(/_/g, ' ')}</span>
                      {/* No truncate - wrap instead */}
                      <span className="font-mono text-sm font-semibold text-ink-800
                                       text-right break-all max-w-[55%]">
                        {v}
                      </span>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </>
        )}
      </div>
    </div>
  )
}
