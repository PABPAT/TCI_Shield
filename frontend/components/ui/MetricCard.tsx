// ============================================================
// MetricCard — reusable metric display card
// Usage:
//   <MetricCard label="Total Policies" value={42} />
//   <MetricCard label="Revenue" value="£12,500" color="blue" />
// ============================================================

interface MetricCardProps {
  label: string
  value: string | number
  color?: 'default' | 'blue' | 'green' | 'red' | 'orange'
  icon?: string
  subtitle?: string
}

const colorStyles = {
  default: 'bg-white border-gray-100',
  blue:    'bg-blue-600 border-blue-600 text-white',
  green:   'bg-green-600 border-green-600 text-white',
  red:     'bg-red-600 border-red-600 text-white',
  orange:  'bg-orange-500 border-orange-500 text-white',
}

const labelColorStyles = {
  default: 'text-slate-500',
  blue:    'text-blue-200',
  green:   'text-green-200',
  red:     'text-red-200',
  orange:  'text-orange-200',
}

const valueColorStyles = {
  default: 'text-slate-800',
  blue:    'text-white',
  green:   'text-white',
  red:     'text-white',
  orange:  'text-white',
}

export default function MetricCard({
  label,
  value,
  color = 'default',
  icon,
  subtitle,
}: MetricCardProps) {
  return (
    <div className={`rounded-xl p-4 shadow-sm border ${colorStyles[color]}`}>
      {icon && <div className="text-2xl mb-2">{icon}</div>}
      <p className={`text-xs mb-1 ${labelColorStyles[color]}`}>{label}</p>
      <p className={`text-2xl font-bold ${valueColorStyles[color]}`}>{value}</p>
      {subtitle && (
        <p className={`text-xs mt-1 ${labelColorStyles[color]}`}>{subtitle}</p>
      )}
    </div>
  )
}
