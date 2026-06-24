// ============================================================
// Card — reusable white rounded container
// Usage:
//   <Card>content</Card>
//   <Card title="Business Details" className="col-span-2">content</Card>
// ============================================================

interface CardProps {
  children: React.ReactNode
  title?: string
  className?: string
}

export default function Card({ children, title, className = '' }: CardProps) {
  return (
    <div className={`bg-white rounded-xl shadow-sm border border-gray-100 p-6 ${className}`}>
      {title && (
        <h2 className="font-semibold text-slate-700 mb-4">{title}</h2>
      )}
      {children}
    </div>
  )
}
