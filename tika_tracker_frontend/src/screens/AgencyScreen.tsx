import { useCallback, useEffect, useRef, useState, type ReactNode } from 'react'
import { Bell, CalendarClock, Check, CheckCircle2, Download, EyeOff, FileCheck2, Plane, Send, ShieldCheck, Syringe, UsersRound, WifiOff, X } from 'lucide-react'
import { QRCodeSVG } from 'qrcode.react'
import { Card } from '../components/Shell'
import { Kpi } from '../app/ui'
import { useApp } from '../app/AppContext'
import { api, ApiError } from '../api/client'
import type { AgencyOverview, BillingMe, GroupDetail, TravellerRow, TravelNudgeOut } from '../api/types'
import { num, t } from '../i18n'
import { dateText, PlanBadge } from './BillingScreen'

function Modal({ onClose, children }: { onClose: () => void; children: ReactNode }) {
  useEffect(() => { const k = (e: KeyboardEvent) => { if (e.key === 'Escape') onClose() }; window.addEventListener('keydown', k); return () => window.removeEventListener('keydown', k) }, [onClose])
  return <div className="modal-backdrop" onMouseDown={e => { if (e.target === e.currentTarget) onClose() }}><div className="modal" role="dialog" aria-modal="true"><button className="modal-close" onClick={onClose} aria-label="Close"><X size={18}/></button>{children}</div></div>
}

const tag = { ready: 'good', expired: 'soon', missing: 'late', late: 'late' } as const

/** Pilgrimage agency portal (FR-REC-02) on live data. The agency sees only pilgrims in its own travel groups who
 *  shared their status with it; the Hajj/Umrah check runs on the server from the versioned rules file. */
