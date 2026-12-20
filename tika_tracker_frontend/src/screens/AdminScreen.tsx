import { useCallback, useEffect, useRef, useState, type ReactNode } from 'react'
import { Banknote, BookOpenCheck, Building2, CheckCircle2, FileText, Gift, Hourglass, Megaphone, MessageCircleQuestion, Plus, RotateCcw, Search, Send, ShieldCheck, Syringe, Tags, WifiOff, X } from 'lucide-react'
import { Card } from '../components/Shell'
import { Kpi } from '../app/ui'
import { useApp } from '../app/AppContext'
import { useAuth } from '../app/AuthContext'
import { api, apiBlob, ApiError, type Session } from '../api/client'
import type { CatalogueChangeRow, CatalogueReviewList, CatalogueReviewRow, VaccineDetail, AdminOverview, AdminRole, CampaignArea, CampaignCreated, CampaignOut, CampaignPreview, CampaignStatus, Vaccine, GrantReason, InvoiceOut, OrgOut, OrgStatus, PayMethod, PaymentRow, PersonFound, PlanCode, PlanOut, SubState, SubscriptionOut, ManualResearchStatus, PriceAvailability, PriceObservation, PriceSourceOut, PriceType, PriceVerification, PricingOverview, ResearchStatus, VaccinePrices } from '../api/types'
import { num, t, type Language as Lang } from '../i18n'
import { dateText, PlanBadge, price, stateTag } from './BillingScreen'

type Tab = 'overview' | 'orgs' | 'people' | 'plans' | 'payments' | 'campaigns' | 'pricing' | 'catalogue'
/** FR-ADM-01: each role sees only its own screens (the API enforces the same split). */
const TABS: Record<AdminRole, Tab[]> = {
  super_admin: ['overview', 'orgs', 'people', 'plans', 'payments', 'campaigns', 'pricing', 'catalogue'], verification_officer: ['overview', 'orgs', 'people'],
  finance_officer: ['overview', 'people', 'plans', 'payments', 'pricing'], content_reviewer: ['overview', 'campaigns', 'pricing', 'catalogue'],
}
const ORG_PLAN: Record<OrgOut['type'], PlanCode> = { clinic: 'clinic', employer: 'employer', agency: 'pilgrimage' }
const REASONS: GrantReason[] = ['pilot', 'demo', 'ngo_sponsor', 'telco_sponsor', 'hardship', 'partner']
const METHODS: PayMethod[] = ['bank_draft', 'bank_transfer', 'cheque', 'mobile_wallet']

export function AdminScreen() {
  const { d } = useApp()
  const s = d.adminS
  // FR-ADM-01: the role comes from the signed-in admin account; the API checks it again on every call.
  const role: AdminRole = useAuth().account('admin')?.admin_role ?? 'content_reviewer'
  const [tab, setTab] = useState<Tab>('overview')
  const who: Session = 'admin'
  const tabs = TABS[role]
  const current = tabs.includes(tab) ? tab : 'overview'
  return <main className="content clinic-content">
    <div className="clinic-top"><div><div className="eyebrow">{s.eyebrow}</div><h1>{s.title}</h1><p>{s.role}: {s.roles[role]}</p></div></div>
    <nav className="filter-chips admin-tabs" aria-label={s.eyebrow}>{tabs.map(x => <button key={x} className={current === x ? 'active' : ''} aria-pressed={current === x} onClick={() => setTab(x)}>{s.tabs[x]}</button>)}</nav>
    {current === 'overview' && <OverviewTab who={who} canReset={role === 'super_admin'}/>}
    {current === 'orgs' && <OrgsTab who={who}/>}
    {current === 'people' && <PeopleTab who={who} canGrant={role === 'super_admin' || role === 'finance_officer'}/>}
    {current === 'plans' && <PlansTab who={who}/>}
    {current === 'payments' && <PaymentsTab who={who}/>}
    {current === 'campaigns' && <CampaignsTab who={who}/>}
    {current === 'pricing' && <PricingTab who={who}/>}
    {current === 'catalogue' && <CatalogueTab who={who}/>}
  </main>
}

/** Opens a licence or slip in a new tab; the object URL is freed once the tab has loaded it. */
async function openFile(who: Session, path: string) {
  const url = URL.createObjectURL(await apiBlob(who, path))
  window.open(url, '_blank', 'noopener')
  setTimeout(() => URL.revokeObjectURL(url), 60_000)
}

/** Loads one admin resource for a session; reload after each action. Only the latest request may set the data,
 *  so switching role or filter quickly never shows an older answer. */
function useLoad<T>(who: Session, path: string | null) {
  const [data, setData] = useState<T | null>(null)
  const [failed, setFailed] = useState(false)
  const seq = useRef(0)
  const load = useCallback(async () => {
    if (!path) return
    const n = ++seq.current
    try { const r = await api<T>(who, path); if (n === seq.current) { setData(r); setFailed(false) } } catch { if (n === seq.current) setFailed(true) }
  }, [who, path])
  useEffect(() => { load() }, [load])
  return { data, failed, load }
}

function Failed({ onRetry }: { onRetry: () => void }) {
  const { d } = useApp()
  return <div className="review-warning offline" role="status"><WifiOff size={16}/> {d.adminS.loadFailed} <button className="link-button" onClick={onRetry}>{d.adminS.retry}</button></div>
}

/** Runs an admin action with a toast; API errors show their own message. */
function useAct() {
  const { notify, d } = useApp()
  const [busy, setBusy] = useState(false)
  const run = async (fn: () => Promise<unknown>, ok: string, after?: () => void) => {
    setBusy(true)
    try { await fn(); notify(ok); after?.() } catch (e) { notify(e instanceof ApiError ? e.message : d.adminS.loadFailed) } finally { setBusy(false) }
  }
  return { busy, run }
}

function OverviewTab({ who, canReset }: { who: Session; canReset: boolean }) {
  const { d, lang } = useApp()
  const s = d.adminS
  const { data: o, failed, load } = useLoad<AdminOverview>(who, '/admin/overview')
  const { busy, run } = useAct()
  const [armed, setArmed] = useState(false)
  useEffect(() => setArmed(false), [canReset])
  if (failed) return <Failed onRetry={load}/>
  if (!o) return <p className="muted-copy">…</p>
  const orgs = Object.values(o.active_orgs).reduce((a, b) => a + b, 0)
  const byType = Object.entries(o.active_orgs).map(([k, v]) => `${num(v, lang)} ${s.orgType[k as OrgOut['type']] ?? k}`).join(' · ')
  return <div className="kpi-grid admin-kpis">
    <Kpi label={s.kPending} value={num(o.pending_orgs, lang)} delta={t(s.kInfo, { n: o.info_requested_orgs }, lang)} Icon={Hourglass} color="red-bg"/>
    <Kpi label={s.kOrgs} value={num(orgs, lang)} delta={byType} Icon={Building2} color="blue-bg"/>
    <Kpi label={s.kPaying} value={num(o.paying, lang)} delta={`${s.kMrr}: ${t(d.money.taka, { n: o.mrr }, lang)}`} Icon={Banknote} color="green-bg"/>
    <Kpi label={s.kGranted} value={num(o.granted, lang)} delta={t(s.kGrantedSub, { n: o.trials, e: o.grants_ending_7d }, lang)} Icon={Gift} color="blue-bg"/>
    <Kpi label={s.kWaiting} value={num(o.payments_waiting, lang)} delta={t(s.kRejected, { n: o.payments_rejected }, lang)} Icon={CheckCircle2} color="red-bg"/>
    <Kpi label={s.kSms} value={num(o.sms_sent_30d, lang)} delta={t(s.kSmsCost, { n: o.sms_cost_30d }, lang)} Icon={Send} color="green-bg"/>
    <Kpi label={s.kHandoffs} value={num(o.open_handoffs, lang)} delta={s.kHandoffsSub} Icon={MessageCircleQuestion} color="blue-bg"/>
    {canReset && <div className="demo-reset">
      <button className="btn soft" disabled={busy} onClick={() => armed
        ? (setArmed(false), run(() => api(who, '/admin/demo/reset-uc6', { method: 'POST' }), s.resetUc6Done, load))
        : setArmed(true)}><RotateCcw size={15}/> {armed ? s.resetUc6Confirm : s.resetUc6}</button>
      <small>{s.resetUc6Hint}</small></div>}
  </div>
}

