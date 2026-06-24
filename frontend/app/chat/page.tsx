'use client'

import { useState, useRef, useEffect } from 'react'
import { useSession } from 'next-auth/react'
import { chatApi } from '@/lib/api'
import { MessageResponse, PolicyOption, PolicyOptions } from '@/lib/types'
import { Badge, Button, Card, ErrorMessage, LoadingSpinner } from '@/components/ui'

interface Message {
  role: 'user' | 'assistant'
  content: string
}

export default function ChatPage() {
  const { data: session }             = useSession()
  const [messages, setMessages]       = useState<Message[]>([])
  const [input, setInput]             = useState('')
  const [sessionId, setSessionId]     = useState<string | null>(null)
  const [isLoading, setIsLoading]     = useState(false)
  const [isStarting, setIsStarting]   = useState(false)
  const [isEnding, setIsEnding]       = useState(false)
  const [policyOptions, setPolicyOptions] = useState<PolicyOptions | null>(null)
  const [policyIssued, setPolicyIssued]   = useState(false)
  const [policyDetails, setPolicyDetails] = useState<MessageResponse['policy_details']>(null)
  const [uploadFile, setUploadFile]   = useState<File | null>(null)
  const [isUploading, setIsUploading] = useState(false)
  const [error, setError]             = useState<string | null>(null)
  const [sessionEnded, setSessionEnded] = useState(false)
  const messagesEndRef = useRef<HTMLDivElement>(null)
  const fileInputRef   = useRef<HTMLInputElement>(null)

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages])

  const startConversation = async () => {
    setIsStarting(true)
    setError(null)
    setSessionEnded(false)
    try {
      const response = await chatApi.start(session?.user?.email || undefined)
      setSessionId(response.session_id)
      setMessages([{ role: 'assistant', content: response.message }])
      setPolicyOptions(null)
      setPolicyIssued(false)
      setPolicyDetails(null)
    } catch {
      setError('Failed to start conversation. Is the backend running?')
    } finally {
      setIsStarting(false)
    }
  }

  const sendMessage = async () => {
    if (!input.trim() || !sessionId || isLoading) return
    const userMessage = input.trim()
    setInput('')
    setMessages(prev => [...prev, { role: 'user', content: userMessage }])
    setIsLoading(true)
    setError(null)
    try {
      const response = await chatApi.message(sessionId, userMessage)
      setMessages(prev => [...prev, { role: 'assistant', content: response.message }])
      if (response.policy_options_ready && response.policy_options) setPolicyOptions(response.policy_options)
      if (response.policy_issued && response.policy_details) {
        setPolicyIssued(true)
        setPolicyDetails(response.policy_details)
      }
      if (response.error) setError(response.error)
    } catch {
      setError('Failed to send message. Please try again.')
    } finally {
      setIsLoading(false)
    }
  }

  const handleUpload = async () => {
    if (!uploadFile || !sessionId) return
    setIsUploading(true)
    setError(null)
    try {
      const response = await chatApi.upload(sessionId, uploadFile)
      if (response.success) {
        setMessages(prev => [...prev, {
          role: 'assistant',
          content: `✅ Financial document uploaded successfully. ${response.message}`
        }])
        setUploadFile(null)
        if (fileInputRef.current) fileInputRef.current.value = ''
      } else {
        setError(response.message)
      }
    } catch {
      setError('Failed to upload document.')
    } finally {
      setIsUploading(false)
    }
  }

  // New Conversation — clears chat state, starts fresh
  const handleNewConversation = async () => {
    if (sessionId) {
      try { await chatApi.reset(sessionId) } catch { /* ignore */ }
    }
    setSessionId(null)
    setMessages([])
    setPolicyOptions(null)
    setPolicyIssued(false)
    setPolicyDetails(null)
    setError(null)
    setSessionEnded(false)
    setInput('')
  }

  // End Session — saves to DynamoDB, shows confirmation, keeps history visible
  const handleEndSession = async () => {
    if (!sessionId) return
    setIsEnding(true)
    setError(null)
    try {
      await chatApi.reset(sessionId)
      setSessionId(null)
      setSessionEnded(true)
      setInput('')
    } catch {
      setError('Failed to end session. Please try again.')
    } finally {
      setIsEnding(false)
    }
  }

  const selectPolicyOption = async (optionKey: string) => {
    if (!sessionId) return
    setIsLoading(true)
    try {
      const response = await chatApi.message(sessionId, optionKey)
      setMessages(prev => [...prev, { role: 'assistant', content: response.message }])
      if (response.policy_issued && response.policy_details) {
        setPolicyIssued(true)
        setPolicyDetails(response.policy_details)
        setPolicyOptions(null)
      }
    } catch {
      setError('Failed to select policy option.')
    } finally {
      setIsLoading(false)
    }
  }

  return (
    <div className="flex flex-col h-screen bg-gray-50">
      {/* Header */}
      <div className="bg-white border-b border-gray-200 px-6 py-4 flex items-center justify-between">
        <div>
          <h1 className="text-xl font-bold text-slate-800">💬 Text Chat</h1>
          <p className="text-slate-500 text-sm">Chat with Alex, your AI underwriter</p>
        </div>
        {sessionId && (
          <div className="flex gap-2">
            <Button
              variant="danger"
              size="sm"
              onClick={handleEndSession}
              isLoading={isEnding}
              loadingText="Ending..."
            >
              End Session
            </Button>
            <Button variant="outline" size="sm" onClick={handleNewConversation}>
              New Conversation
            </Button>
          </div>
        )}
      </div>

      <div className="flex flex-1 overflow-hidden">
        {/* Chat Area */}
        <div className="flex-1 flex flex-col">
          {!sessionId && !sessionEnded ? (
            <div className="flex-1 flex items-center justify-center">
              <div className="text-center">
                <div className="text-5xl mb-4">🛡️</div>
                <h2 className="text-xl font-bold text-slate-800 mb-2">Apply for Trade Credit Insurance</h2>
                <p className="text-slate-500 mb-6 max-w-sm">
                  Chat with Alex, our AI underwriter, to get a policy in minutes.
                </p>
                <Button onClick={startConversation} isLoading={isStarting} loadingText="Starting...">
                  Start Application
                </Button>
                {error && <div className="mt-3"><ErrorMessage message={error} /></div>}
              </div>
            </div>
          ) : sessionEnded ? (
            /* Session ended confirmation */
            <div className="flex-1 flex flex-col">
              {/* Show conversation history */}
              <div className="flex-1 overflow-y-auto p-6 space-y-4">
                {messages.map((msg, i) => (
                  <div key={i} className={`flex ${msg.role === 'user' ? 'justify-end' : 'justify-start'}`}>
                    <div className={`max-w-2xl px-4 py-3 rounded-xl text-sm leading-relaxed ${
                      msg.role === 'user'
                        ? 'bg-blue-600 text-white'
                        : 'bg-white text-slate-700 border border-gray-100 shadow-sm'
                    }`}>
                      {msg.role === 'assistant' && (
                        <span className="font-semibold text-blue-600 block mb-1 text-xs">
                          Alex — TCI Shield Underwriter
                        </span>
                      )}
                      <p className="whitespace-pre-wrap">{msg.content}</p>
                    </div>
                  </div>
                ))}
              </div>
              {/* Confirmation banner */}
              <div className="p-6 border-t border-gray-100">
                <Card className="bg-green-50 border-green-200">
                  <h3 className="font-semibold text-green-800 mb-1">✅ Session Saved Successfully</h3>
                  <p className="text-green-700 text-sm mb-3">
                    Your conversation has been saved. Start a new application when ready.
                  </p>
                  <Button onClick={handleNewConversation}>Start New Application</Button>
                </Card>
              </div>
            </div>
          ) : (
            <>
              {/* Messages */}
              <div className="flex-1 overflow-y-auto p-6 space-y-4">
                {messages.map((msg, i) => (
                  <div key={i} className={`flex ${msg.role === 'user' ? 'justify-end' : 'justify-start'}`}>
                    <div className={`max-w-2xl px-4 py-3 rounded-xl text-sm leading-relaxed ${
                      msg.role === 'user'
                        ? 'bg-blue-600 text-white'
                        : 'bg-white text-slate-700 border border-gray-100 shadow-sm'
                    }`}>
                      {msg.role === 'assistant' && (
                        <span className="font-semibold text-blue-600 block mb-1 text-xs">
                          Alex — TCI Shield Underwriter
                        </span>
                      )}
                      <p className="whitespace-pre-wrap">{msg.content}</p>
                    </div>
                  </div>
                ))}
                {isLoading && (
                  <div className="flex justify-start">
                    <div className="bg-white border border-gray-100 shadow-sm px-4 py-3 rounded-xl">
                      <LoadingSpinner size="sm" message="Alex is typing..." />
                    </div>
                  </div>
                )}
                <div ref={messagesEndRef} />
              </div>

              {/* Policy Options */}
              {policyOptions && !policyIssued && (
                <div className="px-6 pb-4">
                  <h3 className="font-semibold text-slate-700 mb-3">Select Your Policy:</h3>
                  <div className="grid grid-cols-3 gap-3">
                    {(Object.entries(policyOptions) as [string, PolicyOption][]).map(([key, option]) => (
                      <Card key={key} className="hover:border-blue-400 cursor-pointer transition-colors p-4">
                        <h4 className="font-semibold text-slate-800 text-sm mb-2">{option.name}</h4>
                        <div className="space-y-1 text-xs text-slate-500 mb-3">
                          <p>Indemnity: <span className="font-medium text-slate-700">{option.indemnity_percentage}%</span></p>
                          <p>Waiting: <span className="font-medium text-slate-700">{option.waiting_period_days} days</span></p>
                          <p>Political Risk: <span className="font-medium">{option.political_risk ? '✅' : '❌'}</span></p>
                          <p>Premium: <span className="font-medium text-blue-600">£{option.annual_premium}</span></p>
                        </div>
                        <Button fullWidth size="sm" onClick={() => selectPolicyOption(key)}>Select</Button>
                      </Card>
                    ))}
                  </div>
                </div>
              )}

              {/* Policy Issued */}
              {policyIssued && policyDetails && (
                <div className="mx-6 mb-4">
                  <Card className="bg-green-50 border-green-200">
                    <h3 className="font-semibold text-green-800 mb-2">✅ Policy Issued Successfully!</h3>
                    <div className="grid grid-cols-3 gap-4 text-sm">
                      <div>
                        <span className="text-green-600 text-xs">Policy ID</span>
                        <p className="font-bold text-slate-800">{policyDetails.policy_id}</p>
                      </div>
                      <div>
                        <span className="text-green-600 text-xs">Risk Tier</span>
                        <Badge variant="tier" tier={policyDetails.risk_tier}>{policyDetails.risk_tier}</Badge>
                      </div>
                      <div>
                        <span className="text-green-600 text-xs">Risk Score</span>
                        <p className="font-bold text-slate-800">{policyDetails.risk_score} / 100</p>
                      </div>
                    </div>
                  </Card>
                </div>
              )}

              {error && (
                <div className="mx-6 mb-2">
                  <ErrorMessage message={error} onDismiss={() => setError(null)} />
                </div>
              )}

              {/* Input */}
              <div className="bg-white border-t border-gray-200 p-4">
                <div className="flex gap-2">
                  <input
                    type="text"
                    value={input}
                    onChange={(e) => setInput(e.target.value)}
                    onKeyDown={(e) => e.key === 'Enter' && !e.shiftKey && sendMessage()}
                    placeholder="Type your message..."
                    disabled={isLoading || policyIssued}
                    className="flex-1 border border-gray-200 rounded-lg px-4 py-2.5 text-sm text-slate-900 focus:outline-none focus:ring-2 focus:ring-blue-500 disabled:bg-gray-50"
                  />
                  <Button onClick={sendMessage} disabled={isLoading || !input.trim() || policyIssued}>
                    Send
                  </Button>
                </div>
              </div>
            </>
          )}
        </div>

        {/* Right Panel */}
        {sessionId && (
          <div className="w-72 bg-white border-l border-gray-200 p-4 flex flex-col gap-4">
            <Card title="📎 Financial Statement" className="p-4">
              <p className="text-slate-500 text-xs mb-3">Upload when Alex asks for financial figures</p>
              <input
                ref={fileInputRef}
                type="file"
                accept=".pdf,.docx,.xlsx,.csv,.txt"
                onChange={(e) => setUploadFile(e.target.files?.[0] || null)}
                className="w-full text-xs text-slate-500 file:mr-2 file:py-1.5 file:px-3 file:rounded-lg file:border-0 file:text-xs file:bg-blue-50 file:text-blue-600 hover:file:bg-blue-100"
              />
              {uploadFile && (
                <div className="mt-2">
                  <p className="text-xs text-slate-600 mb-2">📄 {uploadFile.name}</p>
                  <Button fullWidth size="sm" onClick={handleUpload} isLoading={isUploading} loadingText="Extracting...">
                    Extract Financial Data
                  </Button>
                </div>
              )}
            </Card>
            <div className="mt-auto">
              <div className="bg-slate-50 rounded-lg p-3">
                <p className="text-xs text-slate-500 mb-1">Session ID</p>
                <p className="text-xs font-mono text-slate-600 break-all">{sessionId}</p>
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  )
}
