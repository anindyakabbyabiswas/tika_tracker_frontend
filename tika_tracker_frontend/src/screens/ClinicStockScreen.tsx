import { useCallback, useEffect, useMemo, useState } from 'react'
import { AlertTriangle, Ban, CalendarClock, Package, PackagePlus, Trash2 } from 'lucide-react'
import { Card } from '../components/Shell'
import { Kpi } from '../app/ui'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { Field, FormDialog, LoadError, errorText, selectClass } from '../components/roster/RosterKit'
import { useApp } from '../app/AppContext'
import { useAuth } from '../app/AuthContext'
import { api } from '../api/client'
import type { LotState, StockLotRow, StockOut, StockProduct } from '../api/types'
import { num, t } from '../i18n'

const TAG: Record<LotState, string> = { ok: 'good', expiring: 'soon', expired: 'late', recalled: 'late', quarantined: 'muted', empty: 'muted' }
type Receive = { product_id: string; lot_no: string; expires_on: string; quantity: string; supplier: string }

/** Clinic > Stock (FR-INV-01..04): deliveries by lot, balances from append-only transactions, wastage and recall.
 *  Doses given from the dashboard take one vial off the chosen lot (FR-CVM-05). */
export function ClinicStockScreen() {
  const { d, lang, notify } = useApp()
  const { account } = useAuth()
  const s = d.stockS
  const clinicId = account('clinic')?.clinic_id
  const [data, setData] = useState<StockOut | null>(null)
  const [products, setProducts] = useState<StockProduct[]>([])
  const [failed, setFailed] = useState(false)
  const [rec, setRec] = useState<Receive | null>(null)
  const [waste, setWaste] = useState<{ lot: StockLotRow; quantity: string; reason: string } | null>(null)
  const [recall, setRecall] = useState<{ lot: StockLotRow; reason: string } | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  const load = useCallback(async () => {
    if (!clinicId) return
    try { setData(await api<StockOut>('clinic', `/clinics/${clinicId}/stock`)); setFailed(false) } catch { setFailed(true) }
  }, [clinicId])
  useEffect(() => { load() }, [load])
  const openReceive = async () => {
    setError(''); setRec({ product_id: '', lot_no: '', expires_on: '', quantity: '', supplier: '' })
    if (!products.length && clinicId) try { setProducts(await api<StockProduct[]>('clinic', `/clinics/${clinicId}/stock/products`)) } catch { /* the dialog shows an empty list */ }
  }
  const run = async (fn: () => Promise<unknown>, done: string, close: () => void) => {
    setBusy(true); setError('')
    try { await fn(); notify(done); close(); await load() } catch (e) { setError(errorText(e, d.regS.offline)) } finally { setBusy(false) }
  }
  const post = (path: string, body: object) => api('clinic', `/clinics/${clinicId}/stock${path}`, { method: 'POST', body: JSON.stringify(body) })
  const name = (v: { en: string; bn: string }) => lang === 'bn' ? v.bn : v.en
  const usable = useMemo(() => (data?.vaccines ?? []).reduce((n, v) => n + v.usable, 0), [data])
  const low = data?.vaccines.filter(v => v.low) ?? []

  return <main className="content clinic-content">
    <div className="clinic-top"><div><div className="eyebrow">{s.eyebrow}</div><h1>{s.title}</h1><p>{s.subtitle}</p></div>
      <div className="clinic-actions"><Button disabled={!data} onClick={openReceive}><PackagePlus className="mr-2 size-4"/>{s.receive}</Button></div></div>
    {failed && <LoadError onRetry={load}/>}
    {!data && !failed && <p className="muted-copy">{d.authS.loading}</p>}
    {data && <>
      <section className="kpi-grid">
        <Kpi label={s.kUsable} value={num(usable, lang)} delta="" Icon={Package} color="green-bg"/>
        <Kpi label={s.kLow} value={num(low.length, lang)} delta={low.map(v => name(v.vaccine)).join(', ')} Icon={AlertTriangle} color="amber-bg"/>
        <Kpi label={s.kExpiring} value={num(data.expiring_soon, lang)} delta="" Icon={CalendarClock} color="blue-bg"/>
        <Kpi label={s.kExpired} value={num(data.expired_with_stock, lang)} delta="" Icon={Ban} color="red-bg"/>
      </section>
      <Card className="overdue-table-card">
        <div className="table-wrap"><Table className="price-table">
          <TableHeader><TableRow><TableHead>{s.vaccine}</TableHead><TableHead>{s.brandLot}</TableHead><TableHead>{s.expires}</TableHead><TableHead>{s.left}</TableHead><TableHead>{s.state}</TableHead><TableHead className="w-24"><span className="sr-only">{s.state}</span></TableHead></TableRow></TableHeader>
          <TableBody>
            {data.lots.length === 0 && <TableRow><TableCell colSpan={6} className="py-8 text-center text-muted-foreground">{s.empty_list}</TableCell></TableRow>}
            {data.lots.map(l => { const v = data.vaccines.find(x => x.vaccine_code === l.vaccine_code); return <TableRow key={l.id} className={['ok', 'expiring'].includes(l.state) ? '' : 'row-muted'}>
              <TableCell><b className="text-sm">{name(l.vaccine)}</b>{v?.low && l.state === 'ok' && <small className="text-amber-700">{t(s.low, { n: num(v.usable, lang), t: num(v.threshold, lang) }, lang)}</small>}</TableCell>
              <TableCell>{l.brand}<small className="text-muted-foreground">{l.lot_no}</small></TableCell>
              <TableCell>{l.expires_on}</TableCell>
              <TableCell><b>{num(l.balance, lang)}</b></TableCell>
              <TableCell><span className={`status-tag ${TAG[l.state]}`}>{s[l.state]}</span></TableCell>
              <TableCell><div className="row-actions flex justify-end gap-1">
                {l.balance > 0 && l.status !== 'recalled' && <Button size="sm" variant="ghost" aria-label={`${s.waste}: ${l.lot_no}`} title={s.waste} onClick={() => { setError(''); setWaste({ lot: l, quantity: '1', reason: '' }) }}><Trash2 className="size-4"/></Button>}
                {l.status !== 'recalled' && <Button size="sm" variant="ghost" aria-label={`${s.recall}: ${l.lot_no}`} title={s.recall} onClick={() => { setError(''); setRecall({ lot: l, reason: '' }) }}><Ban className="size-4"/></Button>}
              </div></TableCell>
            </TableRow> })}
          </TableBody>
        </Table></div>
      </Card>
    </>}

    <FormDialog open={rec !== null} onOpenChange={v => { if (!v) setRec(null) }} title={s.receiveTitle} description={s.receiveSub} error={error} busy={busy} submitLabel={s.save}
      onSubmit={() => rec && run(() => post('/lots', { product_id: rec.product_id, lot_no: rec.lot_no.trim(), expires_on: rec.expires_on, quantity: Number(rec.quantity), supplier: rec.supplier.trim() || null }), s.received, () => setRec(null))}>
      {rec && <div className="grid gap-3">
        <Field id="rc-product" label={s.product}><select id="rc-product" required className={selectClass} value={rec.product_id} onChange={e => setRec({ ...rec, product_id: e.target.value })}>
          <option value="" disabled>—</option>
          {products.map(p => <option key={p.id} value={p.id}>{name(p.vaccine)} · {p.brand}</option>)}</select></Field>
        <div className="grid gap-3 sm:grid-cols-2">
          <Field id="rc-lot" label={s.lotNo}><Input id="rc-lot" required maxLength={40} value={rec.lot_no} onChange={e => setRec({ ...rec, lot_no: e.target.value })}/></Field>
          <Field id="rc-exp" label={s.expiry}><Input id="rc-exp" required type="date" min={data?.today} value={rec.expires_on} onChange={e => setRec({ ...rec, expires_on: e.target.value })}/></Field>
          <Field id="rc-qty" label={s.quantity}><Input id="rc-qty" required type="number" min={1} max={10000} inputMode="numeric" value={rec.quantity} onChange={e => setRec({ ...rec, quantity: e.target.value })}/></Field>
          <Field id="rc-sup" label={s.supplier}><Input id="rc-sup" maxLength={120} value={rec.supplier} onChange={e => setRec({ ...rec, supplier: e.target.value })}/></Field>
        </div></div>}
    </FormDialog>

    <FormDialog open={waste !== null} onOpenChange={v => { if (!v) setWaste(null) }} title={waste ? t(s.wasteTitle, { lot: waste.lot.lot_no }, lang) : ''} description={s.wasteSub} error={error} busy={busy} submitLabel={s.waste}
      onSubmit={() => waste && run(() => post(`/lots/${waste.lot.id}/waste`, { quantity: Number(waste.quantity), reason: waste.reason.trim() }), s.wasted, () => setWaste(null))}>
      {waste && <div className="grid gap-3 sm:grid-cols-2">
        <Field id="ws-qty" label={s.quantity}><Input id="ws-qty" required type="number" min={1} max={waste.lot.balance} value={waste.quantity} onChange={e => setWaste({ ...waste, quantity: e.target.value })}/></Field>
        <Field id="ws-reason" label={s.reason}><Input id="ws-reason" required minLength={3} maxLength={300} value={waste.reason} onChange={e => setWaste({ ...waste, reason: e.target.value })}/></Field></div>}
    </FormDialog>

    <FormDialog open={recall !== null} onOpenChange={v => { if (!v) setRecall(null) }} title={recall ? t(s.recallTitle, { lot: recall.lot.lot_no }, lang) : ''} description={s.recallSub} error={error} busy={busy} submitLabel={s.recall}
      onSubmit={() => recall && run(() => post(`/lots/${recall.lot.id}/recall`, { reason: recall.reason.trim() }), s.recalledDone, () => setRecall(null))}>
      {recall && <Field id="rl-reason" label={s.reason}><Input id="rl-reason" required minLength={3} maxLength={300} value={recall.reason} onChange={e => setRecall({ ...recall, reason: e.target.value })}/></Field>}
    </FormDialog>
  </main>
}
