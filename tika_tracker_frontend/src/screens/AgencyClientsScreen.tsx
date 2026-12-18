import { useCallback, useEffect, useMemo, useState } from 'react'
import { Clock, FolderPlus, Pencil, Plane, Search, ShieldCheck, UserPlus, UsersRound } from 'lucide-react'
import { Card } from '../components/Shell'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { Field, FormDialog, LoadError, RemoveButton, SharingBadge, errorText, selectClass } from '../components/roster/RosterKit'
import { Kpi } from '../app/ui'
import { useApp } from '../app/AppContext'
import { useAuth } from '../app/AuthContext'
import { api } from '../api/client'
import type { AgencyOverview, ClientRow, ClientsOut } from '../api/types'
import { fmtDate, num, t } from '../i18n'

type ClientForm = { name: string; phone: string; group_id: string; booking_ref: string }
type GroupForm = { label: string; departs: string; size: string }

/** Agency clients (FR-ORG-05/06): the agency adds pilgrims to its travel groups; each pilgrim (or the relative who
 *  manages their record) accepts on their own phone before the readiness view shows them. */
export function AgencyClientsScreen() {
  const { d, lang, notify, go } = useApp()
  const { account } = useAuth()
  const s = d.clientsS, o = d.orgS
  const agencyId = account('agency')?.agency_id
  const [ov, setOv] = useState<AgencyOverview | null>(null)
  const [data, setData] = useState<ClientsOut | null>(null)
  const [failed, setFailed] = useState(false)
  const [groupId, setGroupId] = useState('')
  const [q, setQ] = useState('')
  const [editing, setEditing] = useState<ClientRow | 'new' | null>(null)
  const [form, setForm] = useState<ClientForm>({ name: '', phone: '', group_id: '', booking_ref: '' })
  const [groupOpen, setGroupOpen] = useState(false)
  const [gForm, setGForm] = useState<GroupForm>({ label: '', departs: '', size: '' })
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  const load = useCallback(async () => {
    if (!agencyId) return
    try {
      const [g, c] = await Promise.all([api<AgencyOverview>('agency', `/agencies/${agencyId}/groups`), api<ClientsOut>('agency', `/agencies/${agencyId}/clients`)])
      setOv(g); setData(c); setFailed(false)
    } catch { setFailed(true) }
  }, [agencyId])
  useEffect(() => { load() }, [load])

  const rows = useMemo(() => (data?.rows ?? []).filter(r => (!groupId || r.group_id === groupId)
    && `${r.name} ${r.booking_ref ?? ''}`.toLowerCase().includes(q.trim().toLowerCase())), [data, groupId, q])
  const counts = useMemo(() => ({ total: rows.length, shared: rows.filter(r => r.sharing === 'shared').length, waiting: rows.filter(r => r.sharing === 'waiting').length }), [rows])
  const offline = d.regS.offline

  const openClient = (r: ClientRow | 'new') => {
    setEditing(r); setError('')
    setForm(r === 'new' ? { name: '', phone: '', group_id: groupId || ov?.groups[0]?.id || '', booking_ref: '' } : { name: r.name, phone: '', group_id: r.group_id, booking_ref: r.booking_ref ?? '' })
  }
  const saveClient = async () => {
    if (!agencyId || !editing) return
    setBusy(true); setError('')
    const body = { name: form.name.trim(), group_id: form.group_id, booking_ref: form.booking_ref.trim() || null }
    try {
      if (editing === 'new') {
        await api('agency', `/agencies/${agencyId}/clients`, { method: 'POST', body: JSON.stringify({ ...body, phone: form.phone.trim() }) })
        notify(t(o.added, { name: body.name }, lang))
      } else {
        await api('agency', `/agencies/${agencyId}/clients/${editing.id}`, { method: 'PATCH', body: JSON.stringify(body) })
        notify(o.saved)
      }
      setEditing(null); await load()
    } catch (e) { setError(errorText(e, offline)) } finally { setBusy(false) }
  }
  const saveGroup = async () => {
    if (!agencyId) return
    setBusy(true); setError('')
    try {
      const g = await api<{ id: string }>('agency', `/agencies/${agencyId}/groups`, { method: 'POST', body: JSON.stringify({ label: gForm.label.trim(), departs: gForm.departs, size: Number(gForm.size) }) })
      notify(s.created); setGroupOpen(false); setGForm({ label: '', departs: '', size: '' }); await load(); setGroupId(g.id)
    } catch (e) { setError(errorText(e, offline)) } finally { setBusy(false) }
  }
  const remove = async (r: ClientRow) => {
    try { await api('agency', `/agencies/${agencyId}/clients/${r.id}`, { method: 'DELETE' }); notify(o.removed); await load() }
    catch (e) { notify(errorText(e, offline)) }
  }
  const today = ov?.agency.today ?? ''   // the server's date, so the demo clock applies

  return <main className="content clinic-content">
    <div className="clinic-top"><div><div className="eyebrow">{s.eyebrow}</div><h1>{s.title}</h1><p>{s.subtitle}</p></div>
      <div className="clinic-actions flex flex-wrap gap-2">
        <Button variant="outline" onClick={() => { setError(''); setGroupOpen(true) }} disabled={!ov}><FolderPlus className="mr-2 size-4"/>{s.newGroup}</Button>
        <Button onClick={() => openClient('new')} disabled={!ov || ov.groups.length === 0}><UserPlus className="mr-2 size-4"/>{s.add}</Button></div></div>
    {failed && <LoadError onRetry={load}/>}
    {!data && !failed && <p className="muted-copy">{d.authS.loading}</p>}
    {ov && data && <>
      <div className="filter-chips group-tabs" role="tablist" aria-label={s.group}>
        <button role="tab" aria-selected={!groupId} className={!groupId ? 'active' : ''} onClick={() => setGroupId('')}>{s.allGroups}</button>
        {ov.groups.map(g => <button key={g.id} role="tab" aria-selected={g.id === groupId} className={g.id === groupId ? 'active' : ''} onClick={() => setGroupId(g.id)}><Plane size={13}/> {g.label} · {t(s.departsOn, { date: fmtDate(g.departs, lang) }, lang)}</button>)}
      </div>
      <div className="kpi-grid three">
        <Kpi label={s.kTotal} value={num(counts.total, lang)} delta={groupId ? ov.groups.find(g => g.id === groupId)?.label ?? '' : s.allGroups} Icon={UsersRound} color="blue-bg"/>
        <Kpi label={s.kShared} value={num(counts.shared, lang)} delta={o.sharing.shared} Icon={ShieldCheck} color="green-bg"/>
        <Kpi label={s.kWaiting} value={num(counts.waiting, lang)} delta={o.sharing.waiting} Icon={Clock} color="amber-bg"/>
      </div>
      <Card className="overdue-table-card">
        <div className="table-heading flex-wrap gap-3"><div><div className="eyebrow">{s.eyebrow}</div><h2>{s.title}</h2></div>
          <div className="flex w-full flex-wrap items-center gap-2 sm:w-auto">
            <label className="relative w-full sm:w-60"><span className="sr-only">{o.search}</span><Search className="pointer-events-none absolute left-2.5 top-2.5 size-4 text-muted-foreground"/>
              <Input value={q} onChange={e => setQ(e.target.value)} placeholder={o.search} className="pl-8"/></label>
            <Button variant="outline" size="sm" onClick={() => go('agency')}>{s.openReadiness}</Button></div></div>
        <div className="table-wrap"><Table>
          <TableHeader><TableRow><TableHead>{s.colClient}</TableHead><TableHead className="hidden md:table-cell">{s.colGroup}</TableHead><TableHead>{s.colSharing}</TableHead><TableHead className="w-24"><span className="sr-only">{o.edit}</span></TableHead></TableRow></TableHeader>
          <TableBody>
            {rows.length === 0 && <TableRow><TableCell colSpan={4} className="py-8 text-center text-muted-foreground">{data.rows.length ? o.noMatch : o.empty}</TableCell></TableRow>}
            {rows.map(r => <TableRow key={r.id}>
              <TableCell><div className="grid gap-0.5"><b className="text-sm">{r.name}</b><small className="text-muted-foreground">{[r.booking_ref, r.phone_masked, r.tika_id].filter(Boolean).join(' · ')}</small></div></TableCell>
              <TableCell className="hidden md:table-cell">{r.group_label}</TableCell>
              <TableCell><SharingBadge sharing={r.sharing}/></TableCell>
              <TableCell><div className="flex justify-end gap-1"><Button size="sm" variant="ghost" aria-label={`${o.edit}: ${r.name}`} onClick={() => openClient(r)}><Pencil className="size-4"/></Button>
                <RemoveButton label={r.name} onRemove={() => remove(r)}/></div></TableCell>
            </TableRow>)}
          </TableBody>
        </Table></div>
        <div className="clinic-bottom-note"><ShieldCheck size={14}/> {o.privacy}</div>
      </Card>
    </>}
    <FormDialog open={editing !== null} onOpenChange={v => { if (!v) setEditing(null) }} title={editing === 'new' ? s.addTitle : s.editTitle}
      description={editing === 'new' ? s.addSub : undefined} error={error} busy={busy} submitLabel={editing === 'new' ? s.add : o.save} onSubmit={saveClient}>
      <Field id="cl-name" label={o.name}><Input id="cl-name" required minLength={2} maxLength={80} value={form.name} onChange={e => setForm(f => ({ ...f, name: e.target.value }))} autoComplete="off"/></Field>
      {editing === 'new' && <Field id="cl-phone" label={o.phone} hint={o.phoneHint}><Input id="cl-phone" required inputMode="tel" placeholder="01XXXXXXXXX" maxLength={20} value={form.phone} onChange={e => setForm(f => ({ ...f, phone: e.target.value }))} aria-describedby="cl-phone-hint"/></Field>}
      <div className="grid gap-4 sm:grid-cols-2">
        <Field id="cl-group" label={s.group}><select id="cl-group" className={selectClass} required value={form.group_id} onChange={e => setForm(f => ({ ...f, group_id: e.target.value }))}>
          {ov?.groups.map(g => <option key={g.id} value={g.id}>{g.label}</option>)}</select></Field>
        <Field id="cl-ref" label={s.booking}><Input id="cl-ref" maxLength={40} value={form.booking_ref} onChange={e => setForm(f => ({ ...f, booking_ref: e.target.value }))}/></Field>
      </div>
    </FormDialog>
    <FormDialog open={groupOpen} onOpenChange={setGroupOpen} title={s.groupTitle} error={error} busy={busy} submitLabel={s.newGroup} onSubmit={saveGroup}>
      <Field id="g-label" label={s.groupName}><Input id="g-label" required minLength={3} maxLength={60} placeholder={s.groupNamePh} value={gForm.label} onChange={e => setGForm(f => ({ ...f, label: e.target.value }))}/></Field>
      <div className="grid gap-4 sm:grid-cols-2">
        <Field id="g-departs" label={s.departs}><Input id="g-departs" type="date" required min={today} value={gForm.departs} onChange={e => setGForm(f => ({ ...f, departs: e.target.value }))}/></Field>
        <Field id="g-size" label={s.size}><Input id="g-size" type="number" required min={1} max={500} value={gForm.size} onChange={e => setGForm(f => ({ ...f, size: e.target.value }))}/></Field>
      </div>
    </FormDialog>
  </main>
}
