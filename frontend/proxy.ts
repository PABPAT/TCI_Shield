import { auth } from '@/auth'
import { NextResponse } from 'next/server'

const adminOnlyRoutes = ['/dashboard', '/hitl']

export const proxy = auth((req) => {
  const isAuthPage = req.nextUrl.pathname.startsWith('/auth')
  const isApiAuth  = req.nextUrl.pathname.startsWith('/api/auth')

  if (isAuthPage || isApiAuth) return NextResponse.next()

  if (!req.auth) {
    const signInUrl = new URL('/auth/signin', req.url)
    signInUrl.searchParams.set('callbackUrl', req.nextUrl.pathname)
    return NextResponse.redirect(signInUrl)
  }

  const isAdminRoute = adminOnlyRoutes.some(route =>
    req.nextUrl.pathname.startsWith(route)
  )

  if (isAdminRoute && req.auth.user?.role !== 'admin') {
    return NextResponse.redirect(new URL('/policy', req.url))
  }

  return NextResponse.next()
})

export const config = {
  matcher: [
    '/((?!_next/static|_next/image|favicon.ico).*)',
  ],
}