// ---------- organisations (FR-ADM-02/03/04, FR-BIL-11) ----------

const orgTag: Record<OrgStatus, string> = { pending: 'soon', info_requested: 'today', approved: 'good', rejected: 'late', suspended: 'late' }

function OrgsTab({ who }: { who: Session }) {
  const { d, lang } = useApp()
  const s = d.adminS
  const [filter, setFilter] = useState<OrgStatus | 'all'>('pending')
  const [openId, setOpenId] = useState<string | null>(null)
  const list = useLoad<OrgOut[]>(who, filter === 'all' ? '/admin/orgs' : `/admin/orgs?status=${filter}`)
  const detail = useLoad<OrgOut>(who, openId ? `/admin/orgs/${openId}` : null)
  return <div className="admin-grid">
    <Card className="billing-card"><div className="filter-chips" role="group">{(['pending', 'info_requested', 'approved', 'all'] as const).map(f => <button key={f} className={filter === f ? 'active' : ''} aria-pressed={filter === f} onClick={() => setFilter(f)}>{f === 'all' ? s.all : s.orgStatus[f]}</button>)}</div>
      {list.failed && <Failed onRetry={list.load}/>}
      {list.data?.length === 0 && <p className="muted-copy">{s.queueEmpty}</p>}
      {list.data?.map(o => <button key={o.id} className={`org-row ${openId === o.id ? 'active' : ''}`} onClick={() => setOpenId(o.id)}>
        <span><b>{o.name}</b><small>{s.orgType[o.type]} · {t(s.applied, { date: dateText(o.created_at, lang) }, lang)}</small></span>
        <span className={`status-tag ${orgTag[o.status]}`}>{s.orgStatus[o.status]}</span></button>)}
    </Card>
    {detail.data && openId ? <OrgDetail who={who} org={detail.data} onChanged={() => { detail.load(); list.load() }}/> : <Card className="billing-card"><p className="muted-copy">{s.pickOrg}</p></Card>}
  </div>
}

function OrgDetail({ who, org, onChanged }: { who: Session; org: OrgOut; onChanged: () => void }) {
  const { d, lang, notify } = useApp()
  const s = d.adminS
  const { busy, run } = useAct()
  const [mode, setMode] = useState<'none' | 'complimentary' | 'trial'>('complimentary')
  const [days, setDays] = useState('30')
  const [reason, setReason] = useState('')
  const decide = (decision: string, extra: object = {}) => {
    if (['reject', 'request_info', 'suspend'].includes(decision) && reason.trim().length < 3) { notify(s.reasonNeeded); return }
    run(() => api(who, `/admin/orgs/${org.id}/decision`, { method: 'POST', body: JSON.stringify({ decision, reason: reason.trim() || null, ...extra }) }), s.decided, () => { setReason(''); onChanged() })
  }
  const approve = () => decide('approve', mode === 'none' ? {} : { plan: { plan_code: ORG_PLAN[org.type], mode, days: Number(days) || null } })
  const openDoc = async (id: string) => {
    try { await openFile(who, `/admin/orgs/${org.id}/documents/${id}`) } catch { notify(s.loadFailed) }
  }
  const undecided = org.status === 'pending' || org.status === 'info_requested'
  return <Card className="billing-card"><div className="eyebrow">{s.orgType[org.type]} · <span className={`status-tag ${orgTag[org.status]}`}>{s.orgStatus[org.status]}</span></div>
    <h2 className="admin-h2">{org.name}</h2>
    <dl className="facts"><dt>{s.contact}</dt><dd>{org.contact_name} · {org.contact_phone_masked ?? '—'}</dd><dt>{s.licence}</dt><dd>{org.licence_no ?? '—'}</dd><dt>{d.billS.current}</dt><dd>{org.plan ? <PlanBadge sub={org.plan}/> : '—'}</dd></dl>
    {org.documents.map(doc => <button key={doc.id} className="btn outline doc-button" onClick={() => openDoc(doc.id)}><FileText size={15}/> {s.openDoc} · {doc.file_name}</button>)}
    {undecided && <div className="decision-box"><label className="field-label" htmlFor="ap-mode">{s.approveWith}</label>
      <div className="two-fields"><select id="ap-mode" className="input" value={mode} onChange={e => setMode(e.target.value as typeof mode)}><option value="complimentary">{s.planFree} · {d.planName[ORG_PLAN[org.type]]}</option><option value="trial">{s.planTrial} · {d.planName[ORG_PLAN[org.type]]}</option><option value="none">{s.planNone}</option></select>
        {mode !== 'none' && <label className="days-field"><input aria-label={s.days} className="input" type="number" min={1} max={365} value={days} onChange={e => setDays(e.target.value)}/><span>{s.days}</span></label>}</div>
      <button className="btn primary full" disabled={busy} onClick={approve}><CheckCircle2 size={15}/> {s.approve}</button></div>}
    <label className="field-label" htmlFor="org-reason">{s.reason}</label>
    <textarea id="org-reason" className="input reason-input" maxLength={300} value={reason} onChange={e => setReason(e.target.value)}/>
    <div className="modal-actions">
      {undecided && <button className="btn outline" disabled={busy} onClick={() => decide('reject')}>{s.reject}</button>}
      {org.status === 'pending' && <button className="btn outline" disabled={busy} onClick={() => decide('request_info')}>{s.requestInfo}</button>}
      {org.status === 'approved' && <button className="btn outline" disabled={busy} onClick={() => decide('suspend')}>{s.suspend}</button>}
      {org.status === 'suspended' && <button className="btn outline" disabled={busy} onClick={() => decide('reactivate')}>{s.reactivate}</button>}
    </div>
    {org.decisions.length > 0 && <><div className="eyebrow history-title">{s.history}</div>{org.decisions.map((x, i) => <small className="decision-line" key={i}>{dateText(x.at, lang)} · {x.decision.replace('_', ' ')}{x.reason ? ` · ${x.reason}` : ''}</small>)}</>}
  </Card>
}

// ---------- people (FR-ADM-05 search) and grants (FR-BIL-10) ----------

function PeopleTab({ who, canGrant }: { who: Session; canGrant: boolean }) {
  const { d, lang, notify } = useApp()
  const s = d.adminS
  const [q, setQ] = useState('')
  const [found, setFound] = useState<PersonFound[] | null>(null)
  const [grantFor, setGrantFor] = useState<PersonFound | null>(null)
  const find = async () => {
    try { setFound(await api<PersonFound[]>(who, `/admin/people?query=${encodeURIComponent(q.trim())}`)) } catch (e) { notify(e instanceof ApiError ? e.message : s.loadFailed) }
  }
  return <Card className="billing-card"><form className="search-row" onSubmit={e => { e.preventDefault(); find() }}><div className="search-field wide"><Search size={15}/><input aria-label={s.search} placeholder={s.search} value={q} onChange={e => setQ(e.target.value)}/></div><button className="btn primary" disabled={q.trim().length < 3}>{s.find}</button></form>
    <p className="privacy-line"><ShieldCheck size={14}/> {s.noDoses}</p>
    {found?.length === 0 && <p className="muted-copy">{s.noOne}</p>}
    {found?.map(p => <div className="person-found" key={p.tika_id}><span><b>{p.name[lang]}</b><small>{p.tika_id} · {t(s.bornIn, { y: p.birth_year }, lang)} · {p.has_account ? s.account : s.noAccount} · {t(s.links, { n: p.family_links }, lang)} · {t(s.consents, { n: p.consents }, lang)}</small>
      {p.plan ? <PlanBadge sub={p.plan}/> : <small>{d.billS.none}</small>}</span>
      {canGrant && p.plan?.plan_code !== 'family_plus' && <button className="btn outline" onClick={() => setGrantFor(p)}><Gift size={15}/> {s.upgrade}</button>}</div>)}
    {grantFor && <GrantDialog who={who} title={grantFor.name[lang]} body={{ tika_id: grantFor.tika_id }} plan="family_plus" onClose={() => setGrantFor(null)} onDone={() => { setGrantFor(null); find() }}/>}
  </Card>
}

