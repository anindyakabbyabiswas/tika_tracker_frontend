import { useCallback, useEffect, useState } from 'react'
import { Plus, Trash2 } from 'lucide-react'
import { Card } from '../components/Shell'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { Field, FormDialog, LoadError, errorText, selectClass } from '../components/roster/RosterKit'
import { fmtWhen } from '../components/FindClinicDialog'
import { useApp } from '../app/AppContext'
import { useAuth } from '../app/AuthContext'
import { api } from '../api/client'
import type { ClinicApptRow, ClinicApptsOut, ClinicVaccinesOut, SessionRow } from '../api/types'

const blank = (): SessionRow => ({ vaccine_code: null, date: null, weekday: 5, opens: '09:00', closes: '13:00', slot_minutes: 20, capacity: 3 })
const hm = (v: string) => v.slice(0, 5)

/** Clinic > Appointments (FR-CVM-04, FR-APT-01): set the vaccination days families can book, then mark each booking
 *  attended or no-show, or cancel it with a reason the family is told. Names show only while the person still shares. */
export function ClinicAppointmentsScreen() {
  const { d, lang, notify } = useApp()
  const { account } = useAuth()
  const s = d.apptS
  const clinicId = account('clinic')?.clinic_id
  const [days, setDays] = useState<SessionRow[] | null>(null)
  const [offers, setOffers] = useState<{ code: string; name: string }[]>([])
  const [appts, setAppts] = useState<ClinicApptsOut | null>(null)
  const [failed, setFailed] = useState(false)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [cancelFor, setCancelFor] = useState<ClinicApptRow | null>(null)
  const [reason, setReason] = useState('')

  const load = useCallback(async () => {
    if (!clinicId) return
    try {
      const [sess, ap, vac] = await Promise.all([
        api<SessionRow[]>('clinic', `/clinics/${clinicId}/sessions`),
        api<ClinicApptsOut>('clinic', `/clinics/${clinicId}/appointments`),
        api<ClinicVaccinesOut>('clinic', `/clinics/${clinicId}/vaccines`),
      ])
      setDays(sess.map(x => ({ ...x, opens: hm(x.opens), closes: hm(x.closes) })))
      setAppts(ap)
      setOffers(vac.rows.filter(r => r.offer?.active).map(r => ({ code: r.code, name: lang === 'bn' ? r.name.bn : r.name.en })))
      setFailed(false)
    } catch { setFailed(true) }
  }, [clinicId, lang])
  useEffect(() => { load() }, [load])

  const setDay = (i: number, patch: Partial<SessionRow>) => setDays(rows => rows && rows.map((r, j) => j === i ? { ...r, ...patch } : r))
  const saveDays = async () => {
    if (!days || !clinicId) return
    setBusy(true); setError('')
    try {
      await api('clinic', `/clinics/${clinicId}/sessions`, { method: 'PUT', body: JSON.stringify({ sessions: days.map(({ id: _id, ...r }) => ({ ...r, slot_minutes: Number(r.slot_minutes), capacity: Number(r.capacity) })) }) })
      notify(s.daysSaved); await load()
    } catch (e) { setError(errorText(e, d.regS.offline)) } finally { setBusy(false) }
  }
  const mark = async (a: ClinicApptRow, status: 'attended' | 'no_show' | 'cancelled', why?: string) => {
    setBusy(true); setError('')
    try {
      await api('clinic', `/clinics/${clinicId}/appointments/${a.id}`, { method: 'PATCH', body: JSON.stringify({ status, reason: why }) })
      notify(s.updated); setCancelFor(null); setReason(''); await load()
    } catch (e) { setError(errorText(e, d.regS.offline)) } finally { setBusy(false) }
  }
  const started = (a: ClinicApptRow) => new Date(a.slot_start).getTime() <= Date.now()

  return <main className="content clinic-content">
    <div className="clinic-top"><div><div className="eyebrow">{s.eyebrow}</div><h1>{s.title}</h1><p>{s.subtitle}</p></div></div>
    {failed && <LoadError onRetry={load}/>}
    {!days && !failed && <p className="muted-copy">{d.authS.loading}</p>}
    {days && <Card className="overdue-table-card">
      <div className="table-heading"><h2>{s.days}</h2></div>
      <p className="muted-copy px-4">{s.daysHint}</p>
      {days.length === 0 && <p className="muted-copy px-4">{s.noDays}</p>}
      <div className="session-list">
        {days.map((r, i) => <div className="session-row" key={i}>
          <Field id={`sd-kind-${i}`} label={s.kind}><select id={`sd-kind-${i}`} className={selectClass} value={r.date ? 'date' : 'week'}
            onChange={e => setDay(i, e.target.value === 'date' ? { date: new Date().toISOString().slice(0, 10), weekday: null } : { date: null, weekday: 5 })}>
            <option value="week">{s.weekly}</option><option value="date">{s.onDate}</option></select></Field>
          {r.date
            ? <Field id={`sd-date-${i}`} label={s.onDate}><Input id={`sd-date-${i}`} type="date" value={r.date} onChange={e => setDay(i, { date: e.target.value })}/></Field>
            : <Field id={`sd-wd-${i}`} label={s.everyWeek}><select id={`sd-wd-${i}`} className={selectClass} value={r.weekday ?? 5} onChange={e => setDay(i, { weekday: Number(e.target.value) })}>
              {s.weekdays.map((w, k) => <option key={k} value={k}>{w}</option>)}</select></Field>}
          <Field id={`sd-open-${i}`} label={s.opens}><Input id={`sd-open-${i}`} type="time" value={r.opens} onChange={e => setDay(i, { opens: e.target.value })}/></Field>
          <Field id={`sd-close-${i}`} label={s.closes}><Input id={`sd-close-${i}`} type="time" value={r.closes} onChange={e => setDay(i, { closes: e.target.value })}/></Field>
          <Field id={`sd-min-${i}`} label={s.slotMin}><Input id={`sd-min-${i}`} type="number" min={5} max={240} value={r.slot_minutes} onChange={e => setDay(i, { slot_minutes: Number(e.target.value) })}/></Field>
          <Field id={`sd-cap-${i}`} label={s.places}><Input id={`sd-cap-${i}`} type="number" min={1} max={50} value={r.capacity} onChange={e => setDay(i, { capacity: Number(e.target.value) })}/></Field>
          <Field id={`sd-vax-${i}`} label={s.forVaccine}><select id={`sd-vax-${i}`} className={selectClass} value={r.vaccine_code ?? ''} onChange={e => setDay(i, { vaccine_code: e.target.value || null })}>
            <option value="">{s.anyVaccine}</option>{offers.map(o => <option key={o.code} value={o.code}>{o.name}</option>)}</select></Field>
          <Button variant="ghost" size="sm" aria-label={`${s.remove} ${i + 1}`} onClick={() => setDays(rows => rows && rows.filter((_, j) => j !== i))}><Trash2 className="size-4"/></Button>
        </div>)}
      </div>
      {error && !cancelFor && <div className="review-warning error mx-4" role="alert">{error}</div>}
      <div className="flex flex-wrap gap-2 p-4">
        <Button variant="outline" onClick={() => setDays(rows => [...(rows ?? []), blank()])}><Plus className="mr-1 size-4"/>{s.addDay}</Button>
        <Button disabled={busy} onClick={saveDays}>{s.saveDays}</Button>
      </div>
    </Card>}

    {appts && <Card className="overdue-table-card">
      <div className="table-heading"><h2>{s.bookings}</h2></div>
      <div className="table-wrap"><Table>
        <TableHeader><TableRow><TableHead>{s.when}</TableHead><TableHead>{s.person}</TableHead><TableHead>{s.vaccine}</TableHead><TableHead>{s.state}</TableHead><TableHead className="w-64"><span className="sr-only">{d.offersS.action}</span></TableHead></TableRow></TableHeader>
        <TableBody>
          {appts.rows.length === 0 && <TableRow><TableCell colSpan={5} className="py-8 text-center text-muted-foreground">{s.noBookings}</TableCell></TableRow>}
          {appts.rows.map(a => <TableRow key={a.id}>
            <TableCell>{fmtWhen(a.slot_start, lang)}</TableCell>
            <TableCell>{a.person ? <><b className="text-sm">{lang === 'bn' ? a.person.bn : a.person.en}</b><small className="block text-muted-foreground">{a.tika_id}</small></> : <span className="text-muted-foreground">{s.hidden}</span>}</TableCell>
            <TableCell>{lang === 'bn' ? a.vaccine.bn : a.vaccine.en}</TableCell>
            <TableCell><span className={`status-tag ${a.status === 'attended' ? 'good' : a.status === 'booked' ? 'today' : 'late'}`}>{s.status[a.status]}</span>{a.reason && <small className="block text-muted-foreground">{a.reason}</small>}</TableCell>
            <TableCell><div className="row-actions flex justify-end gap-1">
              {a.status === 'booked' && <>
                <Button size="sm" variant="outline" disabled={busy || !started(a)} onClick={() => mark(a, 'attended')}>{s.attended}</Button>
                <Button size="sm" variant="outline" disabled={busy || !started(a)} onClick={() => mark(a, 'no_show')}>{s.noShow}</Button>
                <Button size="sm" variant="ghost" disabled={busy} onClick={() => { setError(''); setReason(''); setCancelFor(a) }}>{s.cancelWith}</Button></>}
            </div></TableCell>
          </TableRow>)}
        </TableBody>
      </Table></div>
    </Card>}

    <FormDialog open={cancelFor !== null} onOpenChange={v => { if (!v) setCancelFor(null) }} title={s.confirmCancel} error={error} busy={busy}
      submitLabel={s.confirmCancel} onSubmit={() => cancelFor && mark(cancelFor, 'cancelled', reason)}>
      <Field id="ap-reason" label={s.reasonLabel}><Input id="ap-reason" value={reason} maxLength={200} placeholder={s.reasonPlace} onChange={e => setReason(e.target.value)}/></Field>
    </FormDialog>
  </main>
}
