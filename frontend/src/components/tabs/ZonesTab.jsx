import { useState } from 'react'

// -- Cautious, evidence-aware root cause rewrites ------------------------------
// Replaces overconfident causal claims with association language
const ZONE_OVERRIDES = {
  'Forehead': {
    explanation:
      'Forehead breakouts may be associated with hair products (pomades, dry shampoo, waxes), ' +
      'sweat and friction from headwear, or changes in sleep or cleansing routine. ' +
      'There is some observational evidence linking forehead acne with scalp product migration ' +
      'and inconsistent face-washing habits. Stress may contribute indirectly by affecting sleep ' +
      'and skin barrier function, though the direct link is not well-established from an image alone.',
    causes_grouped: {
      high:   ['Hair products (pomades, dry shampoo, wax)', 'Sweat or friction from headwear', 'Infrequent cleansing'],
      medium: ['Inconsistent sleep routine', 'Touching or rubbing the forehead', 'Pillowcase hygiene'],
      low:    ['Stress (indirect effect)', 'Diet pattern'],
    },
    action_plan: [
      'Switch to water-based, non-comedogenic hair products and keep hair off the forehead while sleeping.',
      'Wash your pillowcase every 2-3 days.',
      'Cleanse the forehead gently twice daily - especially if you sweat or use hair products.',
      'Avoid picking, scrubbing, or rubbing the area.',
    ],
    escalate: 'If forehead acne is persistent, painful, or spreading after 8-12 weeks of routine changes, consult a dermatologist.',
  },
  'T-Zone / Nose': {
    explanation:
      'The T-zone has the highest density of sebaceous glands and is naturally prone to congestion, ' +
      'blackheads, and whiteheads. Breakouts here may be associated with excess oil production, ' +
      'infrequent or over-cleansing, and high-glycaemic diet patterns. ' +
      'Nose blackheads are oxidised sebum plugs, not dirt - pore strips remove only the visible tip.',
    causes_grouped: {
      high:   ['Excess sebum / overactive oil glands', 'Over-cleansing (triggers rebound oil)', 'Enlarged pores'],
      medium: ['High-GI diet or sugar intake', 'Infrequent exfoliation', 'Heavy skincare products'],
      low:    ['Hormonal fluctuations'],
    },
    action_plan: [
      'Cleanse twice daily - no more, no less. Over-cleansing worsens oil production.',
      'Use a BHA exfoliant (salicylic acid 1-2%) 2-3x per week on the T-zone.',
      'Avoid pore strips - they can cause micro-tears and only remove the tip of the plug.',
      'Try a niacinamide serum to help regulate sebum over 4-6 weeks.',
    ],
    escalate: 'Persistent blackheads unresponsive to BHA after 6-8 weeks may benefit from a dermatologist-recommended comedolytic.',
  },
  'Left Cheek': {
    explanation:
      'Cheek breakouts may be associated with contact transfer from phones, pillowcases, hands, ' +
      'and makeup tools. The left cheek is more affected if you hold your phone on that side. ' +
      'There is evidence that phone screens carry bacteria that can contribute to cheek acne ' +
      'through direct skin contact.',
    causes_grouped: {
      high:   ['Phone screen contact (left side)', 'Pillowcase hygiene', 'Touching the face'],
      medium: ['Makeup brush or sponge contamination', 'Friction from masks or clothing', 'Infrequent pillowcase changes'],
      low:    ['Diet pattern', 'Stress (indirect)'],
    },
    action_plan: [
      'Clean your phone screen daily with an antibacterial wipe or use headphones/speaker mode.',
      'Change pillowcases every 2-3 days, or use a clean side each night.',
      'Avoid resting your face on your hand during work or study sessions.',
      'Wash makeup brushes weekly with a gentle cleanser.',
    ],
    escalate: 'If cheek acne is cystic, deep, or not improving after consistent hygiene changes for 8 weeks, see a dermatologist.',
  },
  'Right Cheek': {
    explanation:
      'Cheek breakouts may be associated with contact transfer from phones, pillowcases, hands, ' +
      'and makeup tools. The right cheek is more affected if you hold your phone on that side. ' +
      'Makeup brushes and sponges that are not cleaned regularly may also contribute.',
    causes_grouped: {
      high:   ['Phone screen contact (right side)', 'Pillowcase hygiene', 'Makeup brush contamination'],
      medium: ['Touching the face', 'Friction from masks or clothing', 'Hair falling on cheek'],
      low:    ['Diet pattern (dairy)', 'Stress (indirect)'],
    },
    action_plan: [
      'Clean your phone screen daily and avoid holding it against your cheek.',
      'Wash makeup brushes and sponges weekly.',
      'Change pillowcases every 2-3 days.',
      'If you use dairy products heavily, consider a 4-week trial reduction and monitor.',
    ],
    escalate: 'Persistent or painful cheek acne after consistent hygiene changes warrants a dermatologist visit.',
  },
  'Chin / Jaw': {
    explanation:
      'Chin and jaw acne is frequently associated with hormonal fluctuations, particularly androgen-driven ' +
      'oil production. In people who menstruate, cyclical jaw breakouts 7-10 days before a period are common. ' +
      'This zone is often more resistant to topical-only treatment. ' +
      'Note: this app cannot assess hormone levels - the association is based on lesion location pattern only.',
    causes_grouped: {
      high:   ['Hormonal fluctuations (androgen-driven oil)', 'Menstrual cycle pattern'],
      medium: ['High-stress periods (cortisol -> androgens)', 'Diet (dairy, high-sugar foods)'],
      low:    ['PCOS or persistent hormonal imbalance - consult a doctor if suspected'],
    },
    action_plan: [
      'Track breakout timing against your menstrual cycle - cyclical patterns suggest hormonal involvement.',
      'Use adapalene (retinoid) at night - one of the most effective topical options for jaw acne.',
      'Speak to a doctor if acne is persistent, deep, or cystic - hormonal options may be appropriate.',
      'Spearmint tea (2 cups daily) has some evidence for mild anti-androgen effect, though it is not a substitute for medical advice.',
    ],
    escalate: 'Cystic or nodular jaw acne that does not respond to topicals after 12 weeks likely requires prescription treatment. See a dermatologist.',
  },
}

