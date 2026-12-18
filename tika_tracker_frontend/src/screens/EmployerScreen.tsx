import { useCallback, useEffect, useMemo, useState } from 'react'
import { Building2, CheckCircle2, Pencil, Search, ShieldCheck, Syringe, UserPlus, UsersRound } from 'lucide-react'
import { Card } from '../components/Shell'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { Field, FormDialog, LoadError, NextDoseText, RemoveButton, SharingBadge, StatusBadge, errorText } from '../components/roster/RosterKit'
import { Kpi } from '../app/ui'
import { useApp } from '../app/AppContext'
import { useAuth } from '../app/AuthContext'
import { api } from '../api/client'
import type { EmployeeRow, EmployeesOut } from '../api/types'
import { num, t } from '../i18n'

type Filter = 'all' | 'shared' | 'waiting' | 'action' | 'other'
type Form = { name: string; phone: string; staff_no: string; department: string }
const EMPTY: Form = { name: '', phone: '', staff_no: '', department: '' }
const needsDose = (r: EmployeeRow) => r.status === 'due' || r.status === 'overdue'

/** Employer portal (FR-REC-02, FR-ORG-01..04): the employer keeps its own employee list; each employee decides on
 *  their own phone whether to share. Only sharing employees show a status and the next due vaccine, never doses. */
