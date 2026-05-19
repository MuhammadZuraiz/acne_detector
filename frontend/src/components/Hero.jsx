export default function Hero() {
  return (
    <section className="text-center py-16 md:py-20">
      <div className="inline-flex items-center gap-1.5 text-[11px] font-bold tracking-[0.14em] uppercase
                      text-brand-600 bg-brand-50 border border-brand-100 rounded-full px-4 py-1.5 mb-6">
        AI-powered skin analysis
      </div>

      <h1 className="font-display text-4xl md:text-5xl lg:text-[3.25rem] font-normal
                     tracking-tight leading-[1.12] text-ink-900 mb-5">
        Personalised acne analysis,<br />
        <em className="italic text-brand-600">built around your skin.</em>
      </h1>

      <p className="text-ink-500 text-base md:text-[17px] max-w-xl mx-auto leading-relaxed mb-8">
        Upload a face photo to receive lesion detection, inflammation scoring,
        zone analysis, ingredient checks, and a downloadable PDF report.
      </p>

      {/* Capability chips */}
      <div className="flex flex-wrap justify-center gap-2 mb-2">
        {[
          { icon: 'ti-scan',             label: 'YOLOv8 lesion detection' },
          { icon: 'ti-palette',          label: 'Skin tone adjusted scoring' },
          { icon: 'ti-activity',         label: 'Inflammation analysis' },
          { icon: 'ti-flask',            label: 'Ingredient conflict checker' },
          { icon: 'ti-file-description', label: 'Exportable PDF report' },
        ].map(({ icon, label }) => (
          <span key={label}
            className="inline-flex items-center gap-1.5 text-xs font-medium text-ink-700
                       bg-surface border border-ink-200 rounded-full px-3 py-1.5">
            <i className={`ti ${icon} text-brand-500 text-[13px]`} />
            {label}
          </span>
        ))}
      </div>
    </section>
  )
}