function Dialog({ onClose, children }: { onClose: () => void; children: ReactNode }) {
  useEffect(() => { const k = (e: KeyboardEvent) => { if (e.key === 'Escape') onClose() }; window.addEventListener('keydown', k); return () => window.removeEventListener('keydown', k) }, [onClose])
  return <div className="modal-backdrop" onMouseDown={e => { if (e.target === e.currentTarget) onClose() }}><div className="modal" role="dialog" aria-modal="true">
    <button className="modal-close" onClick={onClose} aria-label="Close"><X size={18}/></button>{children}</div></div>
}

function GrantDialog({ who, title, body, plan, onClose, onDone }: { who: Session; title: string; body: object; plan: PlanCode; onClose: () => void; onDone: () => void }) {
  const { d } = useApp()
  const s = d.adminS
  const { busy, run } = useAct()
  const [reason, setReason] = useState<GrantReason>('pilot')
  const [ends, setEnds] = useState('')
  return <Dialog onClose={onClose}><div className="modal-icon green-bg"><Gift size={21}/></div><div className="eyebrow">{s.grantTitle}</div><h2>{title}</h2>
    <p>{s.plan}: <b>{d.planName[plan]}</b></p>
    <label className="field-label" htmlFor="gr-reason">{s.grantReasonL}</label>
    <select id="gr-reason" className="input" value={reason} onChange={e => setReason(e.target.value as GrantReason)}>{REASONS.map(r => <option key={r} value={r}>{d.grantReason[r]}</option>)}</select>
    <label className="field-label" htmlFor="gr-ends">{s.endsAt}</label>
    <input id="gr-ends" className="input" type="date" value={ends} onChange={e => setEnds(e.target.value)}/>
    <div className="modal-actions"><button className="btn outline" onClick={onClose}>{s.cancel}</button>
      <button className="btn primary" disabled={busy} onClick={() => run(() => api(who, '/admin/subscriptions/grant', { method: 'POST', body: JSON.stringify({ ...body, plan_code: plan, reason, ends_at: ends || null }) }), s.granted, onDone)}>{s.grant}</button></div>
  </Dialog>
}

function ReasonDialog({ title, action, onClose, onSubmit, children }: { title: string; action: string; onClose: () => void; onSubmit: (reason: string) => void; children?: ReactNode }) {
  const { d } = useApp()
  const [reason, setReason] = useState('')
  return <Dialog onClose={onClose}><h2>{title}</h2>{children}
    <label className="field-label" htmlFor="rs-text">{d.adminS.reason}</label>
    <textarea id="rs-text" className="input reason-input" maxLength={300} value={reason} onChange={e => setReason(e.target.value)}/>
    <div className="modal-actions"><button className="btn outline" onClick={onClose}>{d.adminS.cancel}</button><button className="btn primary" disabled={reason.trim().length < 3} onClick={() => onSubmit(reason.trim())}>{action}</button></div>
  </Dialog>
}

// ---------- plans and grants (FR-BIL-01/02/10) ----------

function PlansTab({ who }: { who: Session }) {
  const { d, lang } = useApp()
  const s = d.adminS
  const plans = useLoad<PlanOut[]>(who, '/admin/plans')
  const subs = useLoad<SubscriptionOut[]>(who, '/admin/subscriptions')
  const orgs = useLoad<OrgOut[]>(who, '/admin/orgs?status=approved')
  const { busy, run } = useAct()
  const [prices, setPrices] = useState<Record<string, string>>({})
  const [orgPick, setOrgPick] = useState('')
  const [granting, setGranting] = useState<OrgOut | null>(null)
  const [revoking, setRevoking] = useState<SubscriptionOut | null>(null)
  const [stateFor, setStateFor] = useState<{ sub: SubscriptionOut; state: SubState } | null>(null)
  const reload = () => { subs.load(); orgs.load() }
  return <div className="admin-stack">
    <Card className="billing-card"><div className="eyebrow">{s.catalogue}</div>{plans.failed && <Failed onRetry={plans.load}/>}
      <div className="table-wrap"><table className="clinic-table"><tbody>{plans.data?.filter(p => p.active).map(p => <tr key={p.code}><td><b>{d.planName[p.code]}</b><small>{t(s.version, { n: p.version }, lang)}</small></td><td>{price(p, d, lang)}</td>
        <td><form className="price-form" onSubmit={e => { e.preventDefault(); run(() => api(who, `/admin/plans/${p.code}`, { method: 'PUT', body: JSON.stringify({ price: prices[p.code] }) }), s.priceSaved, () => { setPrices(x => ({ ...x, [p.code]: '' })); plans.load() }) }}>
          <input className="input" aria-label={s.editPrice} placeholder={s.editPrice} inputMode="decimal" value={prices[p.code] ?? ''} onChange={e => setPrices(x => ({ ...x, [p.code]: e.target.value }))}/><button className="table-action" disabled={busy || !prices[p.code]}>{s.savePrice}</button></form></td></tr>)}</tbody></table></div></Card>
    <Card className="billing-card"><div className="eyebrow">{s.grantOrg}</div>
      <div className="search-row"><select className="input" aria-label={s.chooseOrg} value={orgPick} onChange={e => setOrgPick(e.target.value)}><option value="">{s.chooseOrg}</option>{orgs.data?.map(o => <option key={o.id} value={o.id}>{o.name}{o.plan ? ` · ${d.planName[o.plan.plan_code]} (${d.subState[o.plan.state]})` : ''}</option>)}</select>
        <button className="btn primary" disabled={!orgPick} onClick={() => setGranting(orgs.data?.find(o => o.id === orgPick) ?? null)}><Gift size={15}/> {s.grant}</button></div></Card>
    <Card className="billing-card"><div className="eyebrow">{s.live}</div>{subs.failed && <Failed onRetry={subs.load}/>}
      <div className="table-wrap"><table className="clinic-table"><thead><tr><th>{s.owner}</th><th>{s.plan}</th><th>{s.state}</th><th>{s.source}</th><th>{s.ends}</th><th></th></tr></thead><tbody>
        {subs.data?.map(x => <tr key={x.id}><td><b>{x.owner_name}</b><small>{x.owner_kind === 'person' ? x.owner_ref : ''}</small></td><td>{d.planName[x.plan_code]}</td><td><span className={`status-tag ${stateTag[x.state]}`}>{d.subState[x.state]}</span></td>
          <td>{d.subSource[x.source]}{x.grant_reason ? ` · ${d.grantReason[x.grant_reason]}` : ''}</td><td>{dateText(x.grant_ends_at ?? x.period_end, lang) || '—'}</td>
          <td className="row-actions"><select className="input mini" aria-label={s.setState} value="" onChange={e => e.target.value && setStateFor({ sub: x, state: e.target.value as SubState })}><option value="">{s.setState}</option>{(['active', 'past_due', 'suspended'] as SubState[]).filter(v => v !== x.state).map(v => <option key={v} value={v}>{d.subState[v]}</option>)}</select>
            <button className="table-action" onClick={() => setRevoking(x)}>{s.revoke}</button></td></tr>)}</tbody></table></div></Card>
    {granting && <GrantDialog who={who} title={granting.name} body={{ org_id: granting.id }} plan={ORG_PLAN[granting.type]} onClose={() => setGranting(null)} onDone={() => { setGranting(null); setOrgPick(''); reload() }}/>}
    {revoking && <ReasonDialog title={`${s.revoke} · ${revoking.owner_name}`} action={s.revoke} onClose={() => setRevoking(null)} onSubmit={reason => run(() => api(who, `/admin/subscriptions/${revoking.id}/revoke`, { method: 'POST', body: JSON.stringify({ reason }) }), s.revoked, () => { setRevoking(null); reload() })}/>}
    {stateFor && <ReasonDialog title={`${s.setState}: ${d.subState[stateFor.state]} · ${stateFor.sub.owner_name}`} action={s.setState} onClose={() => setStateFor(null)} onSubmit={reason => run(() => api(who, `/admin/subscriptions/${stateFor.sub.id}/state`, { method: 'POST', body: JSON.stringify({ state: stateFor.state, reason }) }), s.stateSaved, () => { setStateFor(null); reload() })}/>}
  </div>
}

