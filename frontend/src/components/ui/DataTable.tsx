import type { ReactNode } from 'react'

export interface Column<T> {
  key: string
  header: string
  render: (row: T) => ReactNode
  width?: string
}

export default function DataTable<T extends { id: number | string }>({ columns, rows, emptyMessage = 'No records found' }: {
  columns: Column<T>[]; rows: T[]; emptyMessage?: string
}) {
  if (rows.length === 0) {
    return <div className="empty-state" style={{ padding: '32px 16px' }}><p>{emptyMessage}</p></div>
  }
  return (
    <div className="table-wrap">
      <table className="data-table">
        <thead>
          <tr>{columns.map((c) => <th key={c.key} style={c.width ? { width: c.width } : undefined}>{c.header}</th>)}</tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr key={String(row.id)}>{columns.map((c) => <td key={c.key}>{c.render(row)}</td>)}</tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
