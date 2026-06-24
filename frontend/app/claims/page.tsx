'use client'

import { useState, useEffect } from 'react'
import { useSession } from 'next-auth/react'
import { claimsApi, policyApi } from '@/lib/api'
import { ClaimResponse } from '@/lib/types'
import { Badge, Button, Card, ErrorMessage } from '@/components/ui'

export default function ClaimsPage() {
  const { data: session }                 = useSession()
  const isAdmin                           = session?.user?.role === 'admin'

  // Submit claim state
  const [customerId, setCustomerId]       = useState('')
  const [policyId, setPolicyId]           = useState('')
  const [buyerId, setBuyerId]             = useState('')
  const [invoiceAmount, setInvoiceAmount] = useState('')
  const [claimedAmount, setClaimedAmount] = useState('')
  const [reason, setReason]               = useState('PROTRACTED_DEFAULT')
  const [isSubmitting, setIsSubmitting]   = useState(false)
  const [result, setResult]               = useState<ClaimResponse | null>(null)
  const [error, setError]                 = useState<string | null>(null)

  // View claims state
  const [viewCustomerId, setViewCustomerId] = useState('')
  const [viewPolicyId, setViewPolicyId]     = useState('')
  const [claims, setClaims]                 = useState<any[]>([])
  const [isLoadingClaims, setIsLoadingClaims] = useState(false)

  // Auto-populate customer/policy for non-admin users
  useEffect(() => {
    if (!isAdmin && session?.user?.email) {
      const prefillFromEmail = async () => {
        try {
          const data = await policyApi.getByEmail(session.user!.email!)
          if (data.customer && data.policy) {
            setCustomerId(data.customer.customer_id)
            setPolicyId(data.policy.policy_id)
            setViewCustomerId(data.customer.customer_id)
            setViewPolicyId(data.policy.policy_id)
          }
        } catch { /* silent — user may not have a policy yet */ }
      }
      prefillFromEmail()
    }
  }, [session, isAdmin])

  const submitClaim = async () => {
    if (!customerId || !policyId || !buyerId || !invoiceAmount || !claimedAmount) {
      setError('Please fill in all required fields.')
      return
    }
    setIsSubmitting(true)
    setError(null)
    try {
      const response = await claimsApi.submit({
        customer_id: customerId,
        policy_id: policyId,
        buyer_id: buyerId,
        invoice_amount: parseFloat(invoiceAmount),
        claimed_amount: parseFloat(claimedAmount),
        reason,
      })
      setResult(response)
    } catch (err: any) {
      setError(err.message || 'Failed to submit claim.')
    } finally {
      setIsSubmitting(false)
    }
  }

  const viewClaims = async () => {
    if (!viewCustomerId || !viewPolicyId) {
      setError('Please provide customer ID and policy ID.')
      return
    }
    setIsLoadingClaims(true)
    setError(null)
    try {
      const response: any = await claimsApi.getByPolicy(viewCustomerId, viewPolicyId)
      setClaims(response.claims || [])
    } catch (err: any) {
      setError(err.message || 'Failed to load claims.')
    } finally {
      setIsLoadingClaims(false)
    }
  }

  const resetForm = () => {
    setResult(null)
    setBuyerId('')
    setInvoiceAmount('')
    setClaimedAmount('')
  }

  return (
    <div className="p-6">
      <div className="mb-6">
        <h1 className="text-2xl font-bold text-slate-800">📋 Claims</h1>
        <p className="text-slate-500 text-sm">Submit and track insurance claims</p>
      </div>

      {error && <div className="mb-4"><ErrorMessage message={error} onDismiss={() => setError(null)} /></div>}

      <div className="grid grid-cols-2 gap-6">
        {/* Submit Claim */}
        <Card title="Submit a Claim">
          {result ? (
            <div>
              <ErrorMessage
                message={`Claim ${result.claim_id} submitted. Status: ${result.status}`}
                variant="success"
              />
              <div className="mt-3 space-y-1 text-sm">
                <p><span className="text-slate-500">Claim ID:</span> <span className="font-mono font-bold">{result.claim_id}</span></p>
                <p><span className="text-slate-500">Policy:</span> {result.policy_id}</p>
                <p className="text-slate-600">{result.message}</p>
              </div>
              <Button variant="outline" size="sm" onClick={resetForm} className="mt-3">
                Submit another claim
              </Button>
            </div>
          ) : (
            <div className="space-y-3">
              {[
                { label: 'Customer ID *',       value: customerId,    setter: setCustomerId,    placeholder: 'CUST-0001',         disabled: !isAdmin && !!customerId },
                { label: 'Policy ID *',         value: policyId,      setter: setPolicyId,      placeholder: 'POL-2026-0001',     disabled: !isAdmin && !!policyId },
                { label: 'Buyer ID *',          value: buyerId,       setter: setBuyerId,       placeholder: 'GB-1234567',        disabled: false },
                { label: 'Invoice Amount (£) *', value: invoiceAmount, setter: setInvoiceAmount, placeholder: '50000',            disabled: false },
                { label: 'Claimed Amount (£) *', value: claimedAmount, setter: setClaimedAmount, placeholder: '42500',            disabled: false },
              ].map((field) => (
                <div key={field.label}>
                  <label className="block text-xs text-slate-500 mb-1">{field.label}</label>
                  <input
                    type="text"
                    value={field.value}
                    onChange={(e) => !field.disabled && field.setter(e.target.value)}
                    placeholder={field.placeholder}
                    disabled={field.disabled}
                    className="w-full border border-gray-200 rounded-lg px-3 py-2 text-sm text-slate-900 focus:outline-none focus:ring-2 focus:ring-blue-500 disabled:bg-gray-50 disabled:text-slate-400"
                  />
                </div>
              ))}
              <div>
                <label className="block text-xs text-slate-500 mb-1">Reason *</label>
                <select
                  value={reason}
                  onChange={(e) => setReason(e.target.value)}
                  className="w-full border border-gray-200 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
                >
                  <option value="PROTRACTED_DEFAULT">Protracted Default</option>
                  <option value="INSOLVENCY">Insolvency</option>
                </select>
              </div>
              <Button fullWidth onClick={submitClaim} isLoading={isSubmitting} loadingText="Submitting...">
                Submit Claim
              </Button>
            </div>
          )}
        </Card>

        {/* View Claims */}
        <Card title="View Claims">
          <div className="space-y-3 mb-4">
            <div>
              <label className="block text-xs text-slate-500 mb-1">Customer ID</label>
              <input
                type="text"
                value={viewCustomerId}
                onChange={(e) => setViewCustomerId(e.target.value)}
                placeholder="CUST-0001"
                disabled={!isAdmin && !!viewCustomerId}
                className="w-full border border-gray-200 rounded-lg px-3 py-2 text-sm text-slate-900 focus:outline-none focus:ring-2 focus:ring-blue-500 disabled:bg-gray-50 disabled:text-slate-400"
              />
            </div>
            <div>
              <label className="block text-xs text-slate-500 mb-1">Policy ID</label>
              <input
                type="text"
                value={viewPolicyId}
                onChange={(e) => setViewPolicyId(e.target.value)}
                placeholder="POL-2026-0001"
                disabled={!isAdmin && !!viewPolicyId}
                className="w-full border border-gray-200 rounded-lg px-3 py-2 text-sm text-slate-900 focus:outline-none focus:ring-2 focus:ring-blue-500 disabled:bg-gray-50 disabled:text-slate-400"
              />
            </div>
            <Button fullWidth variant="secondary" onClick={viewClaims} isLoading={isLoadingClaims} loadingText="Loading...">
              View Claims
            </Button>
          </div>

          {claims.length > 0 && (
            <div className="space-y-2">
              {claims.map((claim: any) => (
                <div key={claim.claim_id} className="border border-gray-100 rounded-lg p-3">
                  <div className="flex justify-between items-start mb-1">
                    <span className="font-mono text-xs text-slate-600">{claim.claim_id}</span>
                    <Badge>{claim.status}</Badge>
                  </div>
                  <p className="text-sm text-slate-700">
                    Claimed: £{Number(claim.claimed_amount).toLocaleString('en-GB')}
                  </p>
                  <p className="text-xs text-slate-400">{claim.reason} • {claim.claim_date}</p>
                </div>
              ))}
            </div>
          )}

          {claims.length === 0 && viewCustomerId && viewPolicyId && !isLoadingClaims && (
            <p className="text-slate-400 text-sm text-center py-4">No claims found.</p>
          )}
        </Card>
      </div>
    </div>
  )
}