// -- Status badge mapping ------------------------------------------------------
function urgencyToStatus(urgency, count) {
  if (urgency === 'Priority') return { label: 'Needs attention', cls: 'badge-priority' }
  if (urgency === 'Address')  return { label: 'Monitor',         cls: 'badge-address'  }
  return                             { label: 'Stable',          cls: 'badge-watch'    }
}

// -- Trigger chip groups -------------------------------------------------------
const GROUP_STYLES = {
  high:   { label: 'Most likely',          cls: 'bg-danger-50 text-danger-700 border border-danger-100'    },
  medium: { label: 'Possibly associated',  cls: 'bg-warning-50 text-warning-700 border border-warning-100' },
  low:    { label: 'Lifestyle context',    cls: 'bg-muted text-ink-500 border border-ink-200'              },
}

function TriggerGroup({ groupKey, causes }) {
  if (!causes?.length) return null
  const style = GROUP_STYLES[groupKey]
  return (
    <div className="mb-3">
      <p className="text-[10px] font-bold uppercase tracking-widest text-ink-400 mb-1.5">
        {style.label}
      </p>
      <div className="flex flex-wrap gap-1.5">
        {causes.map(c => (
          <span key={c} className={`inline-flex items-center text-xs font-medium rounded-full px-2.5 py-1 ${style.cls}`}>
            {c}
          </span>
        ))}
      </div>
    </div>
  )
}