// ---------- payments (FR-BIL-03/04) ----------

function PaymentsTab({ who }: { who: Session }) {
  const { d, lang, notify } = useApp()
  const s = d.adminS
  const [filter, setFilter] = useState<'submitted' | 'verified' | 'rejected'>('submitted')
  const pays = useLoad<PaymentRow[]>(who, `/admin/payments?status=${filter}`)
  const unpaid = useLoad<InvoiceOut[]>(who, '/admin/invoices?status=open')
  const { busy, run } = useAct()
  const [rejecting, setRejecting] = useState<PaymentRow | null>(null)
  const [marking, setMarking] = useState<InvoiceOut | null>(null)
  const reload = () => { pays.load(); unpaid.load() }
  const openSlip = async (id: string) => {
    try { await openFile(who, `/admin/payments/${id}/proof`) } catch { notify(s.loadFailed) }
  }
  return <div className="admin-stack">
    <Card className="billing-card"><div className="table-heading"><div className="filter-chips" role="group">{([['submitted', s.payWaiting], ['verified', s.payVerified], ['rejected', s.payRejected]] as const).map(([f, label]) => <button key={f} className={filter === f ? 'active' : ''} aria-pressed={filter === f} onClick={() => setFilter(f)}>{label}</button>)}</div></div>
      <p className="privacy-line"><ShieldCheck size={14}/> {s.checkNote}</p>{pays.failed && <Failed onRetry={pays.load}/>}
      {pays.data?.length === 0 && <p className="muted-copy">{s.queueEmpty}</p>}
      {!!pays.data?.length && <div className="table-wrap"><table className="clinic-table"><thead><tr><th>{s.owner}</th><th>{s.invoiceNo}</th><th>{d.billS.method}</th><th>{d.billS.reference}</th><th>{d.billS.amount}</th><th></th></tr></thead><tbody>
        {pays.data.map(p => <tr key={p.id}><td><b>{p.owner_name}</b><small>{p.plan_name} · {dateText(p.paid_on, lang)}</small></td><td>{p.invoice_number}</td><td>{d.payMethod[p.method]}</td><td className="ref-cell">{p.reference_id}</td>
          <td>{t(d.money.taka, { n: p.amount }, lang)}<small className={p.amount === p.invoice_amount ? 'ok-line' : 'bad-line'}>{p.amount === p.invoice_amount ? s.amountMatch : t(s.amountMismatch, { n: p.invoice_amount }, lang)}</small></td>
          <td className="row-actions">{p.has_proof && <button className="table-action" onClick={() => openSlip(p.id)}>{s.slip}</button>}
            {p.status === 'submitted' ? <><button className="table-action done" disabled={busy} onClick={() => run(() => api(who, `/admin/payments/${p.id}/verify`, { method: 'POST' }), s.verified, reload)}>{s.verify}</button>
              <button className="table-action" disabled={busy} onClick={() => setRejecting(p)}>{s.rejectPay}</button></> : <span className={`status-tag ${p.status === 'verified' ? 'good' : 'late'}`}>{d.payStatus[p.status]}{p.reason ? ` · ${p.reason}` : ''}</span>}</td></tr>)}</tbody></table></div>}
    </Card>
    <Card className="billing-card"><div className="eyebrow">{s.unpaid}</div>
      {unpaid.data?.length === 0 && <p className="muted-copy">{s.queueEmpty}</p>}
      {unpaid.data?.map(i => <div className="invoice-row" key={i.id}><FileText size={15}/><span><b>{i.owner_name}</b><small>{i.number} · {d.planName[i.plan_code]} · {t(d.money.taka, { n: i.amount }, lang)}</small></span><button className="table-action" onClick={() => setMarking(i)}>{s.markPaid}</button></div>)}
    </Card>
    {rejecting && <ReasonDialog title={`${s.rejectPay} · ${rejecting.reference_id}`} action={s.rejectPay} onClose={() => setRejecting(null)} onSubmit={reason => run(() => api(who, `/admin/payments/${rejecting.id}/reject`, { method: 'POST', body: JSON.stringify({ reason }) }), s.rejectedPay, () => { setRejecting(null); reload() })}/>}
    {marking && <MarkPaidDialog who={who} inv={marking} onClose={() => setMarking(null)} onDone={() => { setMarking(null); reload() }}/>}
  </div>
}

function MarkPaidDialog({ who, inv, onClose, onDone }: { who: Session; inv: InvoiceOut; onClose: () => void; onDone: () => void }) {
  const { d, lang } = useApp()
  const s = d.adminS
  const { busy, run } = useAct()
  const today = new Date().toISOString().slice(0, 10)
  const [method, setMethod] = useState<PayMethod>('cheque')
  const [ref, setRef] = useState('')
  const [paidOn, setPaidOn] = useState(today)
  return <Dialog onClose={onClose}><div className="modal-icon green-bg"><Banknote size={21}/></div><div className="eyebrow">{s.markPaid}</div><h2>{inv.owner_name}</h2>
    <p>{inv.number} · {t(d.money.taka, { n: inv.amount }, lang)}</p>
    <label className="field-label" htmlFor="mp-method">{d.billS.method}</label>
    <select id="mp-method" className="input" value={method} onChange={e => setMethod(e.target.value as PayMethod)}>{METHODS.map(m => <option key={m} value={m}>{d.payMethod[m]}</option>)}</select>
    <label className="field-label" htmlFor="mp-ref">{d.billS.reference}</label>
    <input id="mp-ref" className="input" autoComplete="off" value={ref} onChange={e => setRef(e.target.value)}/>
    <label className="field-label" htmlFor="mp-date">{d.billS.paidOn}</label>
    <input id="mp-date" className="input" type="date" max={today} value={paidOn} onChange={e => setPaidOn(e.target.value)}/>
    <div className="modal-actions"><button className="btn outline" onClick={onClose}>{s.cancel}</button>
      <button className="btn primary" disabled={busy || ref.trim().length < 3} onClick={() => run(() => api(who, `/admin/invoices/${inv.id}/mark-paid`, { method: 'POST', body: JSON.stringify({ method, reference_id: ref.trim(), paid_on: paidOn }) }), s.markPaidDone, onDone)}>{s.markPaid}</button></div>
  </Dialog>
}

// ---------- reference vaccine prices (SRS 3.15.6, FR-PRC-01..04) ----------

const researchTag: Record<ResearchStatus, string> = { verified: 'good', observed_unverified: 'soon', not_researched: 'muted', not_found_bd: 'today', not_marketed_bd: 'today', govt_programme_only: 'today', specialised_channel: 'today' }
const verifTag: Record<PriceVerification, string> = { verified: 'good', unverified: 'soon', disputed: 'today', withdrawn: 'muted' }
const PRICE_TYPES: PriceType[] = ['private_retail', 'hospital', 'clinic', 'wholesale', 'manufacturer_listed', 'govt_procurement', 'govt_funded']
const MANUAL_RESEARCH: ManualResearchStatus[] = ['not_researched', 'not_found_bd', 'not_marketed_bd', 'govt_programme_only', 'specialised_channel']

