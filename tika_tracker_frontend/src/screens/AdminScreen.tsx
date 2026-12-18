import { useCallback, useEffect, useRef, useState, type ReactNode } from 'react'
import { Banknote, Building2, CheckCircle2, FileText, Gift, Hourglass, Megaphone, MessageCircleQuestion, RotateCcw, Search, Send, ShieldCheck, WifiOff, X } from 'lucide-react'
import { Card } from '../components/Shell'
import { Kpi } from '../app/ui'
import { useApp } from '../app/AppContext'
import { api, apiBlob, ApiError, type Session } from '../api/client'
import type { AdminOverview, AdminRole, CampaignArea, CampaignCreated, CampaignOut, CampaignPreview, CampaignStatus, Vaccine, GrantReason, InvoiceOut, OrgOut, OrgStatus, PayMethod, PaymentRow, PersonFound, PlanCode, PlanOut, SubState, SubscriptionOut } from '../api/types'
import { num, t } from '../i18n'
import { dateText, PlanBadge, price, stateTag } from './BillingScreen'

type Tab = 'overview' | 'orgs' | 'people' | 'plans' | 'payments' | 'campaigns'
const SESSION: Record<AdminRole, Session> = { super_admin: 'admin', verification_officer: 'admin_verify', finance_officer: 'admin_finance', content_reviewer: 'admin_content' }
/** FR-ADM-01: each role sees only its own screens (the API enforces the same split). */
const TABS: Record<AdminRole, Tab[]> = {
  super_admin: ['overview', 'orgs', 'people', 'plans', 'payments', 'campaigns'], verification_officer: ['overview', 'orgs', 'people'],
  finance_officer: ['overview', 'people', 'plans', 'payments'], content_reviewer: ['overview', 'campaigns'],
}
const ORG_PLAN: Record<OrgOut['type'], PlanCode> = { clinic: 'clinic', employer: 'employer', agency: 'pilgrimage' }
const REASONS: GrantReason[] = ['pilot', 'demo', 'ngo_sponsor', 'telco_sponsor', 'hardship', 'partner']
const METHODS: PayMethod[] = ['bank_draft', 'bank_transfer', 'cheque', 'mobile_wallet']

export function AdminScreen() {
  const { d } = useApp()
  const s = d.adminS
  const [role, setRole] = useState<AdminRole>('super_admin')
  const [tab, setTab] = useState<Tab>('overview')
  const who = SESSION[role]
  const tabs = TABS[role]
  const current = tabs.includes(tab) ? tab : 'overview'
  return <main className="content clinic-content">
    <div className="clinic-top"><div><div className="eyebrow">{s.eyebrow}</div><h1>{s.title}</h1><p>{s.role}: {s.roles[role]}</p></div>
      <label className="acting-as"><span>{s.demoRole}</span><select className="input" value={role} onChange={e => setRole(e.target.value as AdminRole)}>{(Object.keys(SESSION) as AdminRole[]).map(r => <option key={r} value={r}>{s.roles[r]}</option>)}</select></label></div>
    <nav className="filter-chips admin-tabs" aria-label={s.eyebrow}>{tabs.map(x => <button key={x} className={current === x ? 'active' : ''} aria-pressed={current === x} onClick={() => setTab(x)}>{s.tabs[x]}</button>)}</nav>
    {current === 'overview' && <OverviewTab who={who} canReset={role === 'super_admin'}/>}
    {current === 'orgs' && <OrgsTab who={who}/>}
    {current === 'people' && <PeopleTab who={who} canGrant={role === 'super_admin' || role === 'finance_officer'}/>}
    {current === 'plans' && <PlansTab who={who}/>}
    {current === 'payments' && <PaymentsTab who={who}/>}
    {current === 'campaigns' && <CampaignsTab who={who}/>}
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
