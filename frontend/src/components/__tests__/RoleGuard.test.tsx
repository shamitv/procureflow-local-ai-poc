import { describe, expect, it, vi } from 'vitest'
import { render, screen } from '@testing-library/react'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import RoleGuard from '../RoleGuard'

const mockUseAuth = vi.fn()
vi.mock('../../store/AuthContext', () => ({ useAuth: () => mockUseAuth() }))

function renderGuarded() {
  return render(
    <MemoryRouter initialEntries={['/protected']}>
      <Routes>
        <Route path="/login" element={<div>Login page</div>} />
        <Route path="/dashboard" element={<div>Dashboard home</div>} />
        <Route path="/protected" element={<RoleGuard roles={['admin']}><div>Admin content</div></RoleGuard>} />
      </Routes>
    </MemoryRouter>,
  )
}

describe('RoleGuard', () => {
  it('redirects unauthenticated users to login', () => {
    mockUseAuth.mockReturnValue({ user: null, loading: false })
    renderGuarded()
    expect(screen.getByText('Login page')).toBeInTheDocument()
  })

  it('renders children when the user has an allowed role', () => {
    mockUseAuth.mockReturnValue({ user: { id: 1, role: 'admin', full_name: 'A', email: 'a@x.com', department_id: null, is_active: true, created_at: '' }, loading: false })
    renderGuarded()
    expect(screen.getByText('Admin content')).toBeInTheDocument()
  })

  it('redirects authenticated users without the required role to their home', () => {
    mockUseAuth.mockReturnValue({ user: { id: 2, role: 'employee', full_name: 'E', email: 'e@x.com', department_id: null, is_active: true, created_at: '' }, loading: false })
    renderGuarded()
    // employee ROLE_HOME is /dashboard → redirected away from admin content
    expect(screen.queryByText('Admin content')).not.toBeInTheDocument()
  })
})
