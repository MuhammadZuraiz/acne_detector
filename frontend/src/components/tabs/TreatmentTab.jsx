import { useState, useRef, useCallback } from 'react'
import {
  ACCEPTED_IMAGE_TYPES,
  analyseIngredients,
  downloadReport,
  extractIngredients,
  parseIngredientText,
  validateImageFile,
} from '../../api.js'

// -- Timing chips --------------------------------------------------------------
function TimingChip({ label }) {
  const colors = {
    AM:    'bg-brand-50 text-brand-600 border-brand-100',
    PM:    'bg-ink-100 text-ink-600 border-ink-200',
    Daily: 'bg-success-50 text-success-600 border-success-100',
  }
  return (
    <span className={`inline-flex text-[10px] font-bold tracking-wider border
                      rounded-full px-2 py-0.5 uppercase ${colors[label] ?? colors.Daily}`}>
      {label}
    </span>
  )
}

// -- Category-first routine card -----------------------------------------------
function RoutineCard({ step, category, criteria, example, why, timing = [] }) {
  return (
    <div className="step-card">
      <div className="step-num flex-shrink-0">{step}</div>
      <div className="flex-1 min-w-0">
        <div className="flex items-center gap-2 flex-wrap mb-1">
          <p className="prod-tag mb-0">{category}</p>
          {timing.map(t => <TimingChip key={t} label={t} />)}
        </div>
        <p className="text-xs text-ink-400 mb-1">
          <strong className="text-ink-600">Look for: </strong>{criteria}
        </p>
        <p className="prod-name">{example}</p>
        <p className="prod-why">{why}</p>
      </div>
    </div>
  )
}

// -- Active ingredient card ----------------------------------------------------
function ActiveCard({ ingredient, product, why, timing = [] }) {
  return (
    <div className="prod-card">
      <div className="flex items-center gap-2 flex-wrap mb-1">
        <p className="prod-tag mb-0">{ingredient}</p>
        {timing.map(t => <TimingChip key={t} label={t} />)}
      </div>
      <p className="prod-name">{product}</p>
      <p className="prod-why">{why}</p>
    </div>
  )
}

// -- Ingredient checker --------------------------------------------------------
const ROUTINE_TABS = [
  { id: 'routine',  label: 'Daily Routine'      },
  { id: 'actives',  label: 'Active Ingredients' },
  { id: 'spot',     label: 'Spot Treatments'    },
]

// Ingredient checker stages
const STAGE = { IDLE: 'idle', EXTRACTED: 'extracted', ANALYSED: 'analysed' }

