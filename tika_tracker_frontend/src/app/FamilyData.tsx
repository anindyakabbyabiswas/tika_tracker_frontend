import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from 'react'
import { api } from '../api/client'
import { memberToPerson, profileToPerson } from '../api/adapters'
import type { FamilyOut, ProfileOut } from '../api/types'
import { household, type Person } from '../data/mock'
import { useApp } from './AppContext'
import { useAuth } from './AuthContext'

/** The signed-in family's household, loaded once and shared by Home, Family, Scan and Profile.
 *  If the API cannot be reached, screens fall back to the Round 1 sample data and say so (`live` = false). */
type FamilyState = {
  loading: boolean
  live: boolean
  raw: FamilyOut | null
  people: Person[]
  meId: string
  today: string
  reload: () => void
}

const FamilyContext = createContext<FamilyState | null>(null)

export function useFamily(): FamilyState {
  const ctx = useContext(FamilyContext)
  if (!ctx) throw new Error('useFamily must be used inside <FamilyProvider>')
  return ctx
}

export function FamilyProvider({ children }: { children: ReactNode }) {
  const { d, lang, setSelected, setScanFor, setConfirmed } = useApp()
  const [raw, setRaw] = useState<FamilyOut | null>(null)
  const [loading, setLoading] = useState(true)
  const [failed, setFailed] = useState(false)
  const [tick, setTick] = useState(0)
  // Load only for a signed-in family account that has its own record; a new account or another user starts empty.
  const me = useAuth().account('family')
  const owner = me?.tika_id ?? null

  // A different account (or none) must never see the previous account's picked person or confirmed doses.
  useEffect(() => { setSelected(household[3]); setScanFor(household[3]); setConfirmed(() => []) }, [owner, setSelected, setScanFor, setConfirmed])

  useEffect(() => {
    let cancelled = false
    setRaw(null)
    if (!owner) { setLoading(false); setFailed(false); return }
    setLoading(true)
    api<FamilyOut>('family', '/me/family')
      .then(f => { if (!cancelled) { setRaw(f); setFailed(false) } })
      .catch(() => { if (!cancelled) setFailed(true) })
      .finally(() => { if (!cancelled) setLoading(false) })
    return () => { cancelled = true }
  }, [tick, owner])

  const reload = useCallback(() => setTick(x => x + 1), [])
  const people = useMemo(() => raw ? raw.members.map(m => memberToPerson(m, raw.today, d, lang)) : household, [raw, d, lang])
  const value: FamilyState = {
    loading, live: !!raw && !failed, raw, people, reload,
    meId: raw?.me ?? household[0].id,
    today: raw?.today ?? new Date().toISOString().slice(0, 10),
  }
  return <FamilyContext.Provider value={value}>{children}</FamilyContext.Provider>
}

/** One person's full record (doses, alert recipients). Falls back to the sample person when offline. */
export function useProfile(picked: Person): { person: Person; profile: ProfileOut | null; loading: boolean } {
  const { d, lang } = useApp()
  const { live, people } = useFamily()
  // Re-read the person from the family list, so relation and age follow a language switch.
  const person = people.find(p => p.id === picked.id) ?? picked
  const [profile, setProfile] = useState<ProfileOut | null>(null)
  const [loading, setLoading] = useState(false)

  useEffect(() => {
    if (!live) { setProfile(null); return }
    let cancelled = false
    setLoading(true)
    api<ProfileOut>('family', `/persons/${person.id}`)
      .then(p => { if (!cancelled) setProfile(p) })
      .catch(() => { if (!cancelled) setProfile(null) })
      .finally(() => { if (!cancelled) setLoading(false) })
    return () => { cancelled = true }
  }, [person.id, live])

  const merged = useMemo(() => profile && profile.tika_id === person.id ? profileToPerson(profile, person, d, lang) : person, [profile, person, d, lang])
  return { person: merged, profile: profile?.tika_id === person.id ? profile : null, loading }
}
