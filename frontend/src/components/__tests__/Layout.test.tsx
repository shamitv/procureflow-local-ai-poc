import { describe, expect, it, vi } from 'vitest'
import { render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import Layout from '../Layout'

const mockUseAuth = vi.fn()
vi.mock('../../store/AuthContext', () => ({ useAuth: () => mockUseAuth() }))
vi.mock('../../store/ThemeContext', () => ({ useTheme: () => ({ theme: 'light', toggle: vi.fn() }) }))

function renderWith(role: string) {
  mockUseAuth.mockReturnValue({ user: { id: 1, role, full_name: 'Test User', email: 't@example.com', department_id: null, is_active: true, created_at: '' }, logout: vi.fn() })
  return render(<MemoryRouter><Layout /></MemoryRouter>)
}

describe('Layout navigation', () => {
  it('shows employee nav items and hides admin-only items', () => {
    renderWith('employee')
    expect(screen.getAllByText('Dashboard').length).toBeGreaterThan(0)
    expect(screen.getAllByText('New Request').length).toBeGreaterThan(0)
    expect(screen.queryByText('Users')).not.toBeInTheDocument()
    expect(screen.queryByText('Audit Log')).not.toBeInTheDocument()
  })

  it('shows admin nav items to administrators', () => {
    renderWith('admin')
    expect(screen.getByText('Users')).toBeInTheDocument()
    expect(screen.getByText('Departments')).toBeInTheDocument()
    expect(screen.getByText('Audit Log')).toBeInTheDocument()
    expect(screen.getByText('System Health')).toBeInTheDocument()
  })

  it('shows finance queue only to finance approvers', () => {
    renderWith('finance_approver')
    expect(screen.getByText('Finance Queue')).toBeInTheDocument()
    expect(screen.queryByText('Approvals')).not.toBeInTheDocument()
  })
})