// Ingredient checker component
function IngredientChecker({ result }) {
  const [stage,       setStage]       = useState(STAGE.IDLE)
  const [loading,     setLoading]     = useState(false)
  const [labelImg,    setLabelImg]    = useState(null)     // File object
  const [labelPreview,setLabelPreview]= useState(null)     // data URL for preview
  const [extracted,   setExtracted]   = useState([])       // raw extracted list
  const [editedList,  setEditedList]  = useState('')       // user-editable textarea
  const [report,      setReport]      = useState(null)     // conflict analysis result
  const [apiError,    setApiError]    = useState(null)
  const [activeIngTab,setActiveIngTab]= useState('list')
  const [zoomImg,     setZoomImg]     = useState(false)
  const fileRef = useRef(null)

  const handleLabelUpload = useCallback(async (file) => {
    if (!file) return
    setApiError(null)
    setExtracted([])
    setEditedList('')
    setReport(null)
    setStage(STAGE.IDLE)

    const validationError = await validateImageFile(file)
    if (validationError) {
      setLabelImg(null)
      setLabelPreview(null)
      setApiError(validationError)
      return
    }

    setLabelImg(file)

    // Preview
    const reader = new FileReader()
    reader.onload = e => setLabelPreview(e.target.result)
    reader.readAsDataURL(file)

    // Call backend extract endpoint
    setLoading(true)
    try {
      const data = await extractIngredients(file)

      if (data.status === 'no_key') {
        setApiError('GROQ_API_KEY not configured on the server. Set it in backend/.env to enable ingredient OCR.')
        return
      }
      if (data.status === 'not_found') {
        setApiError('No ingredient list found in this image. Try a photo of the back of the product showing the INCI list.')
        return
      }
      if (data.ingredients?.length) {
        setExtracted(data.ingredients)
        setEditedList(data.ingredients.join(', '))
        setStage(STAGE.EXTRACTED)
      } else {
        setApiError(data.message ?? 'Could not extract ingredients.')
      }
    } catch (e) {
      setApiError(e.message)
    } finally {
      setLoading(false)
    }
  }, [])

  const handleAnalyse = async () => {
    // Parse the user-edited list
    const finalList = parseIngredientText(editedList)
    if (!finalList.length) {
      setApiError('Enter at least one ingredient to analyse.')
      return
    }

    setLoading(true)
    setApiError(null)
    try {
      const data = await analyseIngredients(finalList)
      setReport(data)
      setStage(STAGE.ANALYSED)
      setActiveIngTab('list')
    } catch (e) {
      setApiError(e.message)
    } finally {
      setLoading(false)
    }
  }

  // -- Verdict display logic (separate conflicts from concerns) --------------
  const VerdictDisplay = ({ report }) => {
    if (!report) return null
    const conflictCount = report.conflicts?.length ?? 0
    const concernCount  = report.potentially_harmful?.length ?? 0
    const hasConflicts  = conflictCount > 0
    const hasConcerns   = concernCount  > 0

    // Determine verdict colour based on actual issues
    const verdictCls =
      report.verdict === 'Consider replacing' ? 'text-danger-600' :
      report.verdict === 'Use with caution'   ? 'text-warning-600' :
      'text-success-600'

    return (
      <div className="space-y-3">
        {/* Verdict block */}
        <div className={`rounded-lg p-4 border ${
          hasConflicts ? 'bg-danger-50 border-danger-100' :
          hasConcerns  ? 'bg-warning-50 border-warning-100' :
          'bg-success-50 border-success-100'
        }`}>
          <p className="text-[10px] font-bold uppercase tracking-widest text-ink-400 mb-1">Verdict</p>
          <p className={`text-lg font-bold tracking-tight mb-1 ${verdictCls}`}>{report.verdict}</p>
          <p className="text-sm text-ink-600 leading-relaxed">{report.verdict_reason}</p>
        </div>

        {/* Separate conflict vs concern summary - never conflate them */}
        <div className="grid grid-cols-2 gap-3">
          <div className="bg-muted rounded-md p-3 text-center">
            <p className="text-[10px] font-bold uppercase tracking-widest text-ink-400 mb-1">
              Ingredient conflicts
            </p>
            <p className={`text-xl font-bold ${hasConflicts ? 'text-danger-600' : 'text-success-600'}`}>
              {conflictCount}
            </p>
            <p className="text-xs text-ink-400">
              {hasConflicts ? `${report.conflict_severity} severity` : 'None detected'}
            </p>
          </div>
          <div className="bg-muted rounded-md p-3 text-center">
            <p className="text-[10px] font-bold uppercase tracking-widest text-ink-400 mb-1">
              Potential concerns
            </p>
            <p className={`text-xl font-bold ${hasConcerns ? 'text-warning-600' : 'text-success-600'}`}>
              {concernCount}
            </p>
            <p className="text-xs text-ink-400">
              {hasConcerns ? 'Possible irritant(s)' : 'None detected'}
            </p>
          </div>
        </div>

        {/* Product metadata */}
        <p className="text-xs text-ink-400">
          <strong className="text-ink-600">{report.product_name}</strong>
          {' | '}{report.total_ingredients} ingredients analysed
        </p>
      </div>
    )
  }

  // -- Ingredient tab counts -------------------------------------------------
  const ingTabs = report ? [
    { id: 'list',       label: `Full list (${report.ingredients?.length ?? 0})`     },
    { id: 'beneficial', label: `Beneficial (${report.beneficial?.length ?? 0})`     },
    { id: 'concerns',   label: `Concerns (${report.potentially_harmful?.length ?? 0})` },
    { id: 'conflicts',  label: `Conflicts (${report.conflicts?.length ?? 0})`        },
  ] : []

  return (
    <div className="card overflow-hidden">
      <div className="px-5 pt-5 pb-3 border-b border-ink-200">
        <p className="font-semibold text-ink-900 text-[15px] mb-0.5">Ingredient Conflict Checker</p>
        <p className="text-xs text-ink-500">
          Upload a photo of your product's ingredient label. AI reads and extracts the list,
          you confirm it, then we check for conflicts with your acne profile.
        </p>
      </div>

      <div className="p-5 space-y-5">
        {/* Upload */}
        <div
          role="button"
          tabIndex={0}
          aria-label="Upload a product ingredient label photo"
          className={`border-[1.5px] border-dashed rounded-lg p-5 text-center cursor-pointer
                      transition-all duration-200
                      ${labelImg ? 'border-brand-300 bg-brand-50' : 'border-ink-300 bg-soft hover:border-brand-400 hover:bg-brand-50'}`}
          onClick={() => fileRef.current?.click()}
          onKeyDown={e => {
            if (e.target !== e.currentTarget) return
            if (e.key === 'Enter' || e.key === ' ') {
              e.preventDefault()
              fileRef.current?.click()
            }
          }}
        >
          {labelPreview ? (
            <div className="flex flex-col sm:flex-row gap-5 items-start">
              {/* Image preview - 35% */}
              <div className="w-full sm:w-[35%] flex-shrink-0">
                <div className="relative">
                  <img
                    src={labelPreview}
                    alt="Product label"
                    className="w-full rounded-lg border border-ink-200 object-contain max-h-48"
                  />
                  <button
                    onClick={e => { e.stopPropagation(); setZoomImg(true) }}
                    className="absolute top-2 right-2 w-7 h-7 bg-surface/90 border border-ink-200
                               rounded-full flex items-center justify-center shadow-sm hover:bg-muted"
                    title="Zoom"
                  >
                    <i className="ti ti-zoom-in text-ink-600 text-sm" />
                  </button>
                </div>
                <button
                  onClick={e => {
                    e.stopPropagation()
                    setLabelImg(null)
                    setLabelPreview(null)
                    setExtracted([])
                    setEditedList('')
                    setStage(STAGE.IDLE)
                    setReport(null)
                    setApiError(null)
                  }}
                  className="text-xs text-ink-400 hover:text-danger-600 mt-1.5 underline"
                >
                  Remove image
                </button>
              </div>
              {/* Status - 65% */}
              <div className="flex-1 text-left">
                {loading && (
                  <div className="flex items-center gap-2 text-sm text-ink-500">
                    <div className="spinner" /> Extracting ingredients...
                  </div>
                )}
                {apiError && (
                  <div className="banner-warn rounded-md text-sm">{apiError}</div>
                )}
                {stage === STAGE.EXTRACTED && !loading && (
                  <div className="banner-success rounded-r-md text-sm">
                    Ingredients extracted. Review and confirm below.
                  </div>
                )}
                {stage === STAGE.IDLE && !loading && !apiError && (
                  <p className="text-sm text-ink-400">Label uploaded - extracting...</p>
                )}
              </div>
            </div>
          ) : (
            <>
              <i className="ti ti-camera text-3xl text-ink-300 mb-2 block" />
              <p className="text-sm font-medium text-ink-600">Upload product label photo</p>
              {apiError && (
                <div role="alert" className="banner-warn rounded-md text-left mt-4">
                  {apiError}
                </div>
              )}
              <p className="text-xs text-ink-400 mt-1">Click to browse | JPG or PNG</p>
            </>
          )}
          <input ref={fileRef} type="file" accept={ACCEPTED_IMAGE_TYPES} className="hidden"
                 onChange={e => {
                   handleLabelUpload(e.target.files[0])
                   e.target.value = ''
                 }} />
        </div>

        {/* Image zoom lightbox */}
        {zoomImg && labelPreview && (
          <div
            className="fixed inset-0 z-50 bg-ink-900/80 flex items-center justify-center p-6"
            onClick={() => setZoomImg(false)}
          >
            <img src={labelPreview} alt="Product label zoom"
                 className="max-w-full max-h-full rounded-xl shadow-lg object-contain" />
            <button className="absolute top-4 right-4 w-10 h-10 bg-surface rounded-full
                               flex items-center justify-center shadow-md hover:bg-muted"
                    onClick={() => setZoomImg(false)}>
              <i className="ti ti-x text-ink-700" />
            </button>
          </div>
        )}

        {/* -- Stage 2: Review/edit extracted ingredients -- */}
        {stage === STAGE.EXTRACTED && !loading && (
          <div className="space-y-3 fade-in">
            <div className="flex items-center justify-between">
              <p className="text-sm font-semibold text-ink-700">
                Review extracted ingredients
              </p>
              <span className="text-xs text-ink-400 bg-muted border border-ink-200 rounded-full px-2.5 py-0.5">
                Extracted by AI | {extracted.length} ingredients identified
              </span>
            </div>
            <p className="text-xs text-ink-400 leading-relaxed">
              Check the list below. Remove any incorrect items or add missing ones, then confirm.
              Separate ingredients with commas.
            </p>
            <textarea
              value={editedList}
              onChange={e => setEditedList(e.target.value)}
              className="w-full border border-ink-200 rounded-md px-3 py-2.5 text-sm bg-surface
                         focus-visible:outline-none focus-visible:border-brand-500 focus-visible:ring-2 focus-visible:ring-brand-500/20
                         resize-y font-mono leading-relaxed"
              rows={5}
            />
            <div className="flex gap-3 items-center">
              <button
                onClick={handleAnalyse}
                disabled={loading || !editedList.trim()}
                className="btn-primary text-sm px-5 h-10 flex items-center gap-2"
              >
                <i className="ti ti-check" />
                Confirm &amp; analyse
              </button>
              <button
                onClick={() => { setEditedList(extracted.join(', ')) }}
                className="text-xs text-ink-400 hover:text-ink-600 underline"
              >
                Reset to extracted
              </button>
            </div>
          </div>
        )}

        {/* -- Stage 3: Analysis result -- */}
        {stage === STAGE.ANALYSED && report && !loading && (
          <div className="space-y-4 fade-in">
            <VerdictDisplay report={report} />

            {/* Ingredient tabs with counts */}
            <div className="border border-ink-200 rounded-lg overflow-hidden">
              <div className="flex border-b border-ink-200 overflow-x-auto scrollbar-hide bg-muted/30"
                   role="tablist" aria-label="Ingredient analysis tabs">
                {ingTabs.map(t => (
                  <button key={t.id} onClick={() => setActiveIngTab(t.id)}
                          role="tab"
                          aria-selected={activeIngTab === t.id}
                          className={[
                            'px-4 py-2.5 text-xs font-medium whitespace-nowrap',
                            'min-h-[44px] transition-colors duration-150 border-b-2 -mb-px',
                            'focus-visible:outline-none focus-visible:ring-2',
                            'focus-visible:ring-inset focus-visible:ring-brand-500',
                            activeIngTab === t.id
                              ? 'text-brand-600 border-brand-600 bg-surface font-semibold'
                              : 'text-ink-500 border-transparent hover:text-ink-800',
                          ].join(' ')}>
                    {t.label}
                  </button>
                ))}
              </div>

              <div className="p-4 max-h-72 overflow-y-auto text-sm fade-in">
                {/* Full list */}
                {activeIngTab === 'list' && (
                  <div className="flex flex-wrap gap-1.5">
                    {report.ingredients?.map((ing, i) => (
                      <span key={i} className="tag text-xs">{ing}</span>
                    ))}
                  </div>
                )}

                {/* Beneficial */}
                {activeIngTab === 'beneficial' && (
                  report.beneficial?.length
                    ? <div className="space-y-2">
                        {report.beneficial.map(([ing, note]) => (
                          <div key={ing}
                               className="prod-card border-l-success-600">
                            <p className="prod-tag text-success-600">Beneficial</p>
                            <p className="prod-name text-sm">{ing}</p>
                            <p className="prod-why text-xs">{note}</p>
                          </div>
                        ))}
                      </div>
                    : <p className="text-ink-400 text-center py-4">No recognised beneficial ingredients.</p>
                )}

                {/* Concerns */}
                {activeIngTab === 'concerns' && (
                  report.potentially_harmful?.length
                    ? <div className="space-y-2">
                        {report.potentially_harmful.map(([ing, note]) => (
                          <div key={ing} className="prod-card border-l-warning-600">
                            <p className="prod-tag text-warning-600">Potential concern</p>
                            <p className="prod-name text-sm">{ing}</p>
                            <p className="prod-why text-xs">{note}</p>
                          </div>
                        ))}
                      </div>
                    : <div className="banner-success rounded-r-md text-center py-3 text-sm">
                        No potential concerns detected.
                      </div>
                )}

                {/* Conflicts */}
                {activeIngTab === 'conflicts' && (
                  report.conflicts?.length
                    ? <div className="space-y-2">
                        {report.conflicts.map((c, i) => {
                          const sevCls = c.severity === 'High' ? 'border-l-danger-600 text-danger-600' :
                                         c.severity === 'Moderate' ? 'border-l-warning-600 text-warning-600' :
                                         'border-l-ink-300 text-ink-500'
                          return (
                            <div key={i} className={`prod-card ${sevCls}`}>
                              <p className={`prod-tag ${sevCls.split(' ')[1]}`}>{c.severity} conflict</p>
                              <p className="prod-name text-sm">
                                {c.ingredients_a?.slice(0,1).join('')} {'<->'} {c.ingredients_b?.slice(0,1).join('')}
                              </p>
                              <p className="prod-why text-xs">{c.explanation}</p>
                              {c.alternative && (
                                <p className="text-xs text-success-600 mt-1.5 font-medium">
                                  <i className="ti ti-arrow-right mr-1" />{c.alternative}
                                </p>
                              )}
                            </div>
                          )
                        })}
                      </div>
                    : <div className="banner-success rounded-r-md text-center py-3 text-sm">
                        No ingredient conflicts detected.
                      </div>
                )}
              </div>
            </div>

            {/* Re-analyse button */}
            <button onClick={() => setStage(STAGE.EXTRACTED)}
                    className="text-xs text-brand-600 hover:text-brand-700 underline">
              Edit ingredient list and re-analyse
            </button>
          </div>
        )}
      </div>
    </div>
  )
}

