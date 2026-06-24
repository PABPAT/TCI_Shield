'use client'

import Link from 'next/link'
import { usePathname } from 'next/navigation'
import { useSession, signOut } from 'next-auth/react'

const adminNavigation = [
  { name: 'Home',           href: '/',         icon: '🏠' },
  { name: 'Text Chat',      href: '/chat',      icon: '💬' },
  { name: 'Policy Summary', href: '/policy',    icon: '📄' },
  { name: 'Dashboard',      href: '/dashboard', icon: '📊' },
  { name: 'Claims',         href: '/claims',    icon: '📋' },
  { name: 'Review Queue',   href: '/hitl',      icon: '👤' },
]

const userNavigation = [
  { name: 'Home',      href: '/',       icon: '🏠' },
  { name: 'Text Chat', href: '/chat',   icon: '💬' },
  { name: 'My Policy', href: '/policy', icon: '📄' },
  { name: 'My Claims', href: '/claims', icon: '📋' },
]

export default function Sidebar() {
  const pathname          = usePathname()
  const { data: session } = useSession()
  const isAdmin           = session?.user?.role === 'admin'
  const navigation        = isAdmin ? adminNavigation : userNavigation

  return (
    <div className="w-64 bg-slate-900 text-white flex flex-col">
      <div className="p-6 border-b border-slate-700">
        <div className="flex items-center gap-3">
          <span className="text-2xl">🛡️</span>
          <div>
            <h1 className="font-bold text-lg">TCI Shield</h1>
            <p className="text-slate-400 text-xs">AI Underwriting</p>
          </div>
        </div>
      </div>

      <nav className="flex-1 p-4">
        <ul className="space-y-1">
          {navigation.map((item) => {
            const isActive = pathname === item.href
            return (
              <li key={item.name}>
                <Link
                  href={item.href}
                  className={`flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm font-medium transition-colors ${
                    isActive
                      ? 'bg-blue-600 text-white'
                      : 'text-slate-300 hover:bg-slate-800 hover:text-white'
                  }`}
                >
                  <span className="text-base">{item.icon}</span>
                  {item.name}
                </Link>
              </li>
            )
          })}
        </ul>
      </nav>

      {session?.user && (
        <div className="p-4 border-t border-slate-700">
          <div className="flex items-center gap-3 mb-3">
            {session.user.image && (
              <img src={session.user.image} alt="avatar" className="w-8 h-8 rounded-full" />
            )}
            <div className="flex-1 min-w-0">
              <p className="text-sm font-medium text-white truncate">{session.user.name}</p>
              <p className="text-xs text-slate-400">{isAdmin ? '👑 Admin' : '👤 User'}</p>
            </div>
          </div>
          <button
            onClick={() => signOut({ callbackUrl: '/auth/signin' })}
            className="w-full text-left text-slate-400 hover:text-white text-xs py-1 transition-colors"
          >
            Sign out →
          </button>
        </div>
      )}

      <div className="px-4 pb-4">
        <p className="text-slate-600 text-xs text-center">Powered by Amazon Nova</p>
      </div>
    </div>
  )
}
