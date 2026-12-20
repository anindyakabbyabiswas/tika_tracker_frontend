import { useCallback, useEffect, useMemo, useState } from 'react'
import { History, Info, Pencil, Plus, Search } from 'lucide-react'
import { Card } from '../components/Shell'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { Field, FormDialog, LoadError, errorText, selectClass } from '../components/roster/RosterKit'
import { useApp } from '../app/AppContext'
import { useAuth } from '../app/AuthContext'
import { api } from '../api/client'
import type { ClinicOffer, ClinicPriceHistoryOut, ClinicVaccineRow, ClinicVaccinesOut, OfferAvailability } from '../api/types'
import { num, t } from '../i18n'

type Filter = 'all' | 'offered' | 'not'
type Form = { availability: OfferAvailability; price: string; admin_fee: string; consultation_fee: string; package_price: string; discount: string; epi_free: boolean; active: boolean }
const MONEY = ['price', 'admin_fee', 'consultation_fee', 'package_price', 'discount'] as const
const toForm = (o: ClinicOffer | null): Form => ({
  availability: o?.availability ?? 'available', epi_free: o?.epi_free ?? false, active: o?.active ?? true,
  ...Object.fromEntries(MONEY.map(k => [k, o?.[k] == null ? '' : String(o[k])])) as Record<typeof MONEY[number], string>,
})

/** Clinic > Vaccines (FR-CVM-01/02, FR-PRC-05/06): link catalogue vaccines to this clinic and set its own price and
 *  fees. Reference prices from research are shown beside them, read-only; the clinic never edits them. */