export function AgencyScreen() {
  const { d, lang, notify, go } = useApp()
  const s = d.agencyS
  const [ov, setOv] = useState<AgencyOverview | null>(null)
  const [groupId, setGroupId] = useState<string | null>(null)
  const [detail, setDetail] = useState<GroupDetail | null>(null)
  const [plan, setPlan] = useState<BillingMe | null>(null)
  const [failed, setFailed] = useState(false)
  const [sending, setSending] = useState(false)
  const [reminded, setReminded] = useState<string[]>([])
  const [cert, setCert] = useState<TravellerRow | null>(null)
  const seq = useRef(0)
  const groupRef = useRef<string | null>(null)
  groupRef.current = groupId

  const loadOverview = useCallback(async () => {
    try {
      const me = await api<{ agency_id: string | null }>('agency', '/me')
      if (!me.agency_id) throw new ApiError(403, 'Not an agency account')
      const [o, b] = await Promise.all([api<AgencyOverview>('agency', `/agencies/${me.agency_id}/groups`),
        api<BillingMe>('agency', '/billing/me').catch(() => null)])
      setOv(o); setPlan(b); setFailed(false)
      setGroupId(g => g ?? o.groups[0]?.id ?? null)
    } catch { setFailed(true) }
  }, [])
  useEffect(() => { loadOverview() }, [loadOverview])

  const loadGroup = useCallback(async () => {
    if (!ov || !groupId) return
    const n = ++seq.current   // only the latest group's answer is shown
    try {
      const r = await api<GroupDetail>('agency', `/agencies/${ov.agency.id}/groups/${groupId}`)
      if (n === seq.current) { setDetail(r); setFailed(false) }
    } catch { if (n === seq.current) setFailed(true) }
  }, [ov, groupId])
  useEffect(() => { setDetail(null); loadGroup() }, [loadGroup])

  const remind = async (ids: string[]) => {
    if (!ov || !groupId || ids.length === 0) return
    setSending(true)
    try {
      const sentFor = groupId
      const r = await api<TravelNudgeOut>('agency', `/agencies/${ov.agency.id}/groups/${groupId}/remind`, { method: 'POST', body: JSON.stringify({ tika_ids: ids }) })
      // Mark as sent only when everyone could be reached, and only if the same group is still open.
      if (r.no_contact === 0 && sentFor === groupRef.current) setReminded(x => [...new Set([...x, ...ids])])
      const extra = r.no_contact ? ` · ${t(s.noContact, { n: r.no_contact }, lang)}` : ''
      notify((r.sms ? t(s.sent, { sms: r.sms }, lang) : s.sentNone) + extra)
      if (r.skipped) loadGroup()   // someone stopped sharing since the page loaded
    } catch (e) { notify(e instanceof ApiError ? e.message : s.offline) } finally { setSending(false) }
  }

  const group = detail?.group ?? ov?.groups.find(g => g.id === groupId)
  const rows = detail?.rows ?? []
  const notReady = rows.filter(r => r.status !== 'ready')
  const date = (iso: string | null) => dateText(iso, lang)
  const product = (r: TravellerRow) => r.acwy_product ? s.product[r.acwy_product] : ''
  const why = (r: TravellerRow) => {
    const dl = date(group?.deadline ?? null)
    if (r.status === 'missing') return t(s.dMissing, { date: dl }, lang)
    if (r.status === 'expired') return t(s.dExpired, { product: product(r), given: date(r.acwy_given), until: date(r.valid_until), date: dl }, lang)
    if (r.status === 'late') return t(s.dLate, { given: date(r.acwy_given), n: num(ov?.rule.min_days_before_arrival ?? 0, lang) }, lang)
    return t(s.dReady, { product: product(r), given: date(r.acwy_given) }, lang)
  }
  const allSent = notReady.length > 0 && notReady.every(r => reminded.includes(r.tika_id))

  return <main className="content clinic-content">
    <div className="clinic-top"><div><div className="eyebrow">{t(s.eyebrow, { licence: (ov?.agency.licence ?? '').toUpperCase() }, lang)}</div><h1>{ov?.agency.name ?? '…'}</h1><p>{s.sub}</p></div>
      <div className="clinic-actions"><button className="btn outline" disabled={!detail || detail.ready === 0} onClick={() => window.print()}><Download size={16}/> {s.printList}</button>
        <button className="btn primary" disabled={!detail || sending || notReady.length === 0 || allSent} onClick={() => remind(notReady.map(r => r.tika_id))}><Send size={15}/> {sending ? s.reminding : t(s.remindAll, { n: num(notReady.length, lang) }, lang)}</button></div></div>
    {failed && <div className="review-warning offline" role="status"><WifiOff size={16}/> {ov ? s.offline : s.loadFailed} <button className="link-button" onClick={() => { if (ov) loadGroup(); else loadOverview() }}>{s.retry}</button></div>}
    {!ov && !failed && <p className="muted-copy">{s.loading}</p>}
    {ov && <div className="filter-chips group-tabs" role="tablist" aria-label={s.groups}>{ov.groups.map(g => <button key={g.id} role="tab" aria-selected={g.id === groupId} className={g.id === groupId ? 'active' : ''} onClick={() => { setGroupId(g.id); setReminded([]) }}><Plane size={13}/> {g.label} · {t(s.departs, { date: date(g.departs) }, lang)}</button>)}</div>}
    {group && <div className="kpi-grid four">
      <Kpi label={s.kGroup} value={num(group.size, lang)} delta={t(s.kGroupSub, { shared: num(group.shared, lang), onRecord: num(group.on_record, lang) }, lang)} Icon={UsersRound} color="blue-bg"/>
      <Kpi label={s.kReady} value={detail ? t(s.kReadyValue, { ready: num(detail.ready, lang), n: num(rows.length, lang) }, lang) : '…'} delta={s.kReadySub} Icon={FileCheck2} color="green-bg"/>
      <Kpi label={s.kNotReady} value={detail ? num(detail.not_ready, lang) : '…'} delta={s.kNotReadySub} Icon={Bell} color="red-bg"/>
      <Kpi label={s.kDays} value={group.days_left >= 0 ? t(s.kDaysValue, { n: num(group.days_left, lang) }, lang) : s.kDaysPast} delta={t(s.kDaysSub, { date: date(group.deadline) }, lang)} Icon={CalendarClock} color="amber-bg"/>
    </div>}
    {ov && <div className="clinic-main-grid">
      <Card className="overdue-table-card">
        <div className="table-heading"><div><div className="eyebrow">{s.listEyebrow}</div><h2>{t(s.listTitle, { group: group?.label ?? '' }, lang)}</h2></div></div>
        {detail && detail.not_shared > 0 && <div className="info-banner"><EyeOff size={16}/><span><small>{detail.not_shared === 1 ? s.notSharedOne : t(s.notShared, { n: num(detail.not_shared, lang) }, lang)}</small></span></div>}
        <div className="table-wrap"><table className="agency-table"><thead><tr><th>{s.cPilgrim}</th><th>{s.cAcwy}</th><th>{s.cFlu}</th><th>{s.cStatus}</th><th></th></tr></thead><tbody>
          {!detail && <tr><td colSpan={5} className="table-empty">{s.loading}</td></tr>}
          {detail && rows.length === 0 && <tr><td colSpan={5} className="table-empty">{s.empty}</td></tr>}
          {rows.map(r => <tr key={r.tika_id}><td><b>{lang === 'bn' ? r.name.bn : r.name.en}</b><small>{r.tika_id} · {t(s.yr, { n: num(r.age_years, lang) }, lang)}</small></td>
            <td className="wrap-cell">{why(r)}</td>
            <td>{r.flu_recent ? <span className="status-tag good">{s.fluDone}</span> : <span className="status-tag muted">{s.fluRec}</span>}</td>
            <td><span className={`status-tag ${tag[r.status]}`}>{s.status[r.status]}</span></td>
            <td>{r.status === 'ready' ? <button className="table-action" onClick={() => setCert(r)}>{s.certificate}</button>
              : <button className={`table-action ${reminded.includes(r.tika_id) ? 'done' : ''}`} disabled={sending || reminded.includes(r.tika_id)} onClick={() => remind([r.tika_id])}>{reminded.includes(r.tika_id) ? <><Check size={13}/> {s.sentOne}</> : s.remind}</button>}</td></tr>)}
        </tbody></table></div>
        <div className="clinic-bottom-note"><ShieldCheck size={14}/> {s.engineNote}</div>
      </Card>
      <div className="clinic-side">
        <Card className="policy-card"><div className="eyebrow">{t(s.ruleEyebrow, { v: ov.rule.rules_version }, lang)}</div><h3>{s.ruleTitle}</h3>
          <div className="policy-row"><Syringe size={15}/><span><b>{s.ruleAcwy}</b><small>{t(s.ruleAcwySub, { c: num(ov.rule.conjugate_years, lang), p: num(ov.rule.polysaccharide_years, lang), d: num(ov.rule.min_days_before_arrival, lang) }, lang)}</small></span></div>
          <div className="policy-row"><Syringe size={15}/><span><b>{s.ruleFlu}</b><small>{s.ruleFluSub}</small></span></div>
          <p className="muted-copy">{s.ruleNote}</p></Card>
        <Card className="policy-card"><div className="eyebrow">{s.howEyebrow}</div><h3>{s.howTitle}</h3>
          {s.how.map((x, i) => <div className="policy-row" key={x}><span className="step-num">{num(i + 1, lang)}</span><span><b>{x}</b></span></div>)}</Card>
        <Card className="policy-card"><div className="eyebrow">{s.planEyebrow}</div>
          {plan?.plan ? <PlanBadge sub={plan.plan}/> : <p className="muted-copy">{s.planNone}</p>}
          <button className="link-button" onClick={() => go('agency-billing')}>{s.planLink}</button></Card>
      </div>
    </div>}
    {cert && group && <Modal onClose={() => setCert(null)}>
      <div className="modal-icon green-bg"><FileCheck2 size={21}/></div><div className="eyebrow">{s.certEyebrow}</div><h2>{lang === 'bn' ? cert.name.bn : cert.name.en}</h2><p>{t(s.certSub, { group: group.label }, lang)}</p>
      <div className="scanned-patient"><QRCodeSVG value={cert.tika_id} size={76}/><span><b>{cert.tika_id}</b><small>{t(s.certGiven, { product: product(cert), date: date(cert.acwy_given) }, lang)}</small>
        <small>{t(s.certValid, { date: date(cert.valid_until) }, lang)}</small><small className="ok-line"><CheckCircle2 size={12}/> {t(s.certMeets, { date: date(group.departs) }, lang)}</small></span></div>
      <div className="modal-actions"><button className="btn outline" onClick={() => setCert(null)}>{s.close}</button><button className="btn primary" onClick={() => window.print()}>{s.print}</button></div></Modal>}
  </main>
}
