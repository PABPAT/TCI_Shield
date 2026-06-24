// ============================================================
// Auth helpers for TCI Shield
// ============================================================

export function getAdminEmails(): string[] {
  return process.env.ADMIN_EMAILS?.split(',').map(e => e.trim()) || []
}

export function isAdminEmail(email: string): boolean {
  return getAdminEmails().includes(email)
}
