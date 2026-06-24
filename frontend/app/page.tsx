import Link from 'next/link'

const features = [
  {
    icon: '💬',
    title: 'Text Chat',
    description: 'Chat with Alex, your AI underwriter, to apply for trade credit insurance.',
    href: '/chat',
    cta: 'Start Application',
  },
  {
    icon: '📄',
    title: 'Policy Summary',
    description: 'View your latest issued policy with full coverage details.',
    href: '/policy',
    cta: 'View Policy',
  },
  {
    icon: '📊',
    title: 'Dashboard',
    description: 'Monitor all issued policies, risk tiers, and premium revenue.',
    href: '/dashboard',
    cta: 'View Dashboard',
  },
  {
    icon: '📋',
    title: 'Claims',
    description: 'Submit and track insurance claims against your active policies.',
    href: '/claims',
    cta: 'Manage Claims',
  },
]

const stats = [
  { label: 'Countries Covered', value: '238' },
  { label: 'Risk Dimensions', value: '6' },
  { label: 'Underwriting Time', value: '<1ms' },
  { label: 'Nova Models Used', value: '3' },
]

export default function HomePage() {
  return (
    <div className="min-h-screen bg-gray-50">
      {/* Hero */}
      <div className="bg-slate-900 text-white px-8 py-16">
        <div className="max-w-4xl">
          <div className="flex items-center gap-3 mb-4">
            <span className="text-4xl">🛡️</span>
            <h1 className="text-4xl font-bold">TCI Shield</h1>
          </div>
          <p className="text-xl text-slate-300 mb-2">
            AI-Powered Trade Credit Insurance Underwriting
          </p>
          <p className="text-slate-400 mb-8 max-w-2xl">
            Apply for trade credit insurance through natural conversation.
            Powered by Amazon Nova 2 Sonic, Nova Lite, and Nova Multimodal on AWS Bedrock.
          </p>
          <Link
            href="/chat"
            className="inline-flex items-center gap-2 bg-blue-600 hover:bg-blue-700 text-white px-6 py-3 rounded-lg font-medium transition-colors"
          >
            💬 Start Application
          </Link>
        </div>
      </div>

      {/* Stats */}
      <div className="bg-blue-600 text-white px-8 py-6">
        <div className="max-w-4xl grid grid-cols-4 gap-8">
          {stats.map((stat) => (
            <div key={stat.label} className="text-center">
              <div className="text-2xl font-bold">{stat.value}</div>
              <div className="text-blue-200 text-sm">{stat.label}</div>
            </div>
          ))}
        </div>
      </div>

      {/* Features */}
      <div className="px-8 py-12">
        <div className="max-w-4xl">
          <h2 className="text-2xl font-bold text-slate-800 mb-8">How It Works</h2>
          <div className="grid grid-cols-2 gap-6">
            {features.map((feature) => (
              <div
                key={feature.title}
                className="bg-white rounded-xl p-6 shadow-sm border border-gray-100"
              >
                <div className="text-3xl mb-3">{feature.icon}</div>
                <h3 className="font-bold text-slate-800 mb-2">{feature.title}</h3>
                <p className="text-slate-500 text-sm mb-4">{feature.description}</p>
                <Link
                  href={feature.href}
                  className="text-blue-600 hover:text-blue-700 text-sm font-medium"
                >
                  {feature.cta} →
                </Link>
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* Tech Stack */}
      <div className="px-8 py-8 bg-white border-t border-gray-100">
        <div className="max-w-4xl">
          <h3 className="text-sm font-semibold text-slate-500 uppercase tracking-wide mb-4">
            Built With
          </h3>
          <div className="flex flex-wrap gap-2">
            {[
              'Amazon Nova 2 Sonic',
              'Amazon Nova 2 Lite',
              'Amazon Nova Multimodal',
              'AWS Strands Agents',
              'AWS Bedrock',
              'DynamoDB',
              'FastAPI',
              'Next.js',
            ].map((tech) => (
              <span
                key={tech}
                className="px-3 py-1 bg-slate-100 text-slate-600 rounded-full text-sm"
              >
                {tech}
              </span>
            ))}
          </div>
        </div>
      </div>
    </div>
  )
}
