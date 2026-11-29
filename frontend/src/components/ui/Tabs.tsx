export interface TabItem<V extends string = string> { value: V; label: string }

export default function Tabs<V extends string>({ tabs, active, onChange }: {
  tabs: TabItem<V>[]; active: V; onChange: (v: V) => void
}) {
  return (
    <div className="tabs" role="tablist">
      {tabs.map((t) => (
        <button key={t.value} role="tab" aria-selected={active === t.value} className={`tab ${active === t.value ? 'active' : ''}`} onClick={() => onChange(t.value)}>
          {t.label}
        </button>
      ))}
    </div>
  )
}