function priceText(o: PriceObservation, p: { range: string; single: string }, lang: Lang) {
  return o.price_min === o.price_max ? t(p.single, { n: o.price_min }, lang) : t(p.range, { lo: o.price_min, hi: o.price_max }, lang)
}

function PricingTab({ who }: { who: Session }) {
  const { d, lang } = useApp()
  const p = d.adminS.price
  const ov = useLoad<PricingOverview>(who, '/admin/pricing')
  const [filter, setFilter] = useState<'all' | 'gaps' | 'mapping'>('all')
  const [q, setQ] = useState('')
  const [open, setOpen] = useState<string | null>(null)
  if (open) return <PriceDetail who={who} code={open} onBack={() => { setOpen(null); ov.load() }}/>
  if (ov.failed) return <Failed onRetry={ov.load}/>
  if (!ov.data) return <p className="muted-copy">…</p>
  const o = ov.data
  const needle = q.trim().toLowerCase()
  const rows = o.rows.filter(r => (filter === 'all' || (filter === 'gaps' ? r.observations === 0 : r.mapping_to_verify > 0))
    && (!needle || r.vaccine_code.toLowerCase().includes(needle) || r.vaccine.en.toLowerCase().includes(needle) || r.vaccine.bn.includes(q.trim())))
  return <div className="admin-stack">
    <div className="kpi-grid admin-kpis">
      <Kpi label={p.kVaccines} value={num(o.vaccines, lang)} delta={`${p.kObs}: ${t(p.obsCount, { n: o.observations, v: o.verified }, lang)}`} Icon={Syringe} color="blue-bg"/>
      <Kpi label={p.kWith} value={num(o.with_observations, lang)} delta={p.kObs} Icon={Tags} color="green-bg"/>
      <Kpi label={p.kWithout} value={num(o.without_observations, lang)} delta={p.research.not_researched} Icon={Search} color="red-bg"/>
    </div>
    <Card className="billing-card">
      <div className="eyebrow">{p.eyebrow}</div>
      <p className="privacy-line"><ShieldCheck size={14}/> {p.hint}</p>
      <div className="table-heading">
        <div className="filter-chips" role="group">{([['all', p.filterAll], ['gaps', p.filterGaps], ['mapping', p.filterMapping]] as const).map(([f, label]) =>
          <button key={f} className={filter === f ? 'active' : ''} aria-pressed={filter === f} onClick={() => setFilter(f)}>{label}</button>)}</div>
        <label className="search-field"><Search size={14}/><input aria-label={p.search} placeholder={p.search} value={q} onChange={e => setQ(e.target.value)}/></label>
      </div>
      <div className="table-wrap"><table className="clinic-table"><thead><tr><th>{p.colVaccine}</th><th>{p.colStatus}</th><th>{p.colObs}</th><th>{p.colCheck}</th><th></th></tr></thead><tbody>
        {rows.length === 0 && <tr><td colSpan={5} className="table-empty">{d.adminS.queueEmpty}</td></tr>}
        {rows.map(r => <tr key={r.vaccine_code}>
          <td><b>{r.vaccine[lang]}</b><small>{r.vaccine_code}{r.catalogue_status === 'draft' ? ` · ${p.draft}` : ''}</small></td>
          <td><span className={`status-tag ${researchTag[r.research_status]}`}>{p.research[r.research_status]}</span>{r.research_note && <small className="cell-note">{r.research_note}</small>}</td>
          <td>{r.observations ? t(p.obsCount, { n: r.observations, v: r.verified }, lang) : '—'}</td>
          <td>{[r.mapping_to_verify ? t(p.mappingN, { n: r.mapping_to_verify }, lang) : '', r.disputed ? t(p.disputedN, { n: r.disputed }, lang) : ''].filter(Boolean).join(' · ') || '—'}</td>
          <td><button className="table-action" onClick={() => setOpen(r.vaccine_code)}>{p.open}</button></td>
        </tr>)}
      </tbody></table></div>
    </Card>
  </div>
}

function PriceDetail({ who, code, onBack }: { who: Session; code: string; onBack: () => void }) {
  const { d, lang } = useApp()
  const p = d.adminS.price
  const det = useLoad<VaccinePrices>(who, `/admin/pricing/vaccines/${encodeURIComponent(code)}`)
  const { busy, run } = useAct()
  const [adding, setAdding] = useState(false)
  const [researching, setResearching] = useState(false)
  const [action, setAction] = useState<{ obs: PriceObservation; kind: 'dispute' | 'withdraw' } | null>(null)
  const x = det.data
  return <div className="admin-stack">
    <div><button className="link-button" onClick={onBack}>← {p.back}</button></div>
    {det.failed && <Failed onRetry={det.load}/>}
    {!x && !det.failed && <p className="muted-copy">…</p>}
    {x && <Card className="billing-card">
      <div className="table-heading">
        <div><div className="eyebrow">{p.eyebrow}</div><h2>{x.vaccine[lang]} <small>{x.vaccine_code}</small></h2>
          <span className={`status-tag ${researchTag[x.research_status]}`}>{p.research[x.research_status]}</span>{x.research_note && <p className="muted-copy">{x.research_note}</p>}</div>
        <div className="row-actions"><button className="btn soft" onClick={() => setResearching(true)}>{p.setResearch}</button><button className="btn primary" onClick={() => setAdding(true)}><Plus size={15}/> {p.add}</button></div>
      </div>
      {x.observations.length === 0 && <p className="muted-copy">{p.none}</p>}
      {x.observations.length > 0 && <div className="table-wrap"><table className="clinic-table price-table"><tbody>
        {x.observations.map(o => {
          const pooled = o.price_type === 'unclassified' || (!o.source && !o.source_url)
          return <tr key={o.id} className={o.verification === 'withdrawn' ? 'row-muted' : ''}>
            <td><b>{o.brand_label}</b><small>{[o.formulation_note, p.mapping[o.mapping_status]].filter(Boolean).join(' · ')}</small></td>
            <td><b>{priceText(o, p, lang)}</b><small>{[o.unit === 'pack' && o.pack_size ? t(p.packOf, { n: o.pack_size }, lang) : p.unit[o.unit], o.includes_admin_fee === 'yes' ? p.adminFeeIn : ''].filter(Boolean).join(' · ')}</small></td>
            <td>{p.type[o.price_type]}<small className="cell-note">{o.source ? (o.source.url ? <a href={o.source.url} target="_blank" rel="noopener noreferrer">{o.source.name}</a> : o.source.name) : o.source_url ? <a href={o.source_url} target="_blank" rel="noopener noreferrer">{o.source_url}</a> : null}{' '}{t(p.observed, { date: dateText(o.observed_on, lang) }, lang)}</small>
              {o.source_note && <small className="cell-note wrap">{o.source_note}</small>}</td>
            <td>{p.availability[o.availability]}</td>
            <td><span className={`status-tag ${verifTag[o.verification]}`}>{p.verification[o.verification]}</span>{o.verification_note && <small className="cell-note">{o.verification_note}</small>}</td>
            <td><div className="row-actions">{o.verification !== 'withdrawn' && <>
              {o.verification !== 'verified' && <button className="table-action done" disabled={busy || pooled} title={pooled ? p.cantVerify : undefined}
                onClick={() => run(() => api(who, `/admin/pricing/observations/${o.id}/verify`, { method: 'POST', body: '{}' }), p.verifyDone, det.load)}>{p.verify}</button>}
              {o.verification !== 'disputed' && <button className="table-action" disabled={busy} onClick={() => setAction({ obs: o, kind: 'dispute' })}>{p.dispute}</button>}
              <button className="table-action" disabled={busy} onClick={() => setAction({ obs: o, kind: 'withdraw' })}>{p.withdraw}</button></>}</div></td>
          </tr>
        })}
      </tbody></table></div>}
      {x.observations.some(o => o.price_type === 'unclassified') && <p className="privacy-line"><ShieldCheck size={14}/> {p.cantVerify}</p>}
    </Card>}
    {action && <ReasonDialog title={`${action.kind === 'dispute' ? p.dispute : p.withdraw} · ${action.obs.brand_label}`} action={action.kind === 'dispute' ? p.dispute : p.withdraw} onClose={() => setAction(null)}
      onSubmit={reason => run(() => api(who, `/admin/pricing/observations/${action.obs.id}/${action.kind}`, { method: 'POST', body: JSON.stringify({ reason }) }), action.kind === 'dispute' ? p.disputed : p.withdrawn, () => { setAction(null); det.load() })}/>}
    {adding && <AddPriceDialog who={who} code={code} onClose={() => setAdding(false)} onDone={() => { setAdding(false); det.load() }}/>}
    {researching && <ResearchDialog who={who} code={code} onClose={() => setResearching(false)} onDone={() => { setResearching(false); det.load() }}/>}
  </div>
}

