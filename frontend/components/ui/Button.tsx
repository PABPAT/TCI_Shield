// ============================================================
// Button — reusable button component with consistent styles
// Usage:
//   <Button onClick={fn}>Click me</Button>
//   <Button variant="danger" isLoading={true}>Delete</Button>
//   <Button variant="outline" size="sm">Cancel</Button>
// ============================================================

interface ButtonProps {
  children: React.ReactNode
  onClick?: () => void
  variant?: 'primary' | 'secondary' | 'danger' | 'outline' | 'ghost'
  size?: 'sm' | 'md' | 'lg'
  disabled?: boolean
  isLoading?: boolean
  loadingText?: string
  type?: 'button' | 'submit' | 'reset'
  className?: string
  fullWidth?: boolean
}

const variantStyles = {
  primary:   'bg-blue-600 hover:bg-blue-700 disabled:bg-blue-300 text-white',
  secondary: 'bg-slate-700 hover:bg-slate-800 disabled:bg-slate-400 text-white',
  danger:    'bg-red-600 hover:bg-red-700 disabled:bg-red-300 text-white',
  outline:   'border border-gray-200 hover:bg-gray-50 disabled:opacity-50 text-slate-600',
  ghost:     'hover:bg-gray-100 disabled:opacity-50 text-slate-600',
}

const sizeStyles = {
  sm: 'px-3 py-1.5 text-xs rounded-lg',
  md: 'px-4 py-2.5 text-sm rounded-lg',
  lg: 'px-6 py-3 text-base rounded-xl',
}

export default function Button({
  children,
  onClick,
  variant = 'primary',
  size = 'md',
  disabled = false,
  isLoading = false,
  loadingText,
  type = 'button',
  className = '',
  fullWidth = false,
}: ButtonProps) {
  return (
    <button
      type={type}
      onClick={onClick}
      disabled={disabled || isLoading}
      className={`
        font-medium transition-colors
        ${variantStyles[variant]}
        ${sizeStyles[size]}
        ${fullWidth ? 'w-full' : ''}
        ${className}
      `}
    >
      {isLoading ? (
        <span className="flex items-center justify-center gap-2">
          <span className="w-3.5 h-3.5 border-2 border-current border-t-transparent rounded-full animate-spin" />
          {loadingText || children}
        </span>
      ) : children}
    </button>
  )
}