export function EmployerScreen() {
  const { d, lang, notify, go } = useApp()
  const { account } = useAuth()
  const s = d.employerS, o = d.orgS
  const orgId = account('employer')?.org?.id
  const [data, setData] = useState<EmployeesOut | null>(null)
  const [failed, setFailed] = useState(false)
  const [filter, setFilter] = useState<Filter>('all')
  const [q, setQ] = useState('')
  const [editing, setEditing] = useState<EmployeeRow | 'new' | null>(null)
  const [form, setForm] = useState<Form>(EMPTY)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  const load = useCallback(async () => {
    if (!orgId) return
    try { setData(await api<EmployeesOut>('employer', `/employers/${orgId}/employees`)); setFailed(false) } catch { setFailed(true) }
  }, [orgId])
  useEffect(() => { load() }, [load])

  const rows = useMemo(() => (data?.rows ?? []).filter(r => {
    const f = filter === 'all' || (filter === 'shared' && r.sharing === 'shared') || (filter === 'waiting' && r.sharing === 'waiting')
      || (filter === 'action' && needsDose(r)) || (filter === 'other' && (r.sharing === 'declined' || r.sharing === 'stopped'))
    const text = `${r.name} ${r.staff_no ?? ''} ${r.department ?? ''}`.toLowerCase()
    return f && text.includes(q.trim().toLowerCase())
  }), [data, filter, q])

  const open = (r: EmployeeRow | 'new') => {
    setEditing(r); setError('')
    setForm(r === 'new' ? EMPTY : { name: r.name, phone: '', staff_no: r.staff_no ?? '', department: r.department ?? '' })
  }
  const save = async () => {
    if (!orgId || !editing) return
    setBusy(true); setError('')
    const body = { name: form.name.trim(), staff_no: form.staff_no.trim() || null, department: form.department.trim() || null }
    try {
      if (editing === 'new') {
        await api('employer', `/employers/${orgId}/employees`, { method: 'POST', body: JSON.stringify({ ...body, phone: form.phone.trim() }) })
        notify(t(o.added, { name: body.name }, lang))
      } else {
        await api('employer', `/employers/${orgId}/employees/${editing.id}`, { method: 'PATCH', body: JSON.stringify(body) })
        notify(o.saved)
      }
      setEditing(null); await load()
    } catch (e) { setError(errorText(e, d.regS.offline)) } finally { setBusy(false) }
  }
  const remove = async (r: EmployeeRow) => {
    try { await api('employer', `/employers/${orgId}/employees/${r.id}`, { method: 'DELETE' }); notify(o.removed); await load() }
    catch (e) { notify(errorText(e, d.regS.offline)) }
  }

  const pct = data && data.total ? Math.round(100 * data.shared / data.total) : 0
  const filters: Filter[] = ['all', 'shared', 'waiting', 'action', 'other']
  const set = (k: keyof Form) => (e: React.ChangeEvent<HTMLInputElement>) => setForm(f => ({ ...f, [k]: e.target.value }))

  return <main className="content clinic-content">
    <div className="clinic-top"><div><div className="eyebrow">{s.eyebrow}</div><h1>{data?.org.name ?? account('employer')?.org?.name ?? '…'}</h1><p>{s.subtitle}</p></div>
      <div className="clinic-actions"><Button onClick={() => open('new')} disabled={!data}><UserPlus className="mr-2 size-4"/>{s.add}</Button></div></div>
    {failed && <LoadError onRetry={load}/>}
    {!data && !failed && <p className="muted-copy">{d.authS.loading}</p>}
    {data && <>
      <div className="kpi-grid four">
        <Kpi label={s.kTotal} value={num(data.total, lang)} delta={t(s.kTotalSub, { n: num(data.waiting, lang) }, lang)} Icon={UsersRound} color="blue-bg"/>
        <Kpi label={s.kShared} value={num(data.shared, lang)} delta={t(s.kSharedSub, { p: num(pct, lang) }, lang)} Icon={ShieldCheck} color="blue-bg"/>
        <Kpi label={s.kUp} value={num(data.up_to_date, lang)} delta={s.kUpSub} Icon={CheckCircle2} color="green-bg"/>
        <Kpi label={s.kAction} value={num(data.need_action, lang)} delta={s.kActionSub} Icon={Syringe} color="red-bg"/>
      </div>
      <div className="clinic-main-grid">
        <Card className="overdue-table-card">
          <div className="table-heading flex-wrap gap-3"><div><div className="eyebrow">{s.list}</div><h2>{s.listTitle}</h2></div>
            <label className="relative w-full sm:w-64"><span className="sr-only">{o.search}</span><Search className="pointer-events-none absolute left-2.5 top-2.5 size-4 text-muted-foreground"/>
              <Input value={q} onChange={e => setQ(e.target.value)} placeholder={o.search} className="pl-8"/></label></div>
          <div className="filter-chips" role="tablist" aria-label={s.listTitle}>{filters.map(f => <button key={f} role="tab" aria-selected={filter === f} className={filter === f ? 'active' : ''} onClick={() => setFilter(f)}>{s.filters[f]}</button>)}</div>
          <div className="table-wrap"><Table>
            <TableHeader><TableRow><TableHead>{s.colEmployee}</TableHead><TableHead className="hidden md:table-cell">{s.colDept}</TableHead><TableHead>{s.colSharing}</TableHead><TableHead>{s.colStatus}</TableHead><TableHead className="w-24"><span className="sr-only">{o.edit}</span></TableHead></TableRow></TableHeader>
            <TableBody>
              {rows.length === 0 && <TableRow><TableCell colSpan={5} className="py-8 text-center text-muted-foreground">{data.rows.length ? o.noMatch : o.empty}</TableCell></TableRow>}
              {rows.map(r => <TableRow key={r.id}>
                <TableCell><div className="grid gap-0.5"><b className="text-sm">{r.name}</b><small className="text-muted-foreground">{[r.staff_no, r.phone_masked].filter(Boolean).join(' · ')}</small></div></TableCell>
                <TableCell className="hidden md:table-cell">{r.department ?? '—'}</TableCell>
                <TableCell><SharingBadge sharing={r.sharing}/></TableCell>
                <TableCell>{r.status ? <div className="grid gap-1"><StatusBadge status={r.status}/><NextDoseText next={r.next}/></div> : <small className="text-muted-foreground">—</small>}</TableCell>
                <TableCell><div className="flex justify-end gap-1"><Button size="sm" variant="ghost" aria-label={`${o.edit}: ${r.name}`} onClick={() => open(r)}><Pencil className="size-4"/></Button>
                  <RemoveButton label={r.name} onRemove={() => remove(r)}/></div></TableCell>
              </TableRow>)}
            </TableBody>
          </Table></div>
          <div className="clinic-bottom-note"><ShieldCheck size={14}/> {o.privacy}</div>
        </Card>
        <div className="clinic-side">
          <Card className="policy-card"><div className="eyebrow">{s.byDept}</div><h3>{s.byDeptTitle}</h3>
            {data.departments.length === 0 && <p className="muted-copy">{o.empty}</p>}
            {data.departments.map(x => <div className="policy-row" key={x.name}><Building2 size={15}/><span><b>{x.name} · {num(x.total, lang)}</b>
              <small>{t(s.ofShared, { up: num(x.up_to_date, lang), shared: num(x.shared, lang) }, lang)}</small></span></div>)}</Card>
          <Card className="policy-card"><div className="eyebrow">{d.agencyS.planEyebrow}</div><button className="link-button" onClick={() => go('employer-billing')}>{d.agencyS.planLink}</button></Card>
        </div>
      </div>
    </>}
    <FormDialog open={editing !== null} onOpenChange={v => { if (!v) setEditing(null) }} title={editing === 'new' ? s.addTitle : s.editTitle}
      description={editing === 'new' ? s.addSub : undefined} error={error} busy={busy} submitLabel={editing === 'new' ? s.add : o.save} onSubmit={save}>
      <Field id="emp-name" label={o.name}><Input id="emp-name" required minLength={2} maxLength={80} value={form.name} onChange={set('name')} autoComplete="off"/></Field>
      {editing === 'new' && <Field id="emp-phone" label={o.phone} hint={o.phoneHint}><Input id="emp-phone" required inputMode="tel" placeholder="01XXXXXXXXX" maxLength={20} value={form.phone} onChange={set('phone')} aria-describedby="emp-phone-hint"/></Field>}
      <div className="grid gap-4 sm:grid-cols-2">
        <Field id="emp-staff" label={s.staffNo}><Input id="emp-staff" maxLength={40} value={form.staff_no} onChange={set('staff_no')}/></Field>
        <Field id="emp-dept" label={s.department}><Input id="emp-dept" maxLength={60} placeholder={s.departmentPh} value={form.department} onChange={set('department')}/></Field>
      </div>
    </FormDialog>
  </main>
}