function ResearchDialog({ who, code, onClose, onDone }: { who: Session; code: string; onClose: () => void; onDone: () => void }) {
  const { d } = useApp()
  const p = d.adminS.price
  const { busy, run } = useAct()
  const [status, setStatus] = useState<ManualResearchStatus>('not_found_bd')
  const [note, setNote] = useState('')
  return <Dialog onClose={onClose}><div className="eyebrow">{p.setResearch}</div><h2>{code}</h2>
    <label className="field-label" htmlFor="rs-status">{p.colStatus}</label>
    <select id="rs-status" className="input" value={status} onChange={e => setStatus(e.target.value as ManualResearchStatus)}>{MANUAL_RESEARCH.map(m => <option key={m} value={m}>{p.research[m]}</option>)}</select>
    <label className="field-label" htmlFor="rs-note">{p.researchNote}</label>
    <textarea id="rs-note" className="input reason-input" maxLength={300} value={note} onChange={e => setNote(e.target.value)}/>
    <div className="modal-actions"><button className="btn outline" onClick={onClose}>{d.adminS.cancel}</button>
      <button className="btn primary" disabled={busy} onClick={() => run(() => api(who, `/admin/pricing/vaccines/${encodeURIComponent(code)}/research`, { method: 'PUT', body: JSON.stringify({ status, note: note.trim() || null }) }), p.researchSaved, onDone)}>{p.setResearch}</button></div>
  </Dialog>
}

function AddPriceDialog({ who, code, onClose, onDone }: { who: Session; code: string; onClose: () => void; onDone: () => void }) {
  const { d, notify } = useApp()
  const p = d.adminS.price
  const sources = useLoad<PriceSourceOut[]>(who, '/admin/pricing/sources')
  const { busy, run } = useAct()
  const today = new Date().toLocaleDateString('en-CA')
  const [f, setF] = useState({ brand: '', formulation: '', type: 'private_retail' as PriceType, min: '', max: '', unit: 'dose' as PriceObservation['unit'], pack: '',
    fee: 'unknown' as PriceObservation['includes_admin_fee'], source: '', url: '', note: '', observed: today, availability: 'unknown' as PriceAvailability, mapping: 'to_verify' as PriceObservation['mapping_status'] })
  const set = <K extends keyof typeof f>(k: K) => (e: { target: { value: string } }) => setF(x => ({ ...x, [k]: e.target.value }))
  const submit = () => {
    const lo = Number(f.min), hi = f.max.trim() ? Number(f.max) : lo
    if (!f.min.trim() || !Number.isFinite(lo) || lo < 0 || !Number.isFinite(hi)) return notify(p.needPrice)
    if (hi < lo) return notify(p.badRange)
    if (!f.source && !f.url.trim()) return notify(p.needSource)
    run(() => api(who, '/admin/pricing/observations', { method: 'POST', body: JSON.stringify({
      vaccine_code: code, brand_label: f.brand.trim(), formulation_note: f.formulation.trim() || null, mapping_status: f.mapping, price_type: f.type,
      price_min: lo, price_max: hi, unit: f.unit, pack_size: f.unit === 'pack' && f.pack ? Number(f.pack) : null, includes_admin_fee: f.fee,
      price_source_id: f.source || null, source_url: f.url.trim() || null, source_note: f.note.trim() || null, observed_on: f.observed, availability: f.availability,
    }) }), p.saved, onDone)
  }
  return <Dialog onClose={onClose}><div className="eyebrow">{p.addTitle}</div><h2>{code}</h2><p className="muted-copy">{p.addHint}</p>
    <div className="form-grid">
      <div><label className="field-label" htmlFor="ap-brand">{p.brand}</label><input id="ap-brand" className="input" maxLength={120} value={f.brand} onChange={set('brand')}/></div>
      <div><label className="field-label" htmlFor="ap-form">{p.formulation}</label><input id="ap-form" className="input" maxLength={120} value={f.formulation} onChange={set('formulation')}/></div>
      <div><label className="field-label" htmlFor="ap-type">{p.priceType}</label><select id="ap-type" className="input" value={f.type} onChange={set('type')}>{PRICE_TYPES.map(x => <option key={x} value={x}>{p.type[x]}</option>)}</select></div>
      <div><label className="field-label" htmlFor="ap-unit">{p.unitL}</label><select id="ap-unit" className="input" value={f.unit} onChange={set('unit')}>{(['dose', 'pack', 'unknown'] as const).map(x => <option key={x} value={x}>{p.unit[x]}</option>)}</select></div>
      <div><label className="field-label" htmlFor="ap-min">{p.min}</label><input id="ap-min" className="input" inputMode="decimal" value={f.min} onChange={set('min')}/></div>
      <div><label className="field-label" htmlFor="ap-max">{p.max}</label><input id="ap-max" className="input" inputMode="decimal" value={f.max} onChange={set('max')}/></div>
      {f.unit === 'pack' && <div><label className="field-label" htmlFor="ap-pack">{p.packSize}</label><input id="ap-pack" className="input" inputMode="numeric" value={f.pack} onChange={set('pack')}/></div>}
      <div><label className="field-label" htmlFor="ap-fee">{p.includesFee}</label><select id="ap-fee" className="input" value={f.fee} onChange={set('fee')}><option value="unknown">{p.unknown}</option><option value="yes">{p.yes}</option><option value="no">{p.no}</option></select></div>
      <div><label className="field-label" htmlFor="ap-src">{p.source}</label><select id="ap-src" className="input" value={f.source} onChange={set('source')}><option value="">{p.sourceOther}</option>{sources.data?.map(s => <option key={s.id} value={s.id}>{s.name}</option>)}</select></div>
      <div><label className="field-label" htmlFor="ap-url">{p.url}</label><input id="ap-url" className="input" type="url" placeholder="https://" maxLength={500} value={f.url} onChange={set('url')}/></div>
      <div><label className="field-label" htmlFor="ap-date">{p.observedOn}</label><input id="ap-date" className="input" type="date" max={today} value={f.observed} onChange={set('observed')}/></div>
      <div><label className="field-label" htmlFor="ap-avail">{p.availabilityL}</label><select id="ap-avail" className="input" value={f.availability} onChange={set('availability')}>{(['unknown', 'available', 'unavailable'] as const).map(x => <option key={x} value={x}>{p.availability[x]}</option>)}</select></div>
      <div><label className="field-label" htmlFor="ap-map">{p.mappingL}</label><select id="ap-map" className="input" value={f.mapping} onChange={set('mapping')}><option value="to_verify">{p.mapping.to_verify}</option><option value="confirmed">{p.mapping.confirmed}</option></select></div>
    </div>
    <label className="field-label" htmlFor="ap-note">{p.note}</label>
    <textarea id="ap-note" className="input reason-input" maxLength={500} value={f.note} onChange={set('note')}/>
    <div className="modal-actions"><button className="btn outline" onClick={onClose}>{d.adminS.cancel}</button>
      <button className="btn primary" disabled={busy || !f.brand.trim()} onClick={submit}>{p.save}</button></div>
  </Dialog>
}

// ---------- campaigns (FR-NEW-02) ----------

