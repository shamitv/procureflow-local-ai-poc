import type { ReactNode } from 'react'

export default function EmptyState({ title, message, action }: { title: string; message?: string; action?: ReactNode }) {
  return (
    <div className="empty-state">
      <svg className="empty-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" aria-hidden="true">
        <path d="M3 7h18l-2 12H5L3 7Z" strokeLinejoin="round" />
        <path d="M8 7a4 4 0 0 1 8 0" strokeLinecap="round" />
      </svg>
      <h3>{title}</h3>
      {message && <p>{message}</p>}
      {action && <div className="mt-16">{action}</div>}
    </div>
  )
}
