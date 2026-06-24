// ============================================================
// LoadingSpinner — reusable loading state component
// Usage:
//   <LoadingSpinner />
//   <LoadingSpinner message="Loading policies..." />
//   <LoadingSpinner size="sm" />
// ============================================================

interface LoadingSpinnerProps {
  message?: string
  size?: 'sm' | 'md' | 'lg'
  fullPage?: boolean
}

export default function LoadingSpinner({
  message = 'Loading...',
  size = 'md',
  fullPage = false,
}: LoadingSpinnerProps) {
  const sizeStyles = {
    sm: 'w-4 h-4 border-2',
    md: 'w-8 h-8 border-2',
    lg: 'w-12 h-12 border-4',
  }

  const spinner = (
    <div className="flex flex-col items-center gap-3">
      <div
        className={`${sizeStyles[size]} border-blue-600 border-t-transparent rounded-full animate-spin`}
      />
      {message && (
        <p className="text-slate-500 text-sm">{message}</p>
      )}
    </div>
  )

  if (fullPage) {
    return (
      <div className="flex items-center justify-center h-full min-h-64">
        {spinner}
      </div>
    )
  }

  return spinner
}