const campTag: Record<CampaignStatus, string> = { scheduled: 'soon', running: 'good', ended: '', cancelled: 'late' }
const toDays = (n: number, unit: 'months' | 'years') => Math.round(unit === 'months' ? n * 30.4375 : n * 365.25)
const isoDay = (plus: number) => { const x = new Date(); x.setDate(x.getDate() + plus); return x.toLocaleDateString('en-CA') }

function CampaignsTab({ who }: { who: Session }) {
  const { d, lang, notify } = useApp()
  const s = d.adminS.camp
  const list = useLoad<CampaignOut[]>(who, '/admin/campaigns')
  const areas = useLoad<CampaignArea[]>(who, '/admin/campaigns/areas')
  const [vaccines, setVaccines] = useState<Vaccine[]>([])
  useEffect(() => { api<Vaccine[]>(who, '/vaccines').then(setVaccines).catch(() => setVaccines([])) }, [who])
  const [f, setF] = useState({ title_en: '', title_bn: '', vaccine_code: '', area: '', from: '0', fromUnit: 'months' as 'months' | 'years',
    to: '5', toUnit: 'years' as 'months' | 'years', sex: '', start_date: isoDay(2), end_date: isoDay(4) })
  const set = (k: keyof typeof f) => (e: { target: { value: string } }) => setF(x => ({ ...x, [k]: e.target.value }))
  const band = { age_min_days: toDays(Number(f.from) || 0, f.fromUnit), age_max_days: toDays(Number(f.to) || 0, f.toUnit) }
  const scope = { area: f.area, ...band, sex: f.sex || null, start_date: f.start_date, end_date: f.end_date }
  const scopeKey = JSON.stringify(scope)
  const [pv, setPv] = useState<CampaignPreview | null>(null)
  const seq = useRef(0)
  useEffect(() => {
    setPv(null)
    const n = ++seq.current   // any change makes an answer still on its way stale
    if (!f.area || !f.start_date || !f.end_date || f.from === '' || f.to === '') return
    const timer = setTimeout(() => {
      api<CampaignPreview>(who, '/admin/campaigns/preview', { method: 'POST', body: scopeKey })
        .then(r => { if (n === seq.current) setPv(r) }).catch(() => {})
    }, 300)
    return () => clearTimeout(timer)
  }, [who, scopeKey, f.area, f.start_date, f.end_date, f.from, f.to])
  const [busy, setBusy] = useState(false)
  const [cancelling, setCancelling] = useState<CampaignOut | null>(null)
  const ready = f.title_en.trim().length >= 3 && f.title_bn.trim().length >= 3 && f.vaccine_code && f.area && band.age_min_days <= band.age_max_days && f.end_date >= f.start_date
  const create = async () => {
    setBusy(true)
    try {
      const r = await api<CampaignCreated>(who, '/admin/campaigns', { method: 'POST', body: JSON.stringify({ title_en: f.title_en.trim(), title_bn: f.title_bn.trim(), vaccine_code: f.vaccine_code, ...scope }) })
      notify(r.queued_for_morning ? t(s.createdQueued, { flagged: num(r.flagged, lang) }, lang) : t(s.created, { flagged: num(r.flagged, lang), sms: num(r.sms_sent, lang) }, lang))
      setF(x => ({ ...x, title_en: '', title_bn: '' }))
      list.load()
    } catch (e) { notify(e instanceof ApiError ? e.message : d.adminS.loadFailed) } finally { setBusy(false) }
  }
  const cancel = async (c: CampaignOut, reason: string) => {
    try { await api(who, `/admin/campaigns/${c.id}/cancel`, { method: 'POST', body: JSON.stringify({ reason }) }); notify(s.cancelled); setCancelling(null); list.load() }
    catch (e) { notify(e instanceof ApiError ? e.message : d.adminS.loadFailed) }
  }
  const age = (days: number) => days >= 730 ? t(s.yr, { n: num(Math.round(days / 365.25), lang) }, lang) : t(s.mo, { n: num(Math.round(days / 30.4375), lang) }, lang)
  const unit = (k: 'fromUnit' | 'toUnit') => <select className="input mini" aria-label={k === 'fromUnit' ? s.ageFrom : s.ageTo} value={f[k]} onChange={set(k)}><option value="months">{s.months}</option><option value="years">{s.years}</option></select>
  return <div className="admin-stack">
    <Card className="billing-card"><div className="eyebrow"><Megaphone size={13}/> {s.newEyebrow}</div><p className="muted-copy">{s.newHint}</p>
      <div className="campaign-form">
        <label><span className="field-label">{s.titleEn}</span><input className="input" maxLength={80} value={f.title_en} onChange={set('title_en')}/></label>
        <label><span className="field-label">{s.titleBn}</span><input className="input" maxLength={80} lang="bn" value={f.title_bn} onChange={set('title_bn')}/></label>
        <label><span className="field-label">{s.vaccine}</span><select className="input" value={f.vaccine_code} onChange={set('vaccine_code')}><option value=""/>{vaccines.map(v => <option key={v.code} value={v.code}>{lang === 'bn' ? v.name.bn : v.name.en}</option>)}</select></label>
        <label><span className="field-label">{s.area}</span><select className="input" value={f.area} onChange={set('area')}><option value=""/>{areas.data?.map(a => <option key={a.area} value={a.area}>{t(s.areaOpt, { area: a.area, n: num(a.people, lang) }, lang)}</option>)}</select></label>
        <label><span className="field-label">{s.ageFrom}</span><span className="days-field"><input className="input" type="number" min={0} value={f.from} onChange={set('from')}/>{unit('fromUnit')}</span></label>
        <label><span className="field-label">{s.ageTo}</span><span className="days-field"><input className="input" type="number" min={0} value={f.to} onChange={set('to')}/>{unit('toUnit')}</span></label>
        <label><span className="field-label">{s.sex}</span><select className="input" value={f.sex} onChange={set('sex')}><option value="">{s.sexAll}</option><option value="F">{s.sexF}</option><option value="M">{s.sexM}</option></select></label>
        <span/>
        <label><span className="field-label">{s.start}</span><input className="input" type="date" value={f.start_date} onChange={set('start_date')}/></label>
        <label><span className="field-label">{s.end}</span><input className="input" type="date" value={f.end_date} onChange={set('end_date')}/></label>
      </div>
      <div className="campaign-foot"><span className="muted-copy" role="status">{pv ? t(s.preview, { n: num(pv.eligible, lang), r: num(pv.reachable, lang) }, lang) : s.previewNone}</span>
        <button className="btn primary" disabled={!ready || busy} onClick={create}><Send size={15}/> {busy ? s.creating : s.create}</button></div></Card>
    <Card className="billing-card"><div className="eyebrow">{s.listEyebrow}</div>{list.failed && <Failed onRetry={list.load}/>}
      <div className="table-wrap"><table className="clinic-table campaign-table"><thead><tr><th>{s.cTitle}</th><th>{s.cWho}</th><th>{s.cWhen}</th><th>{s.cStatus}</th><th>{s.cReach}</th><th></th></tr></thead><tbody>
        {list.data?.length === 0 && <tr><td colSpan={6} className="table-empty">{s.none}</td></tr>}
        {list.data?.map(c => <tr key={c.id}><td><b>{lang === 'bn' ? c.title.bn : c.title.en}</b><small>{lang === 'bn' ? c.vaccine.bn : c.vaccine.en}</small></td>
          <td>{c.area}<small>{t(s.band, { from: age(c.age_min_days), to: age(c.age_max_days) }, lang)}{c.sex ? ` · ${c.sex === 'F' ? s.sexF : s.sexM}` : ''}</small></td>
          <td>{dateText(c.start_date, lang)}<small>{dateText(c.end_date, lang)}</small></td>
          <td><span className={`status-tag ${campTag[c.status]}`}>{s.status[c.status]}</span>{c.cancel_reason && <small>{c.cancel_reason}</small>}</td>
          <td>{t(s.reach, { f: num(c.flagged, lang), n: num(c.notified, lang) }, lang)}</td>
          <td>{(c.status === 'scheduled' || c.status === 'running') && <button className="table-action" onClick={() => setCancelling(c)}>{s.cancel}</button>}</td></tr>)}
      </tbody></table></div>
      <div className="clinic-bottom-note"><ShieldCheck size={14}/> {s.privacy}</div></Card>
    {cancelling && <ReasonDialog title={`${s.cancel} · ${lang === 'bn' ? cancelling.title.bn : cancelling.title.en}`} action={s.cancel} onClose={() => setCancelling(null)} onSubmit={reason => cancel(cancelling, reason)}><p>{s.cancelNote}</p></ReasonDialog>}
  </div>
}

