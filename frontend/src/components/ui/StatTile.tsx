import type { ReactNode } from 'react'
import Card from './Card'

export default function StatTile({ label, value, sub, icon }: { label: string; value: ReactNode; sub?: string; icon?: ReactNode }) {
  return (
    <Card pad className="stat-tile">
      <div className="flex-between" style={{ alignItems: 'center' }}>
        <span className="stat-label">{label}</span>
        {icon && <span style={{ opacity: 0.55 }}>{icon}</span>}
      </div>
      <span className="stat-value">{value}</span>
      {sub && <span className="stat-sub">{sub}</span>}
    </Card>
  )
}
