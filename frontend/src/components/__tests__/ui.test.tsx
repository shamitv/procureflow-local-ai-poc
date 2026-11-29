import { describe, expect, it } from 'vitest'
import { render, screen } from '@testing-library/react'
import Badge from '../ui/Badge'
import DataTable, { type Column } from '../ui/DataTable'
import ErrorBanner from '../ui/ErrorBanner'
import EmptyState from '../ui/EmptyState'
import Button from '../ui/Button'

describe('UI primitives', () => {
  it('Badge renders the humanized status label', () => {
    render(<Badge status="pending_finance" />)
    expect(screen.getByText('Pending Finance')).toBeInTheDocument()
  })

  it('DataTable shows empty message when no rows', () => {
    const columns: Column<{ id: number; name: string }>[] = [{ key: 'name', header: 'Name', render: (r) => r.name }]
    render(<DataTable columns={columns} rows={[]} emptyMessage="Nothing here" />)
    expect(screen.getByText('Nothing here')).toBeInTheDocument()
  })

  it('DataTable renders rows and headers', () => {
    const columns: Column<{ id: number; name: string }>[] = [{ key: 'name', header: 'Name', render: (r) => r.name }]
    render(<DataTable columns={columns} rows={[{ id: 1, name: 'Alpha' }, { id: 2, name: 'Beta' }]} />)
    expect(screen.getByText('Name')).toBeInTheDocument()
    expect(screen.getByText('Alpha')).toBeInTheDocument()
    expect(screen.getByText('Beta')).toBeInTheDocument()
  })

  it('ErrorBanner exposes role=alert with the message', () => {
    render(<ErrorBanner message="Something broke" />)
    expect(screen.getByRole('alert')).toHaveTextContent('Something broke')
  })

  it('EmptyState shows title and optional action', () => {
    render(<EmptyState title="No data" message="Try again later" />)
    expect(screen.getByText('No data')).toBeInTheDocument()
    expect(screen.getByText('Try again later')).toBeInTheDocument()
  })

  it('Button forwards disabled state', () => {
    render(<Button disabled>Save</Button>)
    expect(screen.getByRole('button', { name: 'Save' })).toBeDisabled()
  })
})
