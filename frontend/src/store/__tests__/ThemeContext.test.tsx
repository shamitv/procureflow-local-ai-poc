import { describe, expect, it } from 'vitest'
import { render, screen, fireEvent } from '@testing-library/react'
import { ThemeProvider, useTheme } from '../ThemeContext'

function Probe() {
  const { theme, toggle } = useTheme()
  return (
    <div>
      <span data-testid="theme">{theme}</span>
      <button onClick={toggle}>toggle</button>
    </div>
  )
}

describe('ThemeContext', () => {
  it('defaults to light when nothing stored and no dark preference', () => {
    render(<ThemeProvider><Probe /></ThemeProvider>)
    expect(screen.getByTestId('theme').textContent).toBe('light')
    expect(document.documentElement.dataset.theme).toBe('light')
  })

  it('toggles theme, persists it, and sets the html data-theme attribute', () => {
    render(<ThemeProvider><Probe /></ThemeProvider>)
    fireEvent.click(screen.getByText('toggle'))
    expect(screen.getByTestId('theme').textContent).toBe('dark')
    expect(localStorage.getItem('procureflow.theme')).toBe('dark')
    expect(document.documentElement.dataset.theme).toBe('dark')
    fireEvent.click(screen.getByText('toggle'))
    expect(localStorage.getItem('procureflow.theme')).toBe('light')
  })
})
