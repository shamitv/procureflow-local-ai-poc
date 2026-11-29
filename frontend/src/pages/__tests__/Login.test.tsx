import { describe, expect, it, vi } from 'vitest'
import { render, screen, fireEvent, waitFor } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import Login from '../Login'

const mockLogin = vi.fn()
vi.mock('../../store/AuthContext', () => ({ useAuth: () => ({ login: mockLogin }) }))

function renderLogin() {
  return render(<MemoryRouter><Login /></MemoryRouter>)
}

describe('Login page', () => {
  it('shows a validation error when submitting empty fields', async () => {
    renderLogin()
    fireEvent.click(screen.getByRole('button', { name: /sign in/i }))
    await waitFor(() => expect(screen.getByRole('alert')).toHaveTextContent('Enter your email and password'))
    expect(mockLogin).not.toHaveBeenCalled()
  })

  it('calls login with trimmed credentials on submit', async () => {
    mockLogin.mockResolvedValueOnce({ id: 1, role: 'employee', full_name: 'T', email: 't@x.com', department_id: null, is_active: true, created_at: '' })
    renderLogin()
    fireEvent.change(screen.getByLabelText('Email'), { target: { value: '  t@x.com  ' } })
    fireEvent.change(screen.getByLabelText('Password'), { target: { value: 'secret123' } })
    fireEvent.click(screen.getByRole('button', { name: /sign in/i }))
    await waitFor(() => expect(mockLogin).toHaveBeenCalledWith('t@x.com', 'secret123'))
  })
})