// -- PDF export ----------------------------------------------------------------
function PdfExport({ file, settings }) {
  const [downloading, setDownloading] = useState(false)
  const [dlErr,       setDlErr]       = useState(null)
  const [dlOk,        setDlOk]        = useState(false)
  const nameRef = useRef(null)

  const handleDownload = async () => {
    if (!file) { setDlErr('Original image not available.'); return }
    setDownloading(true); setDlErr(null); setDlOk(false)
    try {
      const blob = await downloadReport(file, {
        ...settings,
        patientName: nameRef.current?.value || 'Anonymous',
      })
      const url = URL.createObjectURL(blob)
      const a   = Object.assign(document.createElement('a'), {
        href: url, download: `acnescope_report_${Date.now()}.pdf`,
      })
      a.click(); URL.revokeObjectURL(url)
      setDlOk(true)
    } catch (e) {
      setDlErr(e.message)
    } finally {
      setDownloading(false)
    }
  }

  return (
    <div className="card p-5">
      <p className="card-title">Export PDF Report</p>

      <p className="text-xs text-ink-400 mb-4 leading-relaxed">
        PDF includes: result summary, detected lesions, routine suggestions,
        ingredient check findings, and a technical appendix.
        For educational use only - not a medical document.
      </p>

      <div className="flex flex-col sm:flex-row gap-3 items-start sm:items-end">
        <div className="flex-1">
          <label className="text-xs font-semibold text-ink-500 block mb-1.5">
            Name or label <span className="font-normal text-ink-400">(optional)</span>
          </label>
          <input
            ref={nameRef}
            type="text"
            placeholder="e.g. Patient A or your name"
            className="w-full border border-ink-200 rounded-md px-3 py-2 text-sm bg-surface
                       focus-visible:outline-none focus-visible:border-brand-500 focus-visible:ring-2 focus-visible:ring-brand-500/20"
          />
        </div>
        <button
          onClick={handleDownload}
          disabled={downloading}
          className="btn-primary flex items-center gap-2 shrink-0 h-12 px-6 text-sm font-bold"
        >
          {downloading
            ? <><div className="spinner" /> Generating...</>
            : <><i className="ti ti-download" /> Download PDF</>
          }
        </button>
      </div>

      {dlErr && <div className="banner-warn rounded-md mt-3 text-sm">{dlErr}</div>}
      {dlOk  && <div className="banner-success rounded-r-md mt-3 text-sm">Report downloaded successfully.</div>}
    </div>
  )
}

