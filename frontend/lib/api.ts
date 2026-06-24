// ============================================================
// TCI Shield — API Service Layer
// Single source of truth for all FastAPI calls
// ============================================================

import {
  ClaimRequest,
  ClaimResponse,
  DashboardMetrics,
  DashboardPolicy,
  HITLApplication,
  MessageResponse,
  Policy,
  Customer,
  ResetResponse,
  ReviewDecision,
  StartChatResponse,
  UploadResponse,
} from './types'

const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000'

// ============================================================
// SECTION 1 -- BASE FETCH HELPER
// ============================================================

async function apiFetch<T>(
  endpoint: string,
  options: RequestInit = {}
): Promise<T> {
  const url = `${API_BASE_URL}${endpoint}`

  const response = await fetch(url, {
    headers: {
      'Content-Type': 'application/json',
      ...options.headers,
    },
    ...options,
  })

  if (!response.ok) {
    const error = await response.json().catch(() => ({ detail: 'Unknown error' }))
    throw new Error(error.detail || `HTTP ${response.status}`)
  }

  return response.json()
}

// ============================================================
// SECTION 2 -- CHAT API
// ============================================================

export const chatApi = {
  start: (email?: string): Promise<StartChatResponse> =>
    apiFetch<StartChatResponse>(
      `/chat/start${email ? `?email=${encodeURIComponent(email)}` : ''}`,
      { method: 'POST' }
    ),

  message: (session_id: string, message: string): Promise<MessageResponse> =>
    apiFetch<MessageResponse>('/chat/message', {
      method: 'POST',
      body: JSON.stringify({ session_id, message }),
    }),

  upload: async (session_id: string, file: File): Promise<UploadResponse> => {
    const formData = new FormData()
    formData.append('session_id', session_id)
    formData.append('file', file)

    const response = await fetch(`${API_BASE_URL}/chat/upload`, {
      method: 'POST',
      body: formData,
    })

    if (!response.ok) {
      const error = await response.json().catch(() => ({ detail: 'Upload failed' }))
      throw new Error(error.detail || `HTTP ${response.status}`)
    }

    return response.json()
  },

  reset: (session_id: string): Promise<ResetResponse> =>
    apiFetch<ResetResponse>('/chat/reset', {
      method: 'POST',
      body: JSON.stringify({ session_id }),
    }),
}

// ============================================================
// SECTION 3 -- POLICY API
// ============================================================

export const policyApi = {
  getLatest: (): Promise<{ customer: Customer; policy: Policy }> =>
    apiFetch('/policy/latest'),

  getById: (policy_id: string): Promise<{ customer: Customer; policy: Policy }> =>
    apiFetch(`/policy/${policy_id}`),

  getByCustomer: (customer_id: string): Promise<{ customer: Customer; policies: Policy[] }> =>
    apiFetch(`/policy/customer/${customer_id}`),

  getByEmail: (email: string): Promise<{ customer: Customer | null; policy: Policy | null; message?: string }> =>
    apiFetch(`/policy/by-email/${encodeURIComponent(email)}`),
}

// ============================================================
// SECTION 4 -- DASHBOARD API
// ============================================================

export const dashboardApi = {
  getPolicies: (): Promise<{ policies: DashboardPolicy[]; count: number }> =>
    apiFetch('/dashboard/policies'),

  getMetrics: (): Promise<DashboardMetrics> =>
    apiFetch('/dashboard/metrics'),

  getPoliciesByTier: (tier: string): Promise<{ policies: DashboardPolicy[]; count: number; tier: string }> =>
    apiFetch(`/dashboard/policies/${tier}`),
}

// ============================================================
// SECTION 5 -- CLAIMS API
// ============================================================

export const claimsApi = {
  submit: (claim: ClaimRequest): Promise<ClaimResponse> =>
    apiFetch<ClaimResponse>('/claims/submit', {
      method: 'POST',
      body: JSON.stringify(claim),
    }),

  getByPolicy: (customer_id: string, policy_id: string) =>
    apiFetch(`/claims/${customer_id}/${policy_id}`),

  updateStatus: (data: {
    customer_id: string
    policy_id: string
    claim_id: string
    status: string
    notes?: string
  }) =>
    apiFetch('/claims/status', {
      method: 'PUT',
      body: JSON.stringify(data),
    }),
}

// ============================================================
// SECTION 6 -- HITL API
// ============================================================

export const hitlApi = {
  getQueue: (): Promise<{ queue: HITLApplication[]; count: number }> =>
    apiFetch('/hitl/queue'),

  getApplication: (application_id: string): Promise<HITLApplication> =>
    apiFetch(`/hitl/${application_id}`),

  recordDecision: (decision: ReviewDecision) =>
    apiFetch('/hitl/decide', {
      method: 'POST',
      body: JSON.stringify(decision),
    }),
}

// ============================================================
// SECTION 7 -- HEALTH API
// ============================================================

export const healthApi = {
  check: () => apiFetch('/health'),
}