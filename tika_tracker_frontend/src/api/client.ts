/** The only way the app talks to the backend (SRS 6.2). No secrets here: the API holds every key. */
import type { Role, TokenOut } from './types'

export const API_URL = (import.meta.env.VITE_API_URL as string | undefined)?.replace(/\/$/, '') ?? 'http://localhost:8000'
const DEMO_AUTOLOGIN = (import.meta.env.VITE_DEMO_AUTOLOGIN ?? 'true') === 'true'

/** A signed-in session. Besides one per role, the demo keeps a few extra ones side by side: the second clinic (the
 *  one that pays in UC-6) and each admin role, so the presenter can switch without signing out. */
export type Session = Role | 'clinic2' | 'admin_verify' | 'admin_finance' | 'admin_content'

/** Synthetic demo accounts from the backend seed (seed/seed.py). Demo mode only. */
const DEMO_PHONES: Record<Session, string> = {
  family: '01700000001', clinic: '01700000100', agency: '01700000200', admin: '01700000300',
  clinic2: '01700000110', admin_verify: '01700000301', admin_finance: '01700000302', admin_content: '01700000303',
}

export class ApiError extends Error {
  constructor(public status: number, message: string) { super(message) }
}

const tokenKey = (session: Session) => `tika-token-${session}`
export const getToken = (role: Session) => { try { return localStorage.getItem(tokenKey(role)) } catch { return null } }
export const setToken = (role: Session, token: string | null) => {
  try { if (token) localStorage.setItem(tokenKey(role), token); else localStorage.removeItem(tokenKey(role)) } catch { /* storage unavailable */ }
}

async function send(path: string, init: RequestInit & { role?: Session } = {}): Promise<Response> {
  const { role, headers, ...rest } = init
  const token = role ? getToken(role) : null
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
    const body = await res.json().catch(() => ({}))
    // FastAPI sends a string, or for 422 a list of field errors: show the first one in plain words.
    const first = Array.isArray(body.detail) ? body.detail[0]?.msg : undefined
    const detail = typeof body.detail === 'string' ? body.detail : typeof first === 'string' ? first.replace(/^Value error, /, '') : 'Request failed'
    throw new ApiError(res.status, detail)
  }
  return res
}

async function request<T>(path: string, init: RequestInit & { role?: Session } = {}): Promise<T> {
  return (await send(path, init)).json() as Promise<T>
}

/** Sign in with the demo OTP (FR-REG-02 is simulated in the demo). */
export async function signIn(phone: string, code: string, session?: Session): Promise<TokenOut> {
  const t = await request<TokenOut>('/auth/verify', { method: 'POST', body: JSON.stringify({ phone, code }) })
  setToken(session ?? t.role, t.token)
  return t
}

export async function requestOtp(phone: string): Promise<{ sent: boolean; demo_code: string | null }> {
  return request('/auth/otp', { method: 'POST', body: JSON.stringify({ phone }) })
}

const signingIn = new Map<Session, Promise<void>>()
/** One sign-in per role at a time: screens that load together share it. */
function demoSignIn(role: Session): Promise<void> {
  let p = signingIn.get(role)
  if (!p) { p = doDemoSignIn(role).finally(() => signingIn.delete(role)); signingIn.set(role, p) }
  return p
}

async function doDemoSignIn(role: Session): Promise<void> {
  const phone = DEMO_PHONES[role]
  const otp = await requestOtp(phone).catch(e => { if (e instanceof ApiError && e.status === 429) return { demo_code: '123456' }; throw e })
  await signIn(phone, otp.demo_code ?? '123456', role)
}

/** GET/POST as a role. With demo auto-login on, a missing or expired session signs in again once. */
async function withSession(role: Session, path: string, init: RequestInit): Promise<Response> {
  if (!getToken(role) && DEMO_AUTOLOGIN) await demoSignIn(role)
  try {
    return await send(path, { ...init, role })
  } catch (e) {
    if (e instanceof ApiError && e.status === 401 && DEMO_AUTOLOGIN) {
      setToken(role, null)
      await demoSignIn(role)
      return send(path, { ...init, role })
    }
    throw e
  }
}

export async function api<T>(role: Session, path: string, init: RequestInit = {}): Promise<T> {
  return (await withSession(role, path, init)).json() as Promise<T>
}

/** A file behind the API (licence document, payment slip), as a blob for an object URL. */
export async function apiBlob(role: Session, path: string): Promise<Blob> {
  return (await withSession(role, path, {})).blob()
}
