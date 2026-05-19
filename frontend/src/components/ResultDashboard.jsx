import { useState, useRef, useEffect } from 'react'
import OverviewTab    from './tabs/OverviewTab.jsx'
import SkinProfileTab from './tabs/SkinProfileTab.jsx'
import ZonesTab       from './tabs/ZonesTab.jsx'
import TreatmentTab   from './tabs/TreatmentTab.jsx'
import ProgressTab    from './tabs/ProgressTab.jsx'

const TABS = [
  { id: 'overview',  label: 'Overview',     icon: 'ti-layout-dashboard' },
  { id: 'skin',      label: 'Skin Profile', icon: 'ti-user-scan'        },
  { id: 'zones',     label: 'Zones',        icon: 'ti-map-2'            },
  { id: 'treatment', label: 'Treatment',    icon: 'ti-clipboard-list'   },
  { id: 'progress',  label: 'Progress',     icon: 'ti-trending-up'      },
]

export default function ResultDashboard({ result, file, settings }) {
  const [active,       setActive]       = useState('overview')
  const [showScrollHint, setScrollHint] = useState(false)
  const navRef = useRef(null)

  // Show mobile scroll hint if tab bar overflows
  useEffect(() => {
    const nav = navRef.current
    if (!nav) return
    const check = () => setScrollHint(nav.scrollWidth > nav.clientWidth)
    check()
    window.addEventListener('resize', check)
    return () => window.removeEventListener('resize', check)
  }, [])

  const handleTabClick = (id) => {
    setActive(id)
    // Scroll active tab into view on mobile
    const btn = navRef.current?.querySelector(`[data-tab="${id}"]`)
    btn?.scrollIntoView({ behavior: 'smooth', inline: 'center', block: 'nearest' })
    // Scroll page to top of content
    window.scrollTo({ top: 0, behavior: 'smooth' })
  }

  return (
    <div>
      {/* -- Sticky tab bar -- */}
      <div className="tab-bar-sticky -mx-5 md:-mx-10 mb-6 relative">
        <nav
          ref={navRef}
          className="flex overflow-x-auto scrollbar-hide px-5 md:px-10"
          role="tablist"
          aria-label="Analysis results navigation"
        >
          {TABS.map(t => {
            const isActive = active === t.id
            return (
              <button
                key={t.id}
                data-tab={t.id}
                role="tab"
                aria-selected={isActive}
                aria-current={isActive ? 'page' : undefined}
                aria-controls={`panel-${t.id}`}
                id={`tab-${t.id}`}
                onClick={() => handleTabClick(t.id)}
                className={[
                  'flex items-center gap-1.5 px-4 md:px-5 py-3.5',
                  'text-sm font-medium whitespace-nowrap',
                  'transition-colors duration-150 min-h-[44px]',
                  'border-b-2 -mb-px',
                  'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-brand-500',
                  isActive
                    ? 'text-brand-600 border-brand-600 font-semibold'
                    : 'text-ink-500 border-transparent hover:text-ink-900 hover:bg-muted/60',
                ].join(' ')}
              >
                <i className={`ti ${t.icon} text-[15px]`} aria-hidden="true" />
                <span>{t.label}</span>
              </button>
            )
          })}
        </nav>

        {/* Mobile scroll hint - fades out after first scroll */}
        {showScrollHint && (
          <div className="absolute right-0 top-0 bottom-0 w-8
                          bg-gradient-to-l from-page/80 to-transparent pointer-events-none
                          flex items-center justify-end pr-1 md:hidden"
               aria-hidden="true">
            <i className="ti ti-chevron-right text-ink-400 text-xs" />
          </div>
        )}
      </div>

      {/* -- Tab panels -- */}
      {TABS.map(t => (
        <div
          key={t.id}
          id={`panel-${t.id}`}
          role="tabpanel"
          aria-labelledby={`tab-${t.id}`}
          hidden={active !== t.id}
          className={active === t.id ? 'fade-in' : ''}
        >
          {active === t.id && (
            <>
              {t.id === 'overview'  && <OverviewTab    result={result} />}
              {t.id === 'skin'      && <SkinProfileTab result={result} />}
              {t.id === 'zones'     && <ZonesTab       result={result} />}
              {t.id === 'treatment' && <TreatmentTab   result={result} file={file} settings={settings} />}
              {t.id === 'progress'  && <ProgressTab    result={result} />}
            </>
          )}
        </div>
      ))}
    </div>
  )
}
