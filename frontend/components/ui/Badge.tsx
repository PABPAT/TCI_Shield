// ============================================================
// Badge — reusable status and tier badge component
// Usage:
//   <Badge variant="success">Active</Badge>
//   <Badge variant="tier" tier="Enhanced">Enhanced</Badge>
// ============================================================

interface BadgeProps {
  children: React.ReactNode
  variant?: 'success' | 'danger' | 'warning' | 'info' | 'neutral' | 'tier'
  tier?: string
}

const variantStyles: Record<string, string> = {
  success: 'bg-green-100 text-green-700',
  danger:  'bg-red-100 text-red-700',
  warning: 'bg-orange-100 text-orange-700',
  info:    'bg-blue-100 text-blue-700',
  neutral: 'bg-gray-100 text-gray-600',
}

const tierStyles: Record<string, string> = {
  'Standard':  'bg-green-100 text-green-700',
  'Enhanced':  'bg-blue-100 text-blue-700',
  'High Risk': 'bg-orange-100 text-orange-700',
  'Declined':  'bg-red-100 text-red-700',
}

const statusStyles: Record<string, string> = {
  'inforce':  'bg-green-100 text-green-700',
  'expired':  'bg-gray-100 text-gray-600',
  'canceled': 'bg-red-100 text-red-700',
  'declined': 'bg-red-100 text-red-700',
  'pending':  'bg-yellow-100 text-yellow-700',
  'approved': 'bg-green-100 text-green-700',
  'rejected': 'bg-red-100 text-red-700',
  'paid':     'bg-blue-100 text-blue-700',
}

export default function Badge({ children, variant = 'neutral', tier }: BadgeProps) {
  let className = 'px-2 py-0.5 rounded-full text-xs font-medium '

  if (variant === 'tier' && tier) {
    className += tierStyles[tier] || variantStyles.neutral
  } else if (typeof children === 'string' && statusStyles[children.toLowerCase()]) {
    className += statusStyles[children.toLowerCase()]
  } else {
    className += variantStyles[variant] || variantStyles.neutral
  }

  return <span className={className}>{children}</span>
}
