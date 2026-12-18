import { useCallback, useEffect, useRef, useState } from 'react'
import { BadgeCheck, CreditCard, Receipt, ShieldCheck, WifiOff } from 'lucide-react'
import { Card } from '../components/Shell'
import { useApp } from '../app/AppContext'
import { api, ApiError, type Session } from '../api/client'
import type { BillingMe, InvoiceOut, PayMethod, PlanOut, SubState, SubscriptionOut } from '../api/types'
import { t, type Dictionary, type Language } from '../i18n'

/** Demo payers (synthetic seed accounts). Mugda General is the clinic that pays by bank draft in UC-6. */
const PAYERS: { session: Session; name: string }[] = [
  { session: 'clinic2', name: 'Mugda General Hospital' }, { session: 'clinic', name: 'Mugda Ward 7 Clinic' },
  { session: 'agency', name: 'Baitul Safar Hajj & Umrah' }, { session: 'family', name: 'Rina Akter · family' },
]
const METHODS: PayMethod[] = ['bank_draft', 'bank_transfer', 'cheque', 'mobile_wallet']

export const stateTag: Record<SubState, string> = { active: 'good', trial: 'today', pending_payment: 'soon', past_due: 'late', suspended: 'late', cancelled: '' }

export function price(p: PlanOut, d: Dictionary, lang: Language) {
  const unit = p.unit === 'month' ? d.money.perMonth : p.unit === 'worker_month' ? d.money.perWorker : d.money.perTraveller
  return t(d.money.taka, { n: p.price }, lang) + unit
}
export const dateText = (iso: string | null, lang: Language) =>
  iso ? new Date(iso.length === 10 ? `${iso}T00:00:00` : iso).toLocaleDateString(lang === 'bn' ? 'bn-BD' : 'en-GB', { day: 'numeric', month: 'short', year: 'numeric' }) : ''

export function PlanBadge({ sub }: { sub: SubscriptionOut }) {
  const { d, lang } = useApp()
  const ends = sub.grant_ends_at ?? sub.period_end
  return <span className="plan-badge"><b>{d.planName[sub.plan_code]}</b> <span className={`status-tag ${stateTag[sub.state]}`}>{d.subState[sub.state]}</span>
    <small>{d.subSource[sub.source]}{sub.grant_reason ? ` · ${d.grantReason[sub.grant_reason]}` : ''}{ends ? ` · ${t(d.billS.until, { date: dateText(ends, lang) }, lang)}` : ''}</small></span>
}

/** FR-BIL-03 payer side: see the plan, ask for an invoice, pay outside the app, then submit the reference ID. */
export function BillingScreen() {
  const { d, lang, notify } = useApp()
  const s = d.billS
  const [who, setWho] = useState<Session>('clinic2')
  const [me, setMe] = useState<BillingMe | null>(null)
  const [failed, setFailed] = useState(false)
  const [busy, setBusy] = useState<string | null>(null)

  const seq = useRef(0)
  const load = useCallback(async () => {   // only the latest answer counts: switching payer never shows the previous one
    const n = ++seq.current
    try { const r = await api<BillingMe>(who, '/billing/me'); if (n === seq.current) { setMe(r); setFailed(false) } } catch { if (n === seq.current) setFailed(true) }
  }, [who])
  useEffect(() => { setMe(null); load() }, [load])

  const ask = async (plan: PlanOut) => {
    setBusy(plan.code)
    try { await api<InvoiceOut>(who, '/billing/invoices', { method: 'POST', body: JSON.stringify({ plan_code: plan.code }) }); await load() }
    catch (e) { notify(e instanceof ApiError ? e.message : s.loadFailed) } finally { setBusy(null) }
  }

  const due = me?.invoices.find(i => i.status === 'open' || i.status === 'pending_verification')
  const approved = !me || me.owner_kind === 'person' || me.org_status === 'approved'
  const live = me?.plan && me.plan.state !== 'pending_payment' ? me.plan : null

  return <main className="content clinic-content">
    <div className="clinic-top"><div><div className="eyebrow">{s.eyebrow}</div><h1>{s.title}</h1><p>{s.subtitle}</p></div>
      <label className="acting-as"><span>{s.actingAs}</span><select className="input" value={who} onChange={e => setWho(e.target.value as Session)}>{PAYERS.map(p => <option key={p.session} value={p.session}>{p.name}</option>)}</select></label></div>
    {failed && <div className="review-warning offline" role="status"><WifiOff size={16}/> {s.loadFailed} <button className="link-button" onClick={load}>{s.retry}</button></div>}
    {me && <div className="billing-grid">
      <div className="billing-main">
        <Card className="billing-card"><div className="eyebrow">{s.current} · {me.owner_name}</div>
          {live ? <PlanBadge sub={live}/> : <div className="plan-badge"><b>{s.none}</b><small>{s.noneSub}</small></div>}
          {!approved && <div className="review-warning offline" role="status">{s.notApproved}</div>}
        </Card>
        {due ? <InvoiceCard who={who} inv={due} onDone={load}/> : approved && me.plans.some(p => p.code !== live?.plan_code) && <Card className="billing-card"><div className="eyebrow">{s.choose}</div>
          <div className="plan-options">{me.plans.filter(p => p.code !== live?.plan_code).map(p => <div className="plan-option" key={p.code}><span><b>{d.planName[p.code]}</b><small>{price(p, d, lang)}</small></span>
            <button className="btn primary" disabled={busy !== null} onClick={() => ask(p)}><CreditCard size={15}/> {busy === p.code ? s.getting : t(s.get, { plan: d.planName[p.code] }, lang)}</button></div>)}</div></Card>}
      </div>
      <Card className="billing-card"><div className="eyebrow">{s.history}</div>
        {me.invoices.length === 0 && <p className="muted-copy">—</p>}
        {me.invoices.map(i => <div className="invoice-row" key={i.id}><Receipt size={15}/><span><b>{i.number}</b><small>{d.planName[i.plan_code]} · {t(d.money.taka, { n: i.amount }, lang)} · {dateText(i.created_at, lang)}</small>
          {i.payments.map(p => <small key={p.id}>{d.payMethod[p.method]} · {p.reference_id} · {d.payStatus[p.status]}{p.status === 'rejected' && p.reason ? ` (${p.reason})` : ''}</small>)}</span>
          <span className={`status-tag ${i.status === 'paid' ? 'good' : i.status === 'pending_verification' ? 'today' : 'soon'}`}>{d.invStatus[i.status]}</span></div>)}
        <p className="privacy-line"><ShieldCheck size={14}/> {s.privacy}</p>
      </Card>
    </div>}
  </main>
}

