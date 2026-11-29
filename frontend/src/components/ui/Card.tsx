import type { CSSProperties, ReactNode } from 'react'

export default function Card({ title, subtitle, action, children, pad = true, className = '', style }: {
  title?: string; subtitle?: string; action?: ReactNode; children: ReactNode; pad?: boolean; className?: string; style?: CSSProperties
}) {
  return (
    <section className={`card ${pad ? 'card-pad' : ''} ${className}`} style={style}>
      {(title || action) && (
        <div className="flex-between mb-16" style={{ alignItems: 'center' }}>
          <div>
            {title && <h2 className="card-title" style={{ marginBottom: subtitle ? 4 : 0 }}>{title}</h2>}
            {subtitle && <p className="text-muted mt-4" style={{ fontSize: 12.5, margin: 0 }}>{subtitle}</p>}
          </div>
          {action}
        </div>
      )}
      {children}
    </section>
  )
}
