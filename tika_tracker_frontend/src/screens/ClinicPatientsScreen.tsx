import { useCallback, useEffect, useMemo, useState } from 'react'
import { AlertTriangle, Pencil, Search, Send, ShieldCheck, Syringe, UserPlus, X } from 'lucide-react'
import { ConfirmDialog } from './ClinicScreen'
import { Card } from '../components/Shell'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { Field, FormDialog, LoadError, NextDoseText, RemoveButton, SharingBadge, StatusBadge, errorText, selectClass } from '../components/roster/RosterKit'
import { useApp } from '../app/AppContext'
import { useAuth } from '../app/AuthContext'
import { api } from '../api/client'
import type { DuplicateCandidate, PatientCreated, PatientRow, PatientsOut } from '../api/types'
import { num, t } from '../i18n'

type RegForm = { name_en: string; name_bn: string; dob: string; sex: 'F' | 'M' | 'X'; id_type: 'nid' | 'brn' | 'none'; id_number: string; phone: string; guardian_name: string; area: string; consent: boolean }
const EMPTY: RegForm = { name_en: '', name_bn: '', dob: '', sex: 'F', id_type: 'none', id_number: '', phone: '', guardian_name: '', area: '', consent: false }
const ageOn = (dob: string, today: string) => { if (!dob) return 99; const a = new Date(dob), b = new Date(today); return b.getFullYear() - a.getFullYear() - (b < new Date(b.getFullYear(), a.getMonth(), a.getDate()) ? 1 : 0) }

/** Clinic patients (FR-ORG-07/08): staff register walk-ins after the duplicate check, ask existing record holders to
 *  share, and edit or remove their own patients. Only the clinic's own consenting patients are listed. */
