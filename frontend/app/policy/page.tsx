'use client'

import { useState, useEffect } from 'react'
import { useSession } from 'next-auth/react'
import { policyApi } from '@/lib/api'
import { Customer, Policy } from '@/lib/types'
import { Badge, Button, Card, ErrorMessage, LoadingSpinner } from '@/components/ui'

export default function PolicyPage() {
  const { data: session }           = useSession()
  const [customer, setCustomer]     = useState<Customer | null>(null)
  const [policy, setPolicy]         = useState<Policy | null>(null)
  const [isLoading, setIsLoading]   = useState(true)
  const [error, setError]           = useState<string | null>(null)
  const [noPolicy, setNoPolicy]     = useState(false)

  const isAdmin = session?.user?.role === 'admin'

  const fetchPolicy = async () => {
    setIsLoading(true)
    setError(null)
    setNoPolicy(false)
    try {
      const email = session?.user?.email

      // Admin sees latest policy overall
      // User sees only their own policy by email
      const data = isAdmin
        ? await policyApi.getLatest()
        : email
          ? await policyApi.getByEmail(email)
          : null

      if (!data || !data.customer) {
        setNoPolicy(true)
        setCustomer(null)
        setPolicy(null)
      } else {
        setCustomer(data.customer)
        setPolicy(data.policy)
      }
    } catch {
      setError('Failed to load policy data.')
    } finally {
      setIsLoading(false)
    }
  }

  useEffect(() => {
    if (session) fetchPolicy()
  }, [session])

  if (isLoading) return <LoadingSpinner message="Loading policy..." fullPage />

  return (
    <div className="p-6">
      <div className="flex items-center justify-between mb-6">
        <div>
          <h1 className="text-2xl font-bold text-slate-800">📄 Policy Summary</h1>
          <p className="text-slate-500 text-sm">
            {isAdmin ? 'Latest issued policy' : 'Your policy details'}
          </p>
        </div>
        <Button variant="outline" onClick={fetchPolicy}>🔄 Refresh</Button>
      </div>

      {error && <div className="mb-4"><ErrorMessage message={error} onDismiss={() => setError(null)} /></div>}

      {noPolicy || !customer ? (
        <Card>
          <div className="text-center py-8">
            <div className="text-4xl mb-3">📄</div>
            <p className="text-slate-500">
              {isAdmin
                ? 'No policies found. Complete an application first.'
                : 'No policy found for your account. Complete an application in Text Chat.'}
            </p>
          </div>
        </Card>
      ) : (
        <div className="space-y-4">
          <Card title="Business Details">
            <div className="grid grid-cols-3 gap-4">
              {[
                { label: 'Business Name',   value: customer.business_name },
                { label: 'Industry',        value: customer.industry },
                { label: 'Country',         value: customer.country },
                { label: 'Trade Type',      value: customer.trade_type },
                { label: 'Annual Turnover', value: `£${Number(customer.annual_turnover).toLocaleString('en-GB')}` },
                { label: 'Customer ID',     value: customer.customer_id },
              ].map((item) => (
                <div key={item.label}>
                  <p className="text-slate-400 text-xs mb-0.5">{item.label}</p>
                  <p className="font-medium text-slate-700">{item.value || '—'}</p>
                </div>
              ))}
            </div>
          </Card>

          {policy ? (
            <Card title="Policy Details">
              <div className="grid grid-cols-3 gap-4">
                <div>
                  <p className="text-slate-400 text-xs mb-0.5">Policy ID</p>
                  <p className="font-bold text-slate-800 font-mono">{policy.policy_id}</p>
                </div>
                <div>
                  <p className="text-slate-400 text-xs mb-0.5">Status</p>
                  <Badge>{policy.status}</Badge>
                </div>
                <div>
                  <p className="text-slate-400 text-xs mb-0.5">Risk Tier</p>
                  <Badge variant="tier" tier={policy.risk_tier}>{policy.risk_tier}</Badge>
                </div>
                <div>
                  <p className="text-slate-400 text-xs mb-0.5">Risk Score</p>
                  <p className="font-medium text-slate-700">{policy.risk_score} / 100</p>
                </div>
                <div>
                  <p className="text-slate-400 text-xs mb-0.5">Premium Rate</p>
                  <p className="font-medium text-slate-700">{policy.premium_rate}%</p>
                </div>
                <div>
                  <p className="text-slate-400 text-xs mb-0.5">Annual Premium</p>
                  <p className="font-bold text-blue-600">
                    £{Number(policy.annual_premium).toLocaleString('en-GB', { minimumFractionDigits: 2 })}
                  </p>
                </div>
                <div>
                  <p className="text-slate-400 text-xs mb-0.5">Start Date</p>
                  <p className="font-medium text-slate-700">{policy.policy_start_date}</p>
                </div>
                <div>
                  <p className="text-slate-400 text-xs mb-0.5">End Date</p>
                  <p className="font-medium text-slate-700">{policy.policy_end_date}</p>
                </div>
                <div>
                  <p className="text-slate-400 text-xs mb-0.5">Term</p>
                  <p className="font-medium text-slate-700">{policy.term_classification}</p>
                </div>
              </div>

              {policy.covered_buyers && policy.covered_buyers.length > 0 && (
                <div className="mt-4 pt-4 border-t border-gray-100">
                  <p className="text-slate-400 text-xs mb-2">Covered Buyers</p>
                  <div className="flex flex-wrap gap-2">
                    {policy.covered_buyers.map((buyer, i) => (
                      <span key={i} className="px-3 py-1 bg-slate-100 text-slate-600 rounded-full text-sm">
                        {buyer}
                      </span>
                    ))}
                  </div>
                </div>
              )}

              {policy.claims && policy.claims.length > 0 && (
                <div className="mt-4 pt-4 border-t border-gray-100">
                  <p className="text-slate-400 text-xs mb-2">Claims ({policy.claims.length})</p>
                  <div className="space-y-2">
                    {policy.claims.map((claim) => (
                      <div key={claim.claim_id} className="flex items-center justify-between bg-gray-50 rounded-lg px-3 py-2">
                        <span className="text-sm font-mono text-slate-600">{claim.claim_id}</span>
                        <span className="text-sm text-slate-500">
                          £{Number(claim.claimed_amount).toLocaleString('en-GB')}
                        </span>
                        <Badge>{claim.status}</Badge>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </Card>
          ) : (
            <Card>
              <p className="text-slate-400 text-center py-4">No policy issued yet for this account.</p>
            </Card>
          )}
        </div>
      )}
    </div>
  )
}