// -- Zone card -----------------------------------------------------------------
function ZoneCard({ zone }) {
  const [open, setOpen] = useState(zone.urgency === 'Priority')
  const override  = ZONE_OVERRIDES[zone.zone]
  const status    = urgencyToStatus(zone.urgency, zone.count)
  const causes    = override?.causes_grouped ?? {}
  const actionPlan = override?.action_plan   ?? zone.targeted_tips
  const escalate  = override?.escalate

  return (
    <div className="card overflow-hidden">
      {/* Header */}
      <button
        className="w-full flex items-center justify-between p-5 text-left
                   hover:bg-muted/30 transition-colors duration-150 min-h-[56px]
                   focus-visible:outline-none focus-visible:ring-2
                   focus-visible:ring-inset focus-visible:ring-brand-500"
        onClick={() => setOpen(o => !o)}
        aria-expanded={open}
        aria-controls={`zone-body-${zone.zone.replace(/\s/g,'-')}`}
      >
        <div className="flex items-center gap-3">
          <span className="text-2xl" aria-hidden="true">{zone.icon}</span>
          <div>
            <p className="font-semibold text-ink-900 text-[15px] tracking-tight">{zone.zone}</p>
            <p className="text-xs text-ink-400 mt-0.5">
              {zone.count} lesion{zone.count !== 1 ? 's' : ''} detected in this zone
            </p>
          </div>
        </div>
        <div className="flex items-center gap-2 flex-shrink-0">
          <span className={status.cls}>{status.label}</span>
          <i className={`ti ${open ? 'ti-chevron-up' : 'ti-chevron-down'} text-ink-400 text-sm`} />
        </div>
      </button>

      {/* Body */}
      {open && (
        <div id={`zone-body-${zone.zone.replace(/[\s/]/g,'-')}`}
             className="border-t border-ink-100 px-5 pb-5 pt-4 space-y-5 fade-in">

          {/* Explanation - cautious language */}
          <div>
            <p className="text-[10px] font-bold uppercase tracking-widest text-ink-400 mb-1.5">
              About this zone
            </p>
            <p className="text-sm text-ink-500 leading-relaxed">
              {override?.explanation ?? zone.explanation}
            </p>
            <p className="text-xs text-ink-400 mt-2 italic">
              Association language only - this app cannot determine the exact cause from an image.
            </p>
          </div>

          {/* Trigger groups by relevance */}
          <div>
            <p className="text-[10px] font-bold uppercase tracking-widest text-ink-400 mb-2">
              Likely contributors
            </p>
            {Object.keys(causes).length > 0 ? (
              <>
                <TriggerGroup groupKey="high"   causes={causes.high}   />
                <TriggerGroup groupKey="medium" causes={causes.medium} />
                <TriggerGroup groupKey="low"    causes={causes.low}    />
              </>
            ) : (
              <div className="flex flex-wrap gap-1.5">
                {zone.likely_causes.map(c => (
                  <span key={c} className="tag">{c}</span>
                ))}
              </div>
            )}
          </div>

          {/* Action plan */}
          <div>
            <p className="text-[10px] font-bold uppercase tracking-widest text-ink-400 mb-2">
              Action plan
            </p>
            <div className="space-y-2">
              {actionPlan.map((tip, i) => (
                <div key={i} className="flex gap-2.5 text-sm text-ink-600 leading-snug">
                  <span className="text-brand-500 font-bold flex-shrink-0 mt-0.5">{i + 1}.</span>
                  <span>{tip}</span>
                </div>
              ))}
            </div>
          </div>

          {/* Ingredients */}
          <div>
            <p className="text-[10px] font-bold uppercase tracking-widest text-ink-400 mb-2">
              Recommended ingredients
            </p>
            <div className="flex flex-wrap gap-1.5">
              {zone.ingredients.map(ing => (
                <span key={ing} className="tag tag-brand text-xs">{ing}</span>
              ))}
            </div>
          </div>

          {/* When to escalate */}
          {escalate && (
            <div className="bg-muted rounded-md px-4 py-3 text-xs text-ink-600 leading-relaxed">
              <strong className="text-ink-700 block mb-0.5">When to escalate</strong>
              {escalate}
            </div>
          )}
        </div>
      )}
    </div>
  )
}

// -- Main component ------------------------------------------------------------
export default function ZonesTab({ result }) {
  const { zone_insights, zone_summary } = result

  if (!zone_insights?.length) {
    return (
      <div className="banner-info rounded-r-md">
        No zones with significant lesion concentrations detected.
        Zone analysis becomes more informative with multiple detected lesions.
      </div>
    )
  }

  return (
    <div className="space-y-5">
      {/* Summary */}
      <div className="banner-info rounded-r-md">
        <strong className="text-ink-700">Pattern summary: </strong>{zone_summary}
        <span className="block text-xs text-ink-400 mt-1">
          Zone patterns are observational - this tool cannot determine cause from an image alone.
        </span>
      </div>

      {/* Disclaimer */}
      <div className="flex items-start gap-2 text-xs text-ink-400 bg-muted/60 rounded-md px-4 py-3">
        <i className="ti ti-info-circle text-ink-300 flex-shrink-0 mt-0.5" />
        <span>
          Zone analysis shows where lesions appear and lists commonly associated factors.
          It does not diagnose the cause. Associations are drawn from general dermatology literature
          and should be considered alongside professional advice.
        </span>
      </div>

      {/* Zone cards */}
      <div className="space-y-3">
        {zone_insights.map(z => (
          <ZoneCard key={z.zone} zone={z} />
        ))}
      </div>
    </div>
  )
}