function InvoiceCard({ who, inv, onDone }: { who: Session; inv: InvoiceOut; onDone: () => void }) {
  const { d, lang, notify } = useApp()
  const s = d.billS
  const today = new Date().toISOString().slice(0, 10)
  const [method, setMethod] = useState<PayMethod>('bank_draft')
  const [ref, setRef] = useState('')
  const [amount, setAmount] = useState(String(inv.amount))
  const [paidOn, setPaidOn] = useState(today)
  const [slip, setSlip] = useState<File | null>(null)
  const [err, setErr] = useState<string | null>(null)
  const [sending, setSending] = useState(false)
  const rejected = inv.payments.find(p => p.status === 'rejected')

  const submit = async () => {
    const fd = new FormData()
    fd.append('invoice_id', inv.id); fd.append('method', method); fd.append('reference_id', ref.trim()); fd.append('amount', amount.trim()); fd.append('paid_on', paidOn)
    if (slip) fd.append('slip', slip)
    setSending(true); setErr(null)
    try { await api<InvoiceOut>(who, '/billing/manual-payments', { method: 'POST', body: fd }); notify(s.submitted); onDone() }
    catch (e) { setErr(e instanceof ApiError ? e.message : s.loadFailed) } finally { setSending(false) }
  }

  return <Card className="billing-card"><div className="eyebrow">{t(s.invoice, { n: inv.number }, lang)}</div>
    <div className="amount-due"><span>{s.amountDue}</span><b>{t(d.money.taka, { n: inv.amount }, lang)}</b><small>{d.planName[inv.plan_code]}</small></div>
    {inv.status === 'pending_verification' ? <div className="review-warning" role="status"><BadgeCheck size={16}/> {s.waiting}</div> : <form onSubmit={e => { e.preventDefault(); submit() }}>
      <p className="muted-copy">{s.howTo}</p>
      {rejected && <div className="review-warning error" role="status">{t(s.rejectedBecause, { reason: rejected.reason ?? '' }, lang)}</div>}
      <label className="field-label" htmlFor="pay-method">{s.method}</label>
      <select id="pay-method" className="input" value={method} onChange={e => setMethod(e.target.value as PayMethod)}>{METHODS.map(m => <option key={m} value={m}>{d.payMethod[m]}</option>)}</select>
      <label className="field-label" htmlFor="pay-ref">{s.reference}</label>
      <input id="pay-ref" className="input" required minLength={3} maxLength={60} autoComplete="off" placeholder={s.referenceHint} value={ref} onChange={e => setRef(e.target.value)}/>
      <div className="two-fields"><span><label className="field-label" htmlFor="pay-amount">{s.amount}</label><input id="pay-amount" className="input" inputMode="decimal" required value={amount} onChange={e => setAmount(e.target.value)}/></span>
        <span><label className="field-label" htmlFor="pay-date">{s.paidOn}</label><input id="pay-date" className="input" type="date" required max={today} value={paidOn} onChange={e => setPaidOn(e.target.value)}/></span></div>
      <label className="field-label" htmlFor="pay-slip">{s.slip}</label>
      <input id="pay-slip" className="input file-input" type="file" accept="image/jpeg,image/png,application/pdf" onChange={e => setSlip(e.target.files?.[0] ?? null)}/>
      {err && <div className="review-warning error" role="alert">{err}</div>}
      <button className="btn primary full" disabled={sending || ref.trim().length < 3}>{sending ? s.submitting : s.submit}</button>
    </form>}
  </Card>
}