const catalogueTag = { draft: 'soon', approved: 'good', archived: 'muted' } as const

/** Admin > Catalogue review (FR-CAT): the content reviewer (a doctor) approves, returns or archives each vaccine entry. */
function CatalogueTab({ who }: { who: Session }) {
  const { d, lang } = useApp()
  const c = d.adminS.vcat
  const list = useLoad<CatalogueReviewList>(who, '/admin/catalogue/vaccines')
  const [filter, setFilter] = useState<'all' | 'draft' | 'approved' | 'archived'>('draft')
  const [q, setQ] = useState('')
  const [open, setOpen] = useState<CatalogueReviewRow | null>(null)
  if (list.failed) return <Failed onRetry={list.load}/>
  if (!list.data) return <p className="muted-copy">…</p>
  const o = list.data
  const needle = q.trim().toLowerCase()
  const rows = o.rows.filter(r => (filter === 'all' || r.status === filter)
    && (!needle || r.code.toLowerCase().includes(needle) || r.name.en.toLowerCase().includes(needle) || r.name.bn.includes(q.trim())))
  return <div className="admin-stack">
    <div className="kpi-grid admin-kpis">
      <Kpi label={c.kDrafts} value={num(o.drafts, lang)} delta="" Icon={Hourglass} color="amber-bg"/>
      <Kpi label={c.kApproved} value={num(o.approved, lang)} delta="" Icon={CheckCircle2} color="green-bg"/>
      <Kpi label={c.kRecheck} value={num(o.recheck_due, lang)} delta={c.recheck} Icon={BookOpenCheck} color="blue-bg"/>
    </div>
    <Card className="billing-card">
      <div className="eyebrow">{c.eyebrow}</div>
      <p className="privacy-line"><ShieldCheck size={14}/> {c.hint}</p>
      <div className="table-heading">
        <div className="filter-chips" role="group">{([['draft', c.draft], ['approved', c.approved], ['archived', c.archived], ['all', c.all]] as const).map(([f, label]) =>
          <button key={f} className={filter === f ? 'active' : ''} aria-pressed={filter === f} onClick={() => setFilter(f)}>{label}</button>)}</div>
        <label className="search-field"><Search size={14}/><input aria-label={c.search} placeholder={c.search} value={q} onChange={e => setQ(e.target.value)}/></label>
      </div>
      <div className="table-wrap"><table className="clinic-table price-table"><thead><tr><th>{c.colVaccine}</th><th>{c.colStatus}</th><th>{c.colFacts}</th><th></th></tr></thead><tbody>
        {rows.length === 0 && <tr><td colSpan={4} className="table-empty">{d.adminS.queueEmpty}</td></tr>}
        {rows.map(r => <tr key={r.code}>
          <td><b>{r.name[lang]}</b><small>{r.code}</small></td>
          <td><span className={`status-tag ${catalogueTag[r.status]}`}>{c[r.status]}</span>{r.recheck_due && <small className="cell-note">{c.recheck}</small>}</td>
          <td>{r.has_facts ? c.facts : c.noFacts}<small>{r.sources ? t(c.sourcesN, { n: r.sources }, lang) : c.noSource}</small></td>
          <td><button className="table-action" onClick={() => setOpen(r)}>{c.review}</button></td>
        </tr>)}
      </tbody></table></div>
    </Card>
    {open && <CatalogueReview who={who} row={open} onClose={() => setOpen(null)} onDone={() => { setOpen(null); list.load() }}/>}
  </div>
}

function CatalogueReview({ who, row, onClose, onDone }: { who: Session; row: CatalogueReviewRow; onClose: () => void; onDone: () => void }) {
  const { d, lang } = useApp()
  const c = d.adminS.vcat
  const det = useLoad<VaccineDetail>(who, `/catalogue/vaccines/${encodeURIComponent(row.code)}?include_drafts=true`)
  const hist = useLoad<CatalogueChangeRow[]>(who, `/admin/catalogue/vaccines/${encodeURIComponent(row.code)}/history`)
  const { run, busy } = useAct()
  const [action, setAction] = useState<'return' | 'archive' | null>(null)
  const v = det.data
  const post = (verb: string, body: object) => api(who, `/admin/catalogue/vaccines/${encodeURIComponent(row.code)}/${verb}`, { method: 'POST', body: JSON.stringify(body) })
  const facts: [string, string | null | undefined][] = v ? [[c.detailPurpose, lang === 'bn' && v.purpose_bn ? v.purpose_bn : v.purpose_en], [c.detailAge, v.recommended_age_en], [c.detailContra, v.contraindications_en],
    [c.detailPrecautions, v.precautions_en], [c.detailSide, v.common_side_effects_en], [c.detailSerious, v.serious_reactions_en], [c.detailPregnancy, v.pregnancy_note_en],
    [c.detailBreast, v.breastfeeding_note_en], [c.detailStorage, v.storage_en], [c.detailCountry, v.country_notes_en]] : []
  if (action) return <ReasonDialog title={t(action === 'return' ? c.returnTitle : c.archiveTitle, { name: row.name[lang] }, lang)} action={action === 'return' ? c.return : c.archive} onClose={() => setAction(null)}
    onSubmit={reason => run(() => post(action, { reason }), action === 'return' ? c.returnDone : c.archiveDone, onDone)}><p className="muted-copy">{action === 'return' ? c.returnHint : c.archiveHint}</p></ReasonDialog>
  return <Dialog onClose={onClose}>
    <div className="eyebrow">{c.eyebrow}</div><h2>{row.name[lang]} <small className="muted-copy">{row.code}</small></h2>
    {det.failed && <Failed onRetry={det.load}/>}
    {!v && !det.failed && <p className="muted-copy">…</p>}
    {v && <div className="review-detail">
      {facts.map(([label, text]) => <p key={label}><b>{label}</b><br/>{text || <span className="muted-copy">{c.detailNone}</span>}</p>)}
      <p><b>{c.detailSources}</b></p>
      {v.sources.length === 0 ? <p className="review-warning">{c.noSource}</p> : <ul>{v.sources.map((s, i) => <li key={i}>{s.organisation}: {s.url ? <a href={s.url} target="_blank" rel="noreferrer noopener">{s.title}</a> : s.title}{s.published_on ? ` (${s.published_on})` : ''}</li>)}</ul>}
    </div>}
    {hist.data && <details><summary>{c.historyTitle}</summary>{hist.data.length === 0 ? <p className="muted-copy">{c.noHistory}</p> : <ul>{hist.data.map((h, i) => <li key={i}>{h.action}: {h.before_status} → {h.after_status}{h.reason ? ` · ${h.reason}` : ''}</li>)}</ul>}</details>}
    {row.status !== 'approved' && !row.can_approve && <p className="review-warning">{c.cannotApprove}</p>}
    <div className="modal-actions">
      {row.status !== 'archived' && <button className="btn outline" disabled={busy} onClick={() => setAction('archive')}>{c.archive}</button>}
      {row.status !== 'archived' && <button className="btn outline" disabled={busy} onClick={() => setAction('return')}>{c.return}</button>}
      {row.status !== 'approved' && <button className="btn primary" disabled={busy || !row.can_approve} onClick={() => run(() => post('approve', {}), c.approveDone, onDone)}>{c.approve}</button>}
    </div>
  </Dialog>
}
