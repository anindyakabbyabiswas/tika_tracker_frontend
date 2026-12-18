import { useCallback, useEffect, useState } from 'react'
import { Building2, Check, Loader2, X } from 'lucide-react'
import { Card } from '../Shell'
import { Button } from '@/components/ui/button'
import { selectClass } from './RosterKit'
import { useApp } from '@/app/AppContext'
import { useAuth } from '@/app/AuthContext'
import { useFamily } from '@/app/FamilyData'
import { api, ApiError } from '@/api/client'
import type { ShareRequest } from '@/api/types'
import { fmtDate, t } from '@/i18n'

/** FR-ORG-02/06/08: a clinic, employer or agency asked to see a record. Nothing is shared until the family accepts,
 *  for their own record or one they manage; declining shows the organisation nothing. */
export function ShareRequests() {
  const { d, lang, notify } = useApp()
  const { account } = useAuth()
  const { reload } = useFamily()
  const s = d.shareS
  const signedIn = !!account('family')
  const [list, setList] = useState<ShareRequest[]>([])
  const [pick, setPick] = useState<Record<string, string>>({})
  const [busy, setBusy] = useState('')

  const load = useCallback(() => {
    if (!signedIn) return
    api<ShareRequest[]>('family', '/me/share-requests').then(setList).catch(() => setList([]))
  }, [signedIn])
  useEffect(load, [load])

  if (list.length === 0) return null

  const answer = async (r: ShareRequest, accept: boolean) => {
    setBusy(r.id)
    const tika = pick[r.id] ?? r.choices.find(c => c.is_me)?.tika_id ?? r.choices[0]?.tika_id
    try {
      if (accept) await api('family', `/me/share-requests/${r.id}/accept`, { method: 'POST', body: JSON.stringify({ tika_id: tika }) })
      else await api('family', `/me/share-requests/${r.id}/decline`, { method: 'POST' })
      notify(t(accept ? s.accepted : s.declined, { org: r.org_name }, lang))
      load(); if (accept) reload()
    } catch (e) { notify(e instanceof ApiError && e.status ? e.message : d.regS.offline) } finally { setBusy('') }
  }

  return <Card className="share-requests-card">
    <div className="eyebrow">{s.eyebrow}</div><h2 className="mb-3 text-lg font-bold">{s.title}</h2>
    <ul className="grid gap-3">{list.map(r => {
      const group = r.group_label ? `${r.group_label}${r.departs ? ` · ${fmtDate(r.departs, lang)}` : ''}` : ''
      return <li key={r.id} className="grid gap-3 rounded-xl border bg-card p-3">
        <div className="flex items-start gap-3"><span className="grid size-9 shrink-0 place-items-center rounded-lg bg-secondary text-primary"><Building2 className="size-4"/></span>
          <div className="grid gap-1"><b className="text-sm">{r.org_name}</b>
            <p className="text-sm leading-relaxed text-muted-foreground">{t(s.what[r.kind], { org: r.org_name, group }, lang)}</p>
            <small className="text-xs text-muted-foreground">{t(s.given, { name: r.name_given }, lang)}</small></div></div>
        {r.choices.length > 1 && <label className="grid gap-1 text-sm font-medium">{s.which}
          <select className={selectClass} value={pick[r.id] ?? r.choices.find(c => c.is_me)?.tika_id ?? r.choices[0].tika_id} onChange={e => setPick(p => ({ ...p, [r.id]: e.target.value }))}>
            {r.choices.map(c => <option key={c.tika_id} value={c.tika_id}>{c.is_me ? t(s.me, { name: c.name[lang] }, lang) : c.name[lang]}</option>)}</select></label>}
        <div className="flex flex-wrap justify-end gap-2">
          <Button size="sm" variant="outline" disabled={!!busy} onClick={() => answer(r, false)}><X className="mr-1 size-4"/>{s.decline}</Button>
          <Button size="sm" disabled={!!busy || r.choices.length === 0} onClick={() => answer(r, true)}>{busy === r.id ? <Loader2 className="mr-1 size-4 animate-spin"/> : <Check className="mr-1 size-4"/>}{s.accept}</Button></div>
      </li>
    })}</ul>
  </Card>
}