export function ClinicPatientsScreen() {
  const { d, lang, notify } = useApp()
  const { account } = useAuth()
  const s = d.patientsS, o = d.orgS
  const clinicId = account('clinic')?.clinic_id
  const offline = d.regS.offline
  const [data, setData] = useState<PatientsOut | null>(null)
  const [failed, setFailed] = useState(false)
  const [q, setQ] = useState('')
  const [reg, setReg] = useState<RegForm | null>(null)
  const [dups, setDups] = useState<DuplicateCandidate[]>([])
  const [ask, setAsk] = useState<{ name: string; phone: string } | null>(null)
  const [edit, setEdit] = useState<{ row: PatientRow; area: string; guardian_name: string; phone: string } | null>(null)
  const [busy, setBusy] = useState(false)
  const [give, setGive] = useState<string | null>(null)   // Tika ID to give a vaccine to
  const [error, setError] = useState('')

  const load = useCallback(async () => {
    if (!clinicId) return
    try { setData(await api<PatientsOut>('clinic', `/clinics/${clinicId}/patients`)); setFailed(false) } catch { setFailed(true) }
  }, [clinicId])
  useEffect(() => { load() }, [load])

  const rows = useMemo(() => (data?.rows ?? []).filter(r => `${r.name.en} ${r.name.bn} ${r.tika_id} ${r.area ?? ''}`.toLowerCase().includes(q.trim().toLowerCase())), [data, q])
  const today = data?.clinic.today ?? ''
  const child = reg ? ageOn(reg.dob, today) < 18 : false
  const idMatch = dups.some(c => c.reason === 'id')

  const register = async (confirmNew: boolean) => {
    if (!reg || !clinicId) return
    setBusy(true); setError('')
    const body = {
      name_en: reg.name_en.trim(), name_bn: reg.name_bn.trim(), dob: reg.dob, sex: reg.sex, id_type: reg.id_type,
      id_number: reg.id_type === 'none' ? null : reg.id_number.trim(), phone: reg.phone.trim(),
      guardian_name: child ? reg.guardian_name.trim() || null : null, area: reg.area.trim() || null,
      consent_clinic_share: reg.consent, confirm_new: confirmNew,
    }
    try {
      const r = await api<PatientCreated>('clinic', `/clinics/${clinicId}/patients`, { method: 'POST', body: JSON.stringify(body) })
      if (r.status === 'possible_duplicate') { setDups(r.candidates); return }
      notify(t(s.created, { id: r.patient?.tika_id ?? '' }, lang)); setReg(null); setDups([]); await load()
      if (r.patient?.tika_id && reg.consent) setGive(r.patient.tika_id)   // walk-in: straight to the vaccine
    } catch (e) { setError(errorText(e, offline)) } finally { setBusy(false) }
  }
  const sendAsk = async () => {
    if (!ask || !clinicId) return
    setBusy(true); setError('')
    try {
      await api('clinic', `/clinics/${clinicId}/patient-requests`, { method: 'POST', body: JSON.stringify({ name: ask.name.trim(), phone: ask.phone.trim() }) })
      notify(s.requestSent); setAsk(null); await load()
    } catch (e) { setError(errorText(e, offline)) } finally { setBusy(false) }
  }
  const saveEdit = async () => {
    if (!edit || !clinicId) return
    setBusy(true); setError('')
    const body: Record<string, string | null> = { area: edit.area.trim() || null, guardian_name: edit.guardian_name.trim() || null }
    if (edit.phone.trim()) body.phone = edit.phone.trim()
    try {
      await api('clinic', `/clinics/${clinicId}/patients/${edit.row.tika_id}`, { method: 'PATCH', body: JSON.stringify(body) })
      notify(o.saved); setEdit(null); await load()
    } catch (e) { setError(errorText(e, offline)) } finally { setBusy(false) }
  }
  const remove = async (path: string) => {
    try { await api('clinic', path, { method: 'DELETE' }); notify(o.removed); await load() } catch (e) { notify(errorText(e, offline)) }
  }
  const setR = <K extends keyof RegForm>(k: K, v: RegForm[K]) => setReg(f => f && ({ ...f, [k]: v }))
  const openReg = () => { setError(''); setDups([]); setReg({ ...EMPTY }) }
  const askFromDup = () => { const r = reg; setReg(null); setDups([]); setError(''); setAsk({ name: r?.name_en ?? '', phone: r?.phone ?? '' }) }

  return <main className="content clinic-content">
    <div className="clinic-top"><div><div className="eyebrow">{s.eyebrow}</div><h1>{data?.clinic.name ?? s.title}</h1><p>{s.subtitle}</p></div>
      <div className="clinic-actions flex flex-wrap gap-2">
        <Button variant="outline" disabled={!data} onClick={() => { setError(''); setAsk({ name: '', phone: '' }) }}><Send className="mr-2 size-4"/>{s.ask}</Button>
        <Button disabled={!data} onClick={openReg}><UserPlus className="mr-2 size-4"/>{s.register}</Button></div></div>
    {failed && <LoadError onRetry={load}/>}
    {!data && !failed && <p className="muted-copy">{d.authS.loading}</p>}
    {data && <div className="grid gap-4">
      <Card className="overdue-table-card">
        <div className="table-heading flex-wrap gap-3"><div><div className="eyebrow">{t(s.total, { n: num(data.total, lang) }, lang)}</div><h2>{s.title}</h2></div>
          <label className="relative w-full sm:w-64"><span className="sr-only">{o.search}</span><Search className="pointer-events-none absolute left-2.5 top-2.5 size-4 text-muted-foreground"/>
            <Input value={q} onChange={e => setQ(e.target.value)} placeholder={o.search} className="pl-8"/></label></div>
        <div className="table-wrap"><Table>
          <TableHeader><TableRow><TableHead>{s.colPatient}</TableHead><TableHead className="hidden sm:table-cell">{s.colAge}</TableHead><TableHead>{s.colStatus}</TableHead><TableHead className="hidden lg:table-cell">{s.colPhone}</TableHead><TableHead className="w-40"><span className="sr-only">{o.edit}</span></TableHead></TableRow></TableHeader>
          <TableBody>
            {rows.length === 0 && <TableRow><TableCell colSpan={5} className="py-8 text-center text-muted-foreground">{data.rows.length ? o.noMatch : o.empty}</TableCell></TableRow>}
            {rows.map(r => <TableRow key={r.tika_id}>
              <TableCell><div className="grid gap-0.5"><b className="text-sm">{lang === 'bn' ? r.name.bn : r.name.en}</b>
                <small className="text-muted-foreground">{[r.tika_id, r.area, r.guardian_name, r.has_account ? s.ownAccount : null].filter(Boolean).join(' · ')}</small></div></TableCell>
              <TableCell className="hidden sm:table-cell">{t(s.years, { n: num(r.age_years, lang) }, lang)}</TableCell>
              <TableCell><div className="grid gap-1"><StatusBadge status={r.status}/><NextDoseText next={r.next}/></div></TableCell>
              <TableCell className="hidden lg:table-cell">{r.phone_masked ?? '—'}</TableCell>
              <TableCell><div className="flex justify-end gap-1">
                <Button size="sm" variant="outline" aria-label={`${s.give}: ${r.name.en}`} title={s.give} onClick={() => setGive(r.tika_id)}><Syringe className="size-4"/><span className="ml-1 hidden md:inline">{s.give}</span></Button>
                <Button size="sm" variant="ghost" aria-label={`${o.edit}: ${r.name.en}`} onClick={() => { setError(''); setEdit({ row: r, area: r.area ?? '', guardian_name: r.guardian_name ?? '', phone: '' }) }}><Pencil className="size-4"/></Button>
                <RemoveButton label={r.name.en} onRemove={() => remove(`/clinics/${clinicId}/patients/${r.tika_id}`)}/></div></TableCell>
            </TableRow>)}
          </TableBody>
        </Table></div>
        <div className="clinic-bottom-note"><ShieldCheck size={14}/> {o.privacy}</div>
      </Card>
      {data.requests.length > 0 && <Card className="overdue-table-card">
        <div className="table-heading"><div><div className="eyebrow">{s.requests}</div><h2>{s.requestsTitle}</h2></div></div>
        <ul className="grid gap-2">{data.requests.map(r => <li key={r.id} className="flex flex-wrap items-center justify-between gap-2 rounded-lg border px-3 py-2">
          <span className="grid"><b className="text-sm">{r.name}</b><small className="text-muted-foreground">{r.phone_masked}</small></span>
          <span className="flex items-center gap-2"><SharingBadge sharing={r.sharing}/>
            <Button size="sm" variant="ghost" onClick={() => remove(`/clinics/${clinicId}/patient-requests/${r.id}`)}><X className="mr-1 size-4"/>{s.cancelRequest}</Button></span></li>)}</ul>
      </Card>}
    </div>}

    <FormDialog open={reg !== null} onOpenChange={v => { if (!v) { setReg(null); setDups([]) } }} title={dups.length ? s.dupTitle : s.registerTitle}
      description={dups.length ? (idMatch ? s.dupId : s.dupName) : s.registerSub} error={error} busy={busy}
      submitLabel={dups.length ? (idMatch ? s.askInstead : s.createAnyway) : s.register} onSubmit={() => { if (dups.length && idMatch) askFromDup(); else register(dups.length > 0) }}>
      {reg && dups.length > 0 && <div className="grid gap-2">
        {dups.map((c, i) => <div key={i} className="duplicate-match"><AlertTriangle size={16} className="text-amber-600"/><span><b>{lang === 'bn' ? c.name.bn : c.name.en}</b><small>{[t(s.born, { y: String(c.birth_year) }, lang), c.area].filter(Boolean).join(' · ')}</small></span></div>)}
        {!idMatch && <Button type="button" variant="outline" onClick={askFromDup}><Send className="mr-2 size-4"/>{s.askInstead}</Button>}
      </div>}
      {reg && dups.length === 0 && <>
        <div className="grid gap-4 sm:grid-cols-2">
          <Field id="p-en" label={s.nameEn}><Input id="p-en" required minLength={2} maxLength={80} value={reg.name_en} onChange={e => setR('name_en', e.target.value)} autoComplete="off"/></Field>
          <Field id="p-bn" label={s.nameBn}><Input id="p-bn" required minLength={2} maxLength={80} value={reg.name_bn} onChange={e => setR('name_bn', e.target.value)} autoComplete="off" lang="bn"/></Field>
          <Field id="p-dob" label={s.dob}><Input id="p-dob" type="date" required max={today} value={reg.dob} onChange={e => setR('dob', e.target.value)}/></Field>
          <Field id="p-sex" label={s.sex}><select id="p-sex" className={selectClass} value={reg.sex} onChange={e => setR('sex', e.target.value as RegForm['sex'])}>
            {(['F', 'M', 'X'] as const).map(x => <option key={x} value={x}>{s.sexes[x]}</option>)}</select></Field>
          <Field id="p-idt" label={s.idType}><select id="p-idt" className={selectClass} value={reg.id_type} onChange={e => setR('id_type', e.target.value as RegForm['id_type'])}>
            {(['nid', 'brn', 'none'] as const).map(x => <option key={x} value={x}>{s.idTypes[x]}</option>)}</select></Field>
          {reg.id_type !== 'none' && <Field id="p-idn" label={s.idNumber}><Input id="p-idn" required inputMode="numeric" maxLength={17} value={reg.id_number} onChange={e => setR('id_number', e.target.value)} autoComplete="off"/></Field>}
          <Field id="p-phone" label={s.phone}><Input id="p-phone" required inputMode="tel" placeholder="01XXXXXXXXX" maxLength={20} value={reg.phone} onChange={e => setR('phone', e.target.value)}/></Field>
          {child && <Field id="p-guard" label={s.guardian}><Input id="p-guard" required minLength={2} maxLength={80} value={reg.guardian_name} onChange={e => setR('guardian_name', e.target.value)}/></Field>}
          <Field id="p-area" label={s.area}><Input id="p-area" maxLength={60} value={reg.area} onChange={e => setR('area', e.target.value)}/></Field>
        </div>
        <label className="flex items-start gap-2 text-sm"><input type="checkbox" className="mt-1" required checked={reg.consent} onChange={e => setR('consent', e.target.checked)}/>{s.consent}</label>
      </>}
    </FormDialog>

    <FormDialog open={ask !== null} onOpenChange={v => { if (!v) setAsk(null) }} title={s.askTitle} description={s.askSub} error={error} busy={busy} submitLabel={s.ask} onSubmit={sendAsk}>
      <Field id="a-name" label={o.name}><Input id="a-name" required minLength={2} maxLength={80} value={ask?.name ?? ''} onChange={e => setAsk(a => a && { ...a, name: e.target.value })}/></Field>
      <Field id="a-phone" label={o.phone} hint={o.phoneHint}><Input id="a-phone" required inputMode="tel" placeholder="01XXXXXXXXX" maxLength={20} value={ask?.phone ?? ''} onChange={e => setAsk(a => a && { ...a, phone: e.target.value })} aria-describedby="a-phone-hint"/></Field>
    </FormDialog>

    <FormDialog open={edit !== null} onOpenChange={v => { if (!v) setEdit(null) }} title={s.editTitle} description={edit ? (lang === 'bn' ? edit.row.name.bn : edit.row.name.en) : undefined} error={error} busy={busy} submitLabel={o.save} onSubmit={saveEdit}>
      {edit && <>
        <Field id="e-area" label={s.area}><Input id="e-area" maxLength={60} value={edit.area} onChange={e => setEdit(x => x && { ...x, area: e.target.value })}/></Field>
        {edit.row.age_years < 18 && <Field id="e-guard" label={s.guardian}><Input id="e-guard" minLength={2} maxLength={80} value={edit.guardian_name} onChange={e => setEdit(x => x && { ...x, guardian_name: e.target.value })}/></Field>}
        <Field id="e-phone" label={s.phone} hint={edit.row.has_account ? s.phoneLocked : edit.row.phone_masked ?? undefined}>
          <Input id="e-phone" inputMode="tel" placeholder="01XXXXXXXXX" maxLength={20} disabled={edit.row.has_account} value={edit.phone} onChange={e => setEdit(x => x && { ...x, phone: e.target.value })}/></Field>
      </>}
    </FormDialog>
    {give && <ConfirmDialog tikaId={give} onClose={() => setGive(null)} onDone={() => { setGive(null); load() }}/>}
  </main>
}
