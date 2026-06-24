'use client'

import { useState, useEffect } from 'react'
import { hitlApi } from '@/lib/api'
import { HITLApplication } from '@/lib/types'
import { Badge, Button, Card, ErrorMessage, LoadingSpinner } from '@/components/ui'

export default function HITLPage() {
  const [queue, setQueue]             = useState<HITLApplication[]>([])
  const [isLoading, setIsLoading]     = useState(true)
  const [selectedApp, setSelectedApp] = useState<HITLApplication | null>(null)
  const [reviewerId, setReviewerId]   = useState('')
  const [decision, setDecision]       = useState('APPROVED')
  const [justification, setJustification] = useState('')
  const [isSubmitting, setIsSubmitting]   = useState(false)
  const [error, setError]             = useState<string | null>(null)
  const [success, setSuccess]         = useState<string | null>(null)

  const fetchQueue = async () => {
    setIsLoading(true)
    try {
      const data = await hitlApi.getQueue()
      setQueue(data.queue)
    } catch {
      setError('Failed to load review queue.')
    } finally {
      setIsLoading(false)
    }
  }

  useEffect(() => { fetchQueue() }, [])

  const submitDecision = async () => {
    if (!selectedApp || !reviewerId || !justification) {
      setError('Please fill in all fields.')
      return
    }
    setIsSubmitting(true)
    setError(null)
    try {
      await hitlApi.recordDecision({
        application_id: selectedApp.application_id,
        reviewer_id: reviewerId,
        decision,
        justification,
        override_tier: null,
      })
      setSuccess(`Decision recorded: ${decision} for ${selectedApp.application_id}`)
      setSelectedApp(null)
      setJustification('')
      fetchQueue()
    } catch (err: any) {
      setError(err.message || 'Failed to record decision.')
    } finally {
      setIsSubmitting(false)
    }
  }

  if (isLoading) return <LoadingSpinner message="Loading review queue..." fullPage />

  return (
    <div className="p-6">
      <div className="flex items-center justify-between mb-6">
        <div>
          <h1 className="text-2xl font-bold text-slate-800">👤 Review Queue</h1>
          <p className="text-slate-500 text-sm">Human-in-the-loop underwriting review</p>
        </div>
        <Button variant="outline" onClick={fetchQueue}>🔄 Refresh</Button>
      </div>

      {error   && <div className="mb-4"><ErrorMessage message={error} onDismiss={() => setError(null)} /></div>}
      {success && <div className="mb-4"><ErrorMessage message={success} variant="success" onDismiss={() => setSuccess(null)} /></div>}

      <div className="grid grid-cols-2 gap-6">
        {/* Queue List */}
        <div>
          <h2 className="font-semibold text-slate-700 mb-3">Pending Review ({queue.length})</h2>
          {queue.length === 0 ? (
            <Card>
              <div className="text-center py-8">
                <div className="text-3xl mb-2">✅</div>
                <p className="text-slate-500 text-sm">No applications pending review.</p>
              </div>
            </Card>
          ) : (
            <div className="space-y-3">
              {queue.map((app) => (
                <div
                  key={app.application_id}
                  onClick={() => setSelectedApp(app)}
                  className={`bg-white rounded-xl p-4 border cursor-pointer transition-colors ${
                    selectedApp?.application_id === app.application_id
                      ? 'border-blue-400 shadow-md'
                      : 'border-gray-100 hover:border-gray-200'
                  }`}
                >
                  <div className="flex items-start justify-between mb-2">
                    <div>
                      <p className="font-semibold text-slate-800 text-sm">{app.business_name}</p>
                      <p className="font-mono text-xs text-slate-400">{app.application_id}</p>
                    </div>
                    <Badge variant="tier" tier={app.risk_tier}>{app.risk_tier}</Badge>
                  </div>
                  <p className="text-sm text-slate-600 mb-2">Score: <strong>{app.risk_score}</strong></p>
                  <div className="space-y-1">
                    {app.trigger_reasons.map((reason, i) => (
                      <p key={i} className="text-xs text-orange-600 bg-orange-50 px-2 py-0.5 rounded">
                        ⚠️ {reason}
                      </p>
                    ))}
                  </div>
                  <p className="text-xs text-slate-400 mt-2">{app.created_at}</p>
                </div>
              ))}
            </div>
          )}
        </div>

        {/* Review Panel */}
        <div>
          <h2 className="font-semibold text-slate-700 mb-3">Review Decision</h2>
          {!selectedApp ? (
            <Card>
              <p className="text-slate-400 text-sm text-center py-8">Select an application to review.</p>
            </Card>
          ) : (
            <Card>
              <div className="mb-4 pb-4 border-b border-gray-100">
                <p className="font-bold text-slate-800">{selectedApp.business_name}</p>
                <p className="text-sm text-slate-500 mb-2">{selectedApp.application_id}</p>
                <div className="flex gap-2">
                  <Badge variant="tier" tier={selectedApp.risk_tier}>{selectedApp.risk_tier}</Badge>
                  <Badge variant="neutral">Score: {selectedApp.risk_score}</Badge>
                </div>
              </div>

              <div className="mb-4">
                <p className="text-xs text-slate-500 mb-2">Trigger Reasons:</p>
                {selectedApp.trigger_reasons.map((reason, i) => (
                  <p key={i} className="text-xs text-orange-600 bg-orange-50 px-2 py-1 rounded mb-1">
                    ⚠️ {reason}
                  </p>
                ))}
              </div>

              <div className="space-y-3">
                <div>
                  <label className="block text-xs text-slate-500 mb-1">Reviewer ID *</label>
                  <input
                    type="text"
                    value={reviewerId}
                    onChange={(e) => setReviewerId(e.target.value)}
                    placeholder="Your reviewer ID"
                    className="w-full border border-gray-200 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
                  />
                </div>
                <div>
                  <label className="block text-xs text-slate-500 mb-1">Decision *</label>
                  <select
                    value={decision}
                    onChange={(e) => setDecision(e.target.value)}
                    className="w-full border border-gray-200 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
                  >
                    <option value="APPROVED">Approve</option>
                    <option value="OVERRIDDEN">Override AI Decision</option>
                    <option value="DECLINED">Decline</option>
                  </select>
                </div>
                <div>
                  <label className="block text-xs text-slate-500 mb-1">Justification *</label>
                  <textarea
                    value={justification}
                    onChange={(e) => setJustification(e.target.value)}
                    placeholder="Provide your reasoning..."
                    rows={4}
                    className="w-full border border-gray-200 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500 resize-none"
                  />
                </div>
                <div className="flex gap-2">
                  <Button
                    fullWidth
                    variant={decision === 'DECLINED' ? 'danger' : 'primary'}
                    onClick={submitDecision}
                    isLoading={isSubmitting}
                    loadingText="Submitting..."
                  >
                    Record {decision}
                  </Button>
                  <Button variant="outline" onClick={() => setSelectedApp(null)}>Cancel</Button>
                </div>
              </div>
            </Card>
          )}
        </div>
      </div>
    </div>
  )
}
