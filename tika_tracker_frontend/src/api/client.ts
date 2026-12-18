/** The only way the app talks to the backend (SRS 6.2). No secrets here: the API holds every key.
 *  Sign-in (SRS 3.13): each of the five panels keeps its own session, so several real accounts can be signed in
 *  side by side (for example Rina in the Family panel and Mugda Ward 7 in the Clinic panel). */
import type { DemoAccounts, MeAccount, Role, TokenOut } from './types'

export const API_URL = (import.meta.env.VITE_API_URL as string | undefined)?.replace(/\/$/, '') ?? 'http://localhost:8000'

/** A panel = a signed-in session. Each panel accepts only accounts of the same role (FR-ACC-04). */
export type Panel = Role
export type Session = Panel
export const PANELS: Panel[] = ['family', 'clinic', 'employer', 'agency', 'admin']

export class ApiError extends Error {
  constructor(public status: number, message: string) { super(message) }
}

const tokenKey = (panel: Panel) => `tika-token-${panel}`
export const getToken = (panel: Panel) => { try { return localStorage.getItem(tokenKey(panel)) } catch { return null } }
export const setToken = (panel: Panel, token: string | null) => {
  try { if (token) localStorage.setItem(tokenKey(panel), token); else localStorage.removeItem(tokenKey(panel)) } catch { /* storage unavailable */ }
  window.dispatchEvent(new CustomEvent('tika:session', { detail: panel }))
}

async function send(path: string, init: RequestInit & { panel?: Panel } = {}): Promise<Response> {
  const { panel, headers, ...rest } = init
  const token = panel ? getToken(panel) : null
  let res: Response
  try {
    res = await fetch(`${API_URL}${path}`, {
      ...rest,
      // FormData (file uploads) sets its own multipart Content-Type with the boundary.
      headers: { ...(rest.body instanceof FormData ? {} : { 'Content-Type': 'application/json' }), ...(token ? { Authorization: `Bearer ${token}` } : {}), ...headers },
      signal: rest.signal ?? AbortSignal.timeout(15000),
    })
  } catch {
    throw new ApiError(0, 'Cannot reach the Tika Tracker server')
  }
  if (!res.ok) {
    // An expired or revoked session: this panel signs out and shows its sign-in page again.
    if (res.status === 401 && panel && token && getToken(panel) === token) setToken(panel, null)   // never drop a newer token
    const body = await res.json().catch(() => ({}))
    // FastAPI sends a string, or for 422 a list of field errors: show the first one in plain words.
    const first = Array.isArray(body.detail) ? body.detail[0]?.msg : undefined
    const detail = typeof body.detail === 'string' ? body.detail : typeof first === 'string' ? first.replace(/^Value error, /, '') : 'Request failed'
    throw new ApiError(res.status, detail)
  }
  return res
}

/** GET/POST as the account signed in to a panel. */
export async function api<T>(panel: Panel, path: string, init: RequestInit = {}): Promise<T> {
  const res = await send(path, { ...init, panel })
  return (res.status === 204 ? undefined : res.json()) as Promise<T>   // DELETE answers 204 with no body
}

/** A file behind the API (licence document, payment slip), as a blob for an object URL. */
export async function apiBlob(panel: Panel, path: string): Promise<Blob> {
  return (await send(path, { panel })).blob()
}

// ---------- accounts (FR-ACC-01..07) ----------

export async function signIn(panel: Panel, phone: string, password: string): Promise<void> {
  const t = await (await send('/auth/login', { method: 'POST', body: JSON.stringify({ phone, password, panel }) })).json() as TokenOut
  setToken(panel, t.token)
}

export async function createAccount(panel: Exclude<Panel, 'admin'>, phone: string, password: string, displayName: string): Promise<void> {
  const t = await (await send('/auth/register', { method: 'POST', body: JSON.stringify({ phone, password, display_name: displayName, role: panel }) })).json() as TokenOut
  setToken(panel, t.token)
}

export async function changePassword(panel: Panel, current: string, next: string): Promise<void> {
  const t = await api<TokenOut>(panel, '/auth/password', { method: 'POST', body: JSON.stringify({ current_password: current, new_password: next }) })
  setToken(panel, t.token)
}

export const signOut = (panel: Panel) => setToken(panel, null)
export const signOutAll = () => PANELS.forEach(p => { if (getToken(p)) setToken(p, null) })

export const whoAmI = (panel: Panel) => api<MeAccount>(panel, '/auth/me')

/** Demo mode only (FR-ACC-06): seeded synthetic accounts for a panel. 404 when the API is not in demo mode. */
export async function demoAccounts(panel: Panel): Promise<DemoAccounts | null> {
  try { return await (await send(`/auth/demo-accounts?panel=${panel}`)).json() as DemoAccounts } catch { return null }
}

/** FR-REG-02: verify the signed-in family account's own phone (needed before taking over a record). */
export async function requestOtp(): Promise<{ sent: boolean; demo_code: string | null }> {
  return api('family', '/auth/otp', { method: 'POST' })
}
export async function verifyPhone(code: string): Promise<{ phone_verified: boolean }> {
  return api('family', '/auth/verify', { method: 'POST', body: JSON.stringify({ code }) })
}