// -- Main component ------------------------------------------------------------
export default function TreatmentTab({ result, file, settings }) {
  const { recommendations, severity, inflammation } = result
  const [routineTab, setRoutineTab] = useState('routine')

  const isFlaring = inflammation?.acne_stage === 'Flaring'

  // -- Routine goal headline -------------------------------------------------
  const routineGoal = isFlaring
    ? 'Routine goal: calm active inflammation and protect barrier function'
    : severity === 'Severe'
    ? 'Routine goal: reduce bacterial load and prevent scarring - dermatologist strongly advised'
    : severity === 'Moderate'
    ? 'Routine goal: reduce active lesions and prevent post-acne marks'
    : 'Routine goal: maintain clear skin and prevent future breakouts'

  return (
    <div className="space-y-8">

      {/* Safety banner - always visible */}
      <div className="banner-info rounded-r-md text-sm leading-relaxed">
        <strong className="text-ink-700">Educational routine suggestion only.</strong>{' '}
        Patch test new products, introduce one active at a time, and consult a dermatologist
        if acne is painful, cystic, worsening, or not improving after 8-12 weeks.
      </div>

      {/* Flare-specific note */}
      {isFlaring && (
        <div className="banner-caution rounded-r-md text-sm leading-relaxed">
          <strong>Active flare detected.</strong>{' '}
          Skip exfoliating actives for now. Focus on gentle cleanser, moisturiser, and SPF.
          Reintroduce actives one at a time once the flare calms.
        </div>
      )}

      {/* Severe warning */}
      {recommendations.warning && (
        <div className="banner-warn rounded-md">{recommendations.warning}</div>
      )}

      {/* Additional notes */}
      {recommendations.skin_tone_notes?.map((n, i) => (
        <div key={i} className="banner-caution rounded-r-md text-sm">{n}</div>
      ))}

      {/* Routine goal */}
      <div className="flex items-center gap-3">
        <div className="w-1 h-10 rounded-full bg-brand-500 flex-shrink-0" />
        <p className="font-display text-lg font-normal tracking-tight text-ink-800 italic">
          {routineGoal}
        </p>
      </div>

      {/* -- Routine tabs -- */}
      <div>
        <div className="flex border-b border-ink-200 mb-5 overflow-x-auto scrollbar-hide">
          {ROUTINE_TABS.map(t => (
            <button key={t.id} onClick={() => setRoutineTab(t.id)}
                    role="tab"
                    aria-selected={routineTab === t.id}
                    className={[
                      'px-5 py-3 text-sm font-medium whitespace-nowrap min-h-[44px]',
                      'transition-colors duration-150 border-b-2 -mb-px',
                      'focus-visible:outline-none focus-visible:ring-2',
                      'focus-visible:ring-inset focus-visible:ring-brand-500',
                      routineTab === t.id
                        ? 'text-brand-600 border-brand-600 font-semibold'
                        : 'text-ink-500 border-transparent hover:text-ink-800',
                    ].join(' ')}>
              {t.label}
            </button>
          ))}
        </div>

        <div className="space-y-3 fade-in">
          {routineTab === 'routine' && (
            <>
              <RoutineCard
                step={1}
                category="Gentle cleanser"
                criteria="Non-comedogenic, fragrance-free, low irritation"
                example={recommendations.cleanser?.name}
                why={recommendations.cleanser?.why}
                timing={['AM', 'PM']}
              />
              <RoutineCard
                step={2}
                category="Lightweight moisturiser"
                criteria="Oil-free or gel-based, barrier support, non-comedogenic"
                example={recommendations.moisturiser?.name}
                why={recommendations.moisturiser?.why}
                timing={['AM', 'PM']}
              />
              <RoutineCard
                step={3}
                category="Broad-spectrum SPF"
                criteria="SPF 50+, non-comedogenic, lightweight"
                example={recommendations.spf?.name}
                why={recommendations.spf?.why}
                timing={['AM']}
              />

              {/* Routine safety note */}
              <div className="bg-muted rounded-md p-3 text-xs text-ink-500 leading-relaxed">
                <strong className="text-ink-600">Important: </strong>
                Product names above are illustrative examples only - equivalent products with the same
                formulation criteria work equally well. Always patch-test before full use.
              </div>
            </>
          )}

          {routineTab === 'actives' && (
            <>
              {isFlaring && (
                <div className="banner-caution rounded-r-md text-sm mb-3">
                  Active flare: skip exfoliating actives. Reintroduce once flare calms.
                </div>
              )}
              {recommendations.actives?.length
                ? recommendations.actives.map((a, i) => (
                    <ActiveCard key={i}
                      ingredient={a.ingredient}
                      product={a.product}
                      why={a.why}
                      timing={['PM']}
                    />
                  ))
                : <div className="banner-info rounded-r-md text-sm">
                    No active treatment ingredients indicated at this severity level.
                  </div>
              }
            </>
          )}

          {routineTab === 'spot' && (
            recommendations.spot_treatments?.length
              ? recommendations.spot_treatments.map((s, i) => (
                  <div key={i} className="prod-card">
                    <div className="flex items-center gap-2 flex-wrap mb-1">
                      <p className="prod-tag mb-0">
                        {s.zone} | {s.count} lesion{s.count !== 1 ? 's' : ''}
                      </p>
                      <TimingChip label="PM" />
                    </div>
                    <p className="prod-name">{s.name}</p>
                    <p className="prod-why">{s.why}</p>
                  </div>
                ))
              : <div className="banner-success rounded-r-md text-sm">
                  No specific spot treatment zones identified at this severity level.
                </div>
          )}
        </div>
      </div>

      {/* -- Ingredient conflict checker -- */}
      <div>
        <p className="sec-label">Ingredient Conflict Checker</p>
        <IngredientChecker result={result} />
      </div>

      {/* -- PDF export -- */}
      <div>
        <p className="sec-label">Export PDF Report</p>
        <PdfExport file={file} settings={settings} />
      </div>
    </div>
  )
}
