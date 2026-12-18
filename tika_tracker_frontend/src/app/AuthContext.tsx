import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from 'react'
import { ApiError, getToken, PANELS, signOut as dropSession, signOutAll as dropAll, whoAmI, type Panel } from '../api/client'
import type { MeAccount } from '../api/types'

/** Who is signed in to each panel (SRS 3.13). `undefined` = still checking, `null` = signed out. */
type AuthState = {
  account: (panel: Panel) => MeAccount | null | undefined
  refresh: (panel: Panel) => Promise<void>
  signOut: (panel: Panel) => void
  signOutAll: () => void
  signedInCount: number
}

const AuthContext = createContext<AuthState | null>(null)

export function useAuth(): AuthState {
  const ctx = useContext(AuthContext)
  if (!ctx) throw new Error('useAuth must be used inside <AuthProvider>')
  return ctx
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const [accounts, setAccounts] = useState<Partial<Record<Panel, MeAccount | null>>>({})

  const refresh = useCallback(async (panel: Panel) => {
    if (!getToken(panel)) { setAccounts(a => ({ ...a, [panel]: null })); return }
    const token = getToken(panel)
    try {
      const me = await whoAmI(panel)
      if (getToken(panel) !== token) return   // signed out or in again meanwhile: that refresh wins
      setAccounts(a => ({ ...a, [panel]: me }))
    } catch (e) {
      // Signed out only when the API says the session is gone; a network error keeps the session for a retry.
      if (e instanceof ApiError && e.status === 401) setAccounts(a => ({ ...a, [panel]: null }))
    }
  }, [])

  useEffect(() => {
    PANELS.forEach(p => { void refresh(p) })
    // Any sign-in or sign-out (this tab or a 401 from the API) updates that panel; other tabs too via storage.
    const onSession = (e: Event) => { void refresh((e as CustomEvent<Panel>).detail) }
    const onStorage = (e: StorageEvent) => { const p = e.key?.replace('tika-token-', '') as Panel; if (PANELS.includes(p)) void refresh(p) }
    window.addEventListener('tika:session', onSession)
    window.addEventListener('storage', onStorage)
    return () => { window.removeEventListener('tika:session', onSession); window.removeEventListener('storage', onStorage) }
  }, [refresh])

  const value: AuthState = {
    account: p => accounts[p],
    refresh,
    signOut: dropSession,
    signOutAll: dropAll,
    signedInCount: PANELS.filter(p => accounts[p]).length,
  }
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}
