'use client'

import { useState, useEffect } from 'react'
import { dashboardApi } from '@/lib/api'
import { DashboardMetrics, DashboardPolicy } from '@/lib/types'
import { Badge, Button, Card, ErrorMessage, LoadingSpinner, MetricCard } from '@/components/ui'

export default function DashboardPage() {
  const [metrics, setMetrics]   = useState<DashboardMetrics | null>(null)
  const [policies, setPolicies] = useState<DashboardPolicy[]>([])
  const [isLoading, setIsLoading] = useState(true)
  const [error, setError]       = useState<string | null>(null)
  const [filterTier, setFilterTier] = useState<string>('all')

  const fetchData = async () => {
    setIsLoading(true)
    setError(null)
    try {
      const [metricsData, policiesData] = await Promise.all([
        dashboardApi.getMetrics(),
        dashboardApi.getPolicies(),
      ])
      setMetrics(metricsData)
      setPolicies(policiesData.policies)
    } catch {
      setError('Failed to load dashboard data.')
    } finally {
      setIsLoading(false)
    }
  }

  useEffect(() => { fetchData() }, [])

  const filteredPolicies = filterTier === 'all'
    ? policies
    : policies.filter(p => p.risk_tier.toLowerCase() === filterTier.toLowerCase())

  if (isLoading) return <LoadingSpinner message="Loading dashboard..." fullPage />

  return (
    <div className="p-6">
      <div className="flex items-center justify-between mb-6">
        <div>
          <h1 className="text-2xl font-bold text-slate-800">📊 Dashboard</h1>
          <p className="text-slate-500 text-sm">All policies issued by TCI Shield</p>
        </div>
        <Button variant="outline" onClick={fetchData}>🔄 Refresh</Button>
      </div>

      {error && <ErrorMessage message={error} onDismiss={() => setError(null)} />}

      {metrics && (
        <>
          <div className="grid grid-cols-5 gap-4 mb-4">
            <MetricCard label="Total Policies"  value={metrics.total_policies} />
            <MetricCard label="Active"          value={metrics.active_policies} color="green" />
            <MetricCard label="Declined"        value={metrics.declined} color="red" />
            <MetricCard label="Expired"         value={metrics.expired} />
            <MetricCard label="Active Sessions" value={metrics.active_sessions} color="blue" />
          </div>
          <div className="mb-6">
            <MetricCard
              label="Total Premium Revenue"
              value={`£${metrics.total_premium.toLocaleString('en-GB', { minimumFractionDigits: 2 })}`}
              color="blue"
            />
          </div>
        </>
      )}

      <div className="flex gap-2 mb-4">
        {['all', 'Standard', 'Enhanced', 'High Risk', 'Declined'].map((tier) => (
          <button
            key={tier}
            onClick={() => setFilterTier(tier)}
            className={`px-3 py-1.5 rounded-lg text-sm font-medium transition-colors ${
              filterTier === tier
                ? 'bg-blue-600 text-white'
                : 'bg-white border border-gray-200 text-slate-600 hover:bg-gray-50'
            }`}
          >
            {tier === 'all' ? 'All' : tier}
          </button>
        ))}
      </div>

      <Card>
        <table className="w-full text-sm">
          <thead className="border-b border-gray-100">
            <tr>
              {['Business', 'Policy ID', 'Status', 'Risk Tier', 'Score', 'Annual Premium', 'Start Date', 'End Date'].map(h => (
                <th key={h} className="text-left px-4 py-3 text-slate-500 font-medium">{h}</th>
              ))}
            </tr>
          </thead>
          <tbody className="divide-y divide-gray-50">
            {filteredPolicies.length === 0 ? (
              <tr>
                <td colSpan={8} className="px-4 py-8 text-center text-slate-400">No policies found.</td>
              </tr>
            ) : (
              filteredPolicies.map((policy) => (
                <tr key={policy.policy_id} className="hover:bg-gray-50">
                  <td className="px-4 py-3">
                    <p className="font-medium text-slate-800">{policy.business_name}</p>
                    <p className="text-slate-400 text-xs">{policy.country}</p>
                  </td>
                  <td className="px-4 py-3 font-mono text-slate-600 text-xs">{policy.policy_id}</td>
                  <td className="px-4 py-3"><Badge>{policy.status}</Badge></td>
                  <td className="px-4 py-3"><Badge variant="tier" tier={policy.risk_tier}>{policy.risk_tier}</Badge></td>
                  <td className="px-4 py-3 text-slate-600">{policy.risk_score}</td>
                  <td className="px-4 py-3 text-slate-600">
                    £{Number(policy.annual_premium).toLocaleString('en-GB', { minimumFractionDigits: 2 })}
                  </td>
                  <td className="px-4 py-3 text-slate-500 text-xs">{policy.policy_start_date}</td>
                  <td className="px-4 py-3 text-slate-500 text-xs">{policy.policy_end_date}</td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </Card>
    </div>
  )
}
