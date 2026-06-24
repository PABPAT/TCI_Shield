// ============================================================
// TCI Shield — TypeScript Type Definitions
// Mirrors FastAPI Pydantic models for type safety
// ============================================================

// ============================================================
// CHAT TYPES
// ============================================================

export interface StartChatResponse {
  session_id: string
  message: string
}

export interface MessageRequest {
  session_id: string
  message: string
}

export interface MessageResponse {
  message: string
  policy_options_ready: boolean
  policy_options: PolicyOptions | null
  policy_issued: boolean
  policy_details: PolicyDetails | null
  error: string | null
}

export interface ResetRequest {
  session_id: string
}

export interface ResetResponse {
  session_id: string
  message: string
  session_status: string
}

export interface UploadResponse {
  message: string
  success: boolean
  financial_details: Record<string, number> | null
}

// ============================================================
// POLICY TYPES
// ============================================================

export interface PolicyOption {
  name: string
  indemnity_percentage: number
  waiting_period_days: number
  political_risk: boolean
  single_buyer_cover: boolean
  premium_rate: string
  annual_premium: string
  description: string
}

export interface PolicyOptions {
  option_1: PolicyOption
  option_2: PolicyOption
  option_3: PolicyOption
}

export interface PolicyDetails {
  policy_id: string
  customer_id: string
  risk_tier: string
  risk_score: number
  start_date?: string
  end_date?: string
}

export interface Policy {
  policy_id: string
  status: string
  risk_score: number
  risk_tier: string
  premium_rate: number
  annual_premium: number
  term_classification: string
  policy_start_date: string
  policy_end_date: string
  covered_buyers: string[]
  selected_option: string
  claims: Claim[]
}

export interface Customer {
  customer_id: string
  business_name: string
  registration_no: string
  industry: string
  trade_type: string
  annual_turnover: number
  country: string
  contact_email: string
  policies: Policy[]
  created_at: string
  updated_at: string
}

// ============================================================
// DASHBOARD TYPES
// ============================================================

export interface DashboardPolicy {
  business_name: string
  country: string
  industry: string
  customer_id: string
  policy_id: string
  status: string
  risk_tier: string
  risk_score: number
  premium_rate: number
  annual_premium: number
  policy_start_date: string
  policy_end_date: string
  covered_buyers: string[]
  claims: Claim[]
}

export interface DashboardMetrics {
  total_policies: number
  active_policies: number
  declined: number
  expired: number
  total_premium: number
  tier_breakdown: Record<string, number>
  active_sessions: number
}

// ============================================================
// CLAIMS TYPES
// ============================================================

export interface Claim {
  claim_id: string
  buyer_id: string
  invoice_amount: number
  claimed_amount: number
  status: string
  reason: string
  claim_date: string
  submitted_at: string
  reviewer_notes?: string
  updated_at?: string
}

export interface ClaimRequest {
  customer_id: string
  policy_id: string
  buyer_id: string
  invoice_amount: number
  claimed_amount: number
  reason: string
}

export interface ClaimResponse {
  claim_id: string
  policy_id: string
  status: string
  message: string
}

// ============================================================
// HITL TYPES
// ============================================================

export interface HITLApplication {
  application_id: string
  session_id: string
  review_status: string
  risk_score: number
  risk_tier: string
  trigger_reasons: string[]
  business_name: string
  created_at: string
  reviewed_at?: string
  reviewer_id?: string
  justification?: string
}

export interface ReviewDecision {
  application_id: string
  reviewer_id: string
  decision: string
  justification: string
  override_tier?: string | null
}

// ============================================================
// API RESPONSE WRAPPER
// ============================================================

export interface ApiError {
  detail: string
}