export function ClinicVaccinesScreen() {
  const { d, lang, notify } = useApp()
  const { account } = useAuth()
  const s = d.offersS, o = d.orgS
  const clinicId = account('clinic')?.clinic_id
  const [data, setData] = useState<ClinicVaccinesOut | null>(null)
  const [failed, setFailed] = useState(false)
  const [q, setQ] = useState('')
  const [filter, setFilter] = useState<Filter>('all')
  const [edit, setEdit] = useState<{ row: ClinicVaccineRow; form: Form } | null>(null)
  const [hist, setHist] = useState<{ row: ClinicVaccineRow; data: ClinicPriceHistoryOut | null } | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  const load = useCallback(async () => {
    if (!clinicId) return
    try { setData(await api<ClinicVaccinesOut>('clinic', `/clinics/${clinicId}/vaccines`)); setFailed(false) } catch { setFailed(true) }
  }, [clinicId])
  useEffect(() => { load() }, [load])

  const name = (r: ClinicVaccineRow) => lang === 'bn' ? r.name.bn : r.name.en
  const tk = (n: number) => `৳${num(n, lang)}`
  const range = (r: ClinicVaccineRow) => r.reference.min == null ? s.none
    : r.reference.min === r.reference.max ? tk(r.reference.min) : `${tk(r.reference.min)}–${tk(r.reference.max ?? r.reference.min)}`
  const rows = useMemo(() => (data?.rows ?? []).filter(r =>
    (filter === 'all' || (filter === 'offered') === Boolean(r.offer?.active)) &&
    `${r.name.en} ${r.name.bn} ${r.code}`.toLowerCase().includes(q.trim().toLowerCase())), [data, q, filter])

  const save = async () => {
    if (!edit || !clinicId) return
    setBusy(true); setError('')
    const f = edit.form
    const body = { availability: f.availability, epi_free: f.epi_free, active: f.active,
      ...Object.fromEntries(MONEY.map(k => [k, f[k].trim() === '' ? null : Number(f[k])])) }
    try {
      await api('clinic', `/clinics/${clinicId}/vaccines/${edit.row.code}`, { method: 'PUT', body: JSON.stringify(body) })
      notify(s.saved); setEdit(null); await load()
    } catch (e) { setError(errorText(e, d.regS.offline)) } finally { setBusy(false) }
  }
  const openHistory = async (row: ClinicVaccineRow) => {
    setHist({ row, data: null })
    try { setHist({ row, data: await api<ClinicPriceHistoryOut>('clinic', `/clinics/${clinicId}/vaccines/${row.code}/history`) }) } catch { setHist(null) }
  }
  const setF = (patch: Partial<Form>) => setEdit(e => e && { ...e, form: { ...e.form, ...patch } })

  return <main className="content clinic-content">
    <div className="clinic-top"><div><div className="eyebrow">{s.eyebrow}</div><h1>{s.title}</h1><p>{s.subtitle}</p></div></div>
    {failed && <LoadError onRetry={load}/>}
    {!data && !failed && <p className="muted-copy">{d.authS.loading}</p>}
    {data && <Card className="overdue-table-card">
      <div className="table-heading flex-wrap gap-3">
        <div className="filter-chips" role="group" aria-label={s.status}>
          {([['all', s.all], ['offered', s.offered], ['not', s.notOffered]] as const).map(([k, label]) =>
            <button key={k} className={filter === k ? 'active' : ''} aria-pressed={filter === k} onClick={() => setFilter(k)}>{label}</button>)}
        </div>
        <label className="relative w-full sm:w-64"><span className="sr-only">{s.search}</span><Search className="pointer-events-none absolute left-2.5 top-2.5 size-4 text-muted-foreground"/>
          <Input value={q} onChange={e => setQ(e.target.value)} placeholder={s.search} className="pl-8"/></label>
      </div>
      <div className="table-wrap"><Table className="price-table">
        <TableHeader><TableRow><TableHead>{s.vaccine}</TableHead><TableHead className="hidden md:table-cell">{s.reference}</TableHead><TableHead>{s.yourPrice}</TableHead><TableHead className="w-28"><span className="sr-only">{s.action}</span></TableHead></TableRow></TableHeader>
        <TableBody>
          {rows.length === 0 && <TableRow><TableCell colSpan={4} className="py-8 text-center text-muted-foreground">{s.noMatch}</TableCell></TableRow>}
          {rows.map(r => <TableRow key={r.code} className={r.offer?.active ? '' : 'row-muted'}>
            <TableCell><b className="text-sm">{name(r)}</b><small className="text-muted-foreground">{r.code}</small></TableCell>
            <TableCell className="hidden md:table-cell">{range(r)}
              {r.reference.observations > 0 && <small className="text-muted-foreground">{t(s.obs, { n: num(r.reference.observations, lang), v: num(r.reference.verified, lang) }, lang)}</small>}</TableCell>
            <TableCell>{!r.offer ? <span className="text-muted-foreground">{s.notOfferedTag}</span> : <>
              <b>{r.offer.epi_free ? s.epiFree : r.offer.price == null ? '—' : tk(r.offer.price)}</b>
              <small className="text-muted-foreground">{[s[r.offer.availability], r.offer.admin_fee != null ? `${s.fee} ${tk(r.offer.admin_fee)}` : null, r.offer.discount ? `−${tk(r.offer.discount)}` : null].filter(Boolean).join(' · ')}</small></>}</TableCell>
            <TableCell><div className="row-actions flex justify-end gap-1">
              {r.offer && <Button size="sm" variant="ghost" aria-label={`${s.history}: ${r.name.en}`} onClick={() => openHistory(r)}><History className="size-4"/></Button>}
              <Button size="sm" variant={r.offer ? 'ghost' : 'outline'} aria-label={`${r.offer ? s.edit : s.offer}: ${r.name.en}`} onClick={() => { setError(''); setEdit({ row: r, form: toForm(r.offer) }) }}>
                {r.offer ? <Pencil className="size-4"/> : <><Plus className="mr-1 size-4"/>{s.offer}</>}</Button></div></TableCell>
          </TableRow>)}
        </TableBody>
      </Table></div>
      <div className="clinic-bottom-note"><Info size={14}/> {data.disclaimer}</div>
    </Card>}

    <FormDialog open={edit !== null} onOpenChange={v => { if (!v) setEdit(null) }} title={edit ? t(s.editTitle, { name: name(edit.row) }, lang) : ''}
      description={edit ? `${s.editSub} ${t(s.refHint, { range: range(edit.row) }, lang)}` : undefined} error={error} busy={busy} submitLabel={s.save} onSubmit={save}>
      {edit && <div className="grid gap-3">
        <Field id="ov-avail" label={s.availability}><select id="ov-avail" className={selectClass} value={edit.form.availability} onChange={e => setF({ availability: e.target.value as OfferAvailability })}>
          {(['available', 'out_of_stock', 'paused'] as const).map(a => <option key={a} value={a}>{s[a]}</option>)}</select></Field>
        <label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={edit.form.epi_free} onChange={e => setF({ epi_free: e.target.checked })}/>{s.epiFreeLabel}</label>
        <div className="grid gap-3 sm:grid-cols-2">
          {([['price', s.price], ['admin_fee', s.adminFee], ['consultation_fee', s.consultFee], ['package_price', s.packagePrice], ['discount', s.discount]] as const).map(([k, label]) =>
            <Field key={k} id={`ov-${k}`} label={label}><Input id={`ov-${k}`} type="number" min={0} step="0.01" inputMode="decimal" value={edit.form[k]} onChange={e => setF({ [k]: e.target.value } as Partial<Form>)}/></Field>)}
        </div>
        <label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={edit.form.active} onChange={e => setF({ active: e.target.checked })}/>{s.activeLabel}</label>
      </div>}
    </FormDialog>

    <FormDialog open={hist !== null} onOpenChange={v => { if (!v) setHist(null) }} title={hist ? `${s.history}: ${name(hist.row)}` : ''} busy={false} submitLabel={s.close} onSubmit={() => setHist(null)}>
      {hist && (!hist.data ? <p className="muted-copy">{d.authS.loading}</p> : hist.data.rows.length === 0 ? <p className="muted-copy">{s.noHistory}</p> :
        <ul className="grid gap-2">{hist.data.rows.map((h, i) => <li key={i} className="rounded-lg border px-3 py-2 text-sm">
          <b>{h.epi_free ? s.epiFree : h.price == null ? '—' : tk(h.price)}</b>
          <small className="block text-muted-foreground">{t(s.changed, { date: new Date(h.changed_at).toLocaleString(lang === 'bn' ? 'bn-BD' : 'en-GB') }, lang)}
            {h.admin_fee != null && ` · ${tk(h.admin_fee)}`}{h.discount ? ` · −${tk(h.discount)}` : ''}</small></li>)}</ul>)}
    </FormDialog>
  </main>
}
