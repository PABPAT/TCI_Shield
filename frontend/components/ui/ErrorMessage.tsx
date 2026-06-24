// ============================================================
// ErrorMessage — reusable error and success message component
// Usage:
//   <ErrorMessage message="Something went wrong" />
//   <ErrorMessage message="Saved!" variant="success" />
//   <ErrorMessage message="Warning" variant="warning" />
// ============================================================

interface ErrorMessageProps {
  message: string
  variant?: 'error' | 'success' | 'warning' | 'info'
  onDismiss?: () => void
}

const styles = {
  error:   { container: 'bg-red-50 border-red-200',     text: 'text-red-600',    icon: '❌' },
  success: { container: 'bg-green-50 border-green-200', text: 'text-green-600',  icon: '✅' },
  warning: { container: 'bg-orange-50 border-orange-200', text: 'text-orange-600', icon: '⚠️' },
  info:    { container: 'bg-blue-50 border-blue-200',   text: 'text-blue-600',   icon: 'ℹ️' },
}

export default function ErrorMessage({
  message,
  variant = 'error',
  onDismiss,
}: ErrorMessageProps) {
  const style = styles[variant]

  return (
    <div className={`border rounded-lg px-4 py-3 flex items-start justify-between gap-3 ${style.container}`}>
      <div className="flex items-start gap-2">
        <span className="text-sm">{style.icon}</span>
        <p className={`text-sm ${style.text}`}>{message}</p>
      </div>
      {onDismiss && (
        <button
          onClick={onDismiss}
          className={`text-sm ${style.text} hover:opacity-70 shrink-0`}
        >
          ✕
        </button>
      )}
    </div>
  )
}
