import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { api, ApiError, setToken, clearToken } from '../api'

const mockFetch = vi.fn()
vi.stubGlobal('fetch', mockFetch)

function jsonResponse(status: number, body: unknown) {
  return new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } })
}

describe('api client', () => {
  beforeEach(() => { mockFetch.mockReset(); localStorage.clear() })
  afterEach(() => clearToken())

  it('attaches the bearer token when present', async () => {
    setToken('test-token-123')
    mockFetch.mockResolvedValueOnce(jsonResponse(200, { ok: true }))
    await api.get('/api/v1/auth/me')
    const [url, init] = mockFetch.mock.calls[0] as [string, RequestInit]
    expect(url).toContain('/api/v1/auth/me')
    expect((init.headers as Record<string, string>)['Authorization']).toBe('Bearer test-token-123')
  })

  it('omits Authorization header when no token is stored', async () => {
    mockFetch.mockResolvedValueOnce(jsonResponse(200, {}))
    await api.get('/health')
    const [, init] = mockFetch.mock.calls[0] as [string, RequestInit]
    expect((init.headers as Record<string, string>)['Authorization']).toBeUndefined()
  })

  it('throws ApiError with code and message from the error envelope', async () => {
    mockFetch.mockResolvedValueOnce(jsonResponse(403, { error: { code: 'forbidden', message: 'Not your department', details: null } }))
    await expect(api.get('/x')).rejects.toMatchObject({ name: 'ApiError', status: 403, code: 'forbidden', message: 'Not your department' })
  })

  it('wraps network failures in a network_error ApiError', async () => {
    mockFetch.mockRejectedValueOnce(new TypeError('Failed to fetch'))
    await expect(api.get('/x')).rejects.toMatchObject({ name: 'ApiError', status: 0, code: 'network_error' })
  })

  it('returns parsed JSON on success', async () => {
    mockFetch.mockResolvedValueOnce(jsonResponse(200, { items: [1, 2, 3], total: 3 }))
    const data = await api.get<{ items: number[]; total: number }>('/x')
    expect(data.total).toBe(3)
    expect(data.items).toHaveLength(3)
  })
})
