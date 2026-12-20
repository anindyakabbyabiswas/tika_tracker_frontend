import { useCallback, useEffect, useRef, useState, type ReactNode } from 'react'
import { ArrowDown, ArrowUp, Baby, Check, CheckCircle2, Filter, MessageCircleQuestion, QrCode, Search, Send, ShieldCheck, Syringe, UsersRound, WifiOff, X } from 'lucide-react'
import { clinicRows } from '../data/mock'
import { Card } from '../components/Shell'
import { Kpi } from '../app/ui'
import { useApp } from '../app/AppContext'
import { useAuth } from '../app/AuthContext'
import { api, ApiError } from '../api/client'
import type { ClinicOverview, ClinicVaccineRow, ClinicVaccinesOut, DosesOut, GiveLot, HandoffAnswerOut, HandoffRow, MeOut, NudgeOut, OverdueRow, ProfileOut } from '../api/types'
import { num, t } from '../i18n'

const TIKA_ID = /TT-\d{4}-\d{4}/
const SAMPLE_ID = 'TT-2017-0834'

/** UC-5 clinic dashboard (FR-CLN-01..03, FR-NEW-03). Live data from the clinic's own list: people registered here who
 *  agreed to share. A QR holds only the Tika ID; the dose is confirmed with POST /doses (source = clinic). */
export function ClinicScreen() {
  const { d, lang, notify } = useApp()
  const s = d.clinicS
  const [clinicId, setClinicId] = useState<string | null>(null)
  const [ov, setOv] = useState<ClinicOverview | null>(null)
  const [handoffs, setHandoffs] = useState<HandoffRow[]>([])
  const [failed, setFailed] = useState(false)
  const [overdueOnly, setOverdueOnly] = useState(false)
  const [sortDir, setSortDir] = useState<'desc' | 'asc'>('desc')
  const [search, setSearch] = useState('')
  const [sending, setSending] = useState(false)
  const [dialog, setDialog] = useState<{ kind: 'qr' } | { kind: 'confirm'; tikaId: string; row?: OverdueRow } | null>(null)

  const load = useCallback(async () => {
    try {
      const id = clinicId ?? (await api<MeOut>('clinic', '/me')).clinic_id
      if (!id) throw new ApiError(403, 'Not a clinic account')
      const [o, h] = await Promise.all([api<ClinicOverview>('clinic', `/clinics/${id}/overdue`), api<HandoffRow[]>('clinic', `/clinics/${id}/handoffs`)])
      setClinicId(id); setOv(o); setHandoffs(h); setFailed(false)
    } catch { setFailed(true) }
  }, [clinicId])
  useEffect(() => { load() }, [load])

  const live = ov !== null
  const q = search.trim().toLowerCase()
  const rows = (ov?.rows ?? []).filter(r => (!overdueOnly || r.days_overdue > 5) &&
    (!q || [r.name.en, r.name.bn, r.vaccine.en, r.vaccine.bn, r.tika_id].some(x => x.toLowerCase().includes(q))))
    .sort((a, b) => sortDir === 'desc' ? b.days_overdue - a.days_overdue : a.days_overdue - b.days_overdue)
  const sampleRows = [...clinicRows].sort((a, b) => sortDir === 'desc' ? b.days - a.days : a.days - b.days)
  const dateText = ov ? new Date(`${ov.clinic.today}T00:00:00`).toLocaleDateString(lang === 'bn' ? 'bn-BD' : 'en-GB', { weekday: 'long', day: 'numeric', month: 'short', year: 'numeric' }) : ''

  const sendAll = async () => {
    if (!ov || ov.rows.length === 0) return
    setSending(true)
    try {
      const r = await api<NudgeOut>('clinic', '/reminders/send', { method: 'POST', body: JSON.stringify({ tika_ids: ov.rows.map(x => x.tika_id) }) })
      const extra = r.no_contact ? ` · ${t(s.noContact, { n: r.no_contact }, lang)}` : ''
      notify((r.sms ? t(s.sent, { sms: r.sms }, lang) : s.sentNone) + extra)
      if (r.skipped) load()   // someone left the list since it loaded
    } catch (e) { notify(e instanceof ApiError ? e.message : s.offline) } finally { setSending(false) }
  }

  return <main className="content clinic-content">
    <div className="clinic-top"><div><div className="eyebrow">{t(s.eyebrow, { date: dateText.toUpperCase() }, lang)}</div><h1>{s.hello}</h1><p>{t(s.sub, { clinic: ov?.clinic.name ?? 'Mugda Ward 7 Clinic' }, lang)}</p></div>
      <div className="clinic-actions"><button className="btn outline" disabled={!live} onClick={() => setDialog({ kind: 'qr' })}><QrCode size={16}/> {s.scanQr}</button>
        <button className="btn primary" disabled={!live || sending || ov.rows.length === 0} onClick={sendAll}><Send size={15}/> {sending ? s.sending : t(s.sendAll, { n: ov?.rows.length ?? 0 }, lang)}</button></div></div>
    {failed && <div className="review-warning offline" role="status"><WifiOff size={16}/> {live ? s.offline : s.loadFailed} <button className="link-button" onClick={load}>{s.retry}</button></div>}
    <div className="kpi-grid">
      <Kpi label={s.kChildren} value={live ? num(ov.overdue_children, lang) : '—'} delta={live ? t(s.kChildrenDelta, { n: ov.rows.filter(r => r.age_years < 18 && r.days_overdue > 5).length }, lang) : ''} Icon={Baby} color="red-bg"/>
      <Kpi label={s.kAdults} value={live ? num(ov.adults_due_week, lang) : '—'} delta={live ? t(s.kAdultsDelta, { n: ov.overdue_adults }, lang) : ''} Icon={UsersRound} color="blue-bg"/>
      <Kpi label={s.kConfirmed} value={live ? num(ov.confirmed_today, lang) : '—'} delta={s.kConfirmedDelta} Icon={CheckCircle2} color="green-bg"/>
    </div>
    <div className="clinic-main-grid"><Card className="overdue-table-card">
      <div className="table-heading"><div><div className="eyebrow">{s.listEyebrow}</div><h2>{s.listTitle}</h2></div>
        <div className="filter-chips" role="group" aria-label={s.filter}><button className={!overdueOnly ? 'active' : ''} aria-pressed={!overdueOnly} onClick={() => setOverdueOnly(false)}>{s.all}</button><button className={overdueOnly ? 'active' : ''} aria-pressed={overdueOnly} onClick={() => setOverdueOnly(true)}><Filter size={12}/> {s.over5}</button></div></div>
      <div className="table-tools"><div className="search-field"><Search size={15}/><input placeholder={s.search} aria-label={s.search} value={search} onChange={e => setSearch(e.target.value)}/></div>{live && <span className="row-count">{t(s.showing, { n: rows.length, total: ov.rows.length }, lang)}</span>}</div>
      <div className="table-wrap"><table className="clinic-table"><thead><tr><th>{s.cName}</th><th>{s.cAge}</th><th>{s.cVaccine}</th><th aria-sort={sortDir === 'desc' ? 'descending' : 'ascending'}><button type="button" className="sort-header" onClick={() => setSortDir(x => x === 'desc' ? 'asc' : 'desc')} aria-label={`${s.cOverdue} · ${sortDir === 'desc' ? s.sortMost : s.sortLeast}`}>{s.cOverdue} {sortDir === 'desc' ? <ArrowDown size={13}/> : <ArrowUp size={13}/>}</button></th><th>{s.cPhone}</th><th></th></tr></thead><tbody>
        {!live && !failed && <tr><td colSpan={6} className="table-empty">{s.loading}</td></tr>}
        {!live && failed && sampleRows.map(row => <tr key={row.name}><td><b>{row.name}</b><small>{s.household}</small></td><td>{t(s.yr, { n: row.age }, lang)}</td><td>{row.vaccine}</td><td><span className={`overdue-days ${row.days > 5 ? 'critical' : ''}`}>{t(row.days === 1 ? s.dayLate : s.daysLate, { n: row.days }, lang)}</span></td><td className="phone-number">{row.phone}</td><td><button className="table-action" onClick={() => notify(s.offline)}>{s.markGiven}</button></td></tr>)}
        {live && ov.rows.length === 0 && <tr><td colSpan={6} className="table-empty">{s.nobody}</td></tr>}
        {live && ov.rows.length > 0 && rows.length === 0 && <tr><td colSpan={6} className="table-empty">{s.noMatch}</td></tr>}
        {rows.map(row => <tr key={row.tika_id}><td><b>{row.name[lang]}</b><small>{row.linked_family ? s.linked : s.household} · {row.tika_id}</small></td><td>{t(s.yr, { n: row.age_years }, lang)}</td><td>{row.vaccine[lang]} · {row.label}</td><td><span className={`overdue-days ${row.days_overdue > 5 ? 'critical' : ''}`}>{t(row.days_overdue === 1 ? s.dayLate : s.daysLate, { n: row.days_overdue }, lang)}</span></td><td className="phone-number">{row.phone_masked ?? '—'}</td><td><button className="table-action" onClick={() => setDialog({ kind: 'confirm', tikaId: row.tika_id, row })}>{s.markGiven}</button></td></tr>)}
      </tbody></table></div></Card>
      <div className="clinic-side"><HandoffCard rows={handoffs} live={live} onAnswered={load}/>
        <Card className="chart-card"><div className="chart-heading"><div><div className="eyebrow">{s.chartEyebrow}</div><h3>{s.chartTitle}</h3></div><span className="chart-key"><i/> {s.chartKey}</span></div><div className="chart-total"><b>{num(284, lang)}</b><small>{s.chartUnit}</small><span>+12%</span></div><div className="bar-chart">{[42, 63, 50, 78, 59, 88, 68, 96, 71, 82, 58, 74].map((v, i) => <div className="bar-col" key={i}><i style={{ height: `${v}%` }}/><span>{['1', '4', '8', '11', '15', '18', '22', '25', '29', '2', '5', '8'][i]}</span></div>)}</div><div className="chart-axis"><span>{s.chartMonths[0]}</span><span>{s.chartMonths[1]}</span></div></Card>
        <Card className="map-card"><div className="map-heading"><div><div className="eyebrow">{s.mapEyebrow}</div><h3>{s.mapTitle}</h3></div><span className="map-key"><i/> {s.mapKey}</span></div><div className="ward-map"><svg viewBox="0 0 320 156" role="img" aria-label={s.mapLabel}><path d="M12 23 87 12 108 47 70 78 22 70Z" fill="#a9d3f5"/><path d="m94 12 78 9 10 42-73-16Z" fill="#1fa971"/><path d="m188 20 80 6 20 38-96-1Z" fill="#e2f5ec"/><path d="m18 81 52 2 42-30 71 12-8 50-88 24-63-15Z" fill="#1b6fd1"/><path d="m186 68 95-2 22 50-73 20-51-17Z" fill="#a9d3f5"/><path d="m108 132 76-17 46 21-25 15-91-2Z" fill="#1fa971"/><path d="m79 39 13 13m94-27-8 15m-68 36 20 17m106-52 14 19M35 90l18 24m163-5 17 15" fill="none" stroke="#fff" strokeWidth="2" opacity=".65"/><circle cx="151" cy="79" r="8" fill="#0a2a4f" stroke="white" strokeWidth="3"/><circle cx="151" cy="79" r="2" fill="white"/></svg><span className="map-pin-label">{s.mapPin}</span></div><div className="coverage-foot"><span><i className="cov-high"/> {s.mapHigh}</span><span><i className="cov-mid"/> {s.mapMid}</span><span><i className="cov-low"/> {s.mapLow}</span></div></Card></div></div>
    <div className="clinic-bottom-note"><ShieldCheck size={15}/> {live ? s.privacyNote : s.sampleNote}</div>
    {dialog?.kind === 'qr' && <QrDialog onClose={() => setDialog(null)} onFound={id => setDialog({ kind: 'confirm', tikaId: id, row: ov?.rows.find(r => r.tika_id === id) })}/>}
    {dialog?.kind === 'confirm' && <ConfirmDialog tikaId={dialog.tikaId} row={dialog.row} onClose={() => setDialog(null)} onDone={() => { setDialog(null); load() }}/>}
  </main>
}

function Dialog({ onClose, children }: { onClose: () => void; children: ReactNode }) {
  useEffect(() => { const k = (e: KeyboardEvent) => { if (e.key === 'Escape') onClose() }; window.addEventListener('keydown', k); return () => window.removeEventListener('keydown', k) }, [onClose])
  return <div className="modal-backdrop" onMouseDown={e => { if (e.target === e.currentTarget) onClose() }}><div className="modal" role="dialog" aria-modal="true">
    <button className="modal-close" onClick={onClose} aria-label="Close"><X size={18}/></button>{children}</div></div>
}

type Detector = { detect: (v: HTMLVideoElement) => Promise<{ rawValue: string }[]> }

/** Camera scan with the browser's BarcodeDetector (Chrome, Edge, Android); a typed Tika ID always works too. */
function QrDialog({ onClose, onFound }: { onClose: () => void; onFound: (tikaId: string) => void }) {
  const { d } = useApp()
  const s = d.clinicS
  const video = useRef<HTMLVideoElement>(null)
  const found = useRef(onFound)
  found.current = onFound
  const [cam, setCam] = useState<'starting' | 'on' | 'none'>('starting')
  const [typed, setTyped] = useState('')
  const [bad, setBad] = useState(false)

  useEffect(() => {
    const BD = (window as unknown as { BarcodeDetector?: new (o: { formats: string[] }) => Detector }).BarcodeDetector
    if (!BD || !navigator.mediaDevices?.getUserMedia) { setCam('none'); return }
    let stopped = false, timer = 0, stream: MediaStream | null = null
    const detector = new BD({ formats: ['qr_code'] })
    navigator.mediaDevices.getUserMedia({ video: { facingMode: 'environment' } }).then(st => {
      if (stopped) { st.getTracks().forEach(x => x.stop()); return }
      stream = st
      const v = video.current
      if (!v) return
      v.srcObject = st
      v.play().catch(() => { /* autoplay blocked: the typed ID still works */ })
      setCam('on')
      const tick = async () => {
        if (stopped) return
        try {
          const id = (await detector.detect(v)).map(c => c.rawValue.toUpperCase().match(TIKA_ID)?.[0]).find(Boolean)
          if (stopped) return
          if (id) { found.current(id); return }
        } catch { /* frame not ready */ }
        timer = window.setTimeout(tick, 300)
      }
      tick()
    }).catch(() => setCam('none'))
    return () => { stopped = true; clearTimeout(timer); stream?.getTracks().forEach(x => x.stop()) }
  }, [])

  const open = (raw: string) => {
    const id = raw.toUpperCase().match(TIKA_ID)?.[0]
    if (id) onFound(id); else setBad(true)
  }

  return <Dialog onClose={onClose}><div className="modal-icon blue-bg"><QrCode size={21}/></div><div className="eyebrow">{s.qrEyebrow}</div><h2>{s.qrTitle}</h2><p>{s.qrSub}</p>
    {cam !== 'none' && <div className="qr-video"><video ref={video} muted playsInline/>{cam === 'starting' && <span>{s.qrStarting}</span>}</div>}
    {cam === 'none' && <div className="review-warning offline" role="status">{s.qrNoCamera}</div>}
    <form onSubmit={e => { e.preventDefault(); open(typed) }}><label className="field-label" htmlFor="qr-typed">{s.qrType}</label>
      <input id="qr-typed" className="input" placeholder="TT-0000-0000" value={typed} autoComplete="off" onChange={e => { setTyped(e.target.value); setBad(false) }}/>
      {bad && <div className="review-warning error" role="alert">{s.qrBad}</div>}
      <div className="modal-actions"><button type="button" className="btn outline" onClick={() => open(SAMPLE_ID)}>{s.qrSample}</button><button type="submit" className="btn primary">{s.qrOpen}</button></div></form>
  </Dialog>
}

/** Loads the record as the clinic (audited, consent-checked) and records one dose: either an open dose of the
 *  national schedule, or any other catalogue vaccine the clinic gives (travel, private), numbered after earlier doses.
 *  The vial comes from the clinic's own stock, earliest expiry first (FR-CVM-05). */
export function ConfirmDialog({ tikaId, row, onClose, onDone }: { tikaId: string; row?: OverdueRow; onClose: () => void; onDone: () => void }) {
  const { d, lang, notify } = useApp()
  const s = d.clinicS
  const [p, setP] = useState<ProfileOut | null>(null)
  const [err, setErr] = useState<string | null>(null)
  const [mode, setMode] = useState<'schedule' | 'other'>('schedule')
  const [pick, setPick] = useState('')
  const [other, setOther] = useState('')
  const [otherNo, setOtherNo] = useState('1')
  const [catalogue, setCatalogue] = useState<ClinicVaccineRow[] | null>(null)
  const [date, setDate] = useState('')
  const [saving, setSaving] = useState(false)
  const [lots, setLots] = useState<GiveLot[] | null>(null)
  const [lot, setLot] = useState('')        // '' = not from our stock
  const [route, setRoute] = useState('')
  const [site, setSite] = useState('')
  const clinicId = useAuth().account('clinic')?.clinic_id
  const want = row ? `${row.vaccine_code}|${row.dose_no}` : ''   // a string, so a list reload does not refetch
  const code = mode === 'schedule' ? pick.split('|')[0] : other

  useEffect(() => {
    let stop = false
    api<ProfileOut>('clinic', `/persons/${tikaId}`).then(r => {
      if (stop) return
      setP(r); setDate(r.today)
      const open = r.doses.filter(x => !x.given && x.due_date)
      const first = (want && open.find(x => `${x.vaccine_code}|${x.dose_no}` === want)) || open.find(x => x.status === 'overdue' || x.status === 'due') || open[0]
      if (first) setPick(`${first.vaccine_code}|${first.dose_no}`)
      else setMode('other')
    }).catch(e => { if (!stop) setErr(e instanceof ApiError && e.status === 404 ? s.cfNotFound : e instanceof ApiError ? e.message : s.offline) })
    return () => { stop = true }
  }, [tikaId, want, s])

  // Other vaccines: the shared catalogue minus the schedule's own vaccines; this clinic's offers first.
  useEffect(() => {
    if (mode !== 'other' || catalogue || !clinicId) return
    api<ClinicVaccinesOut>('clinic', `/clinics/${clinicId}/vaccines`).then(r => setCatalogue(r.rows)).catch(() => setCatalogue([]))
  }, [mode, catalogue, clinicId])
  const scheduleCodes = new Set(p?.doses.map(x => x.vaccine_code) ?? [])
  const choices = (catalogue ?? []).filter(v => !scheduleCodes.has(v.code))
    .sort((a, b) => Number(Boolean(b.offer?.active)) - Number(Boolean(a.offer?.active)) || a.name.en.localeCompare(b.name.en))
  const pickOther = (c: string) => {
    setOther(c)
    const prev = (p?.other_doses ?? []).filter(x => x.vaccine_code === c).map(x => x.dose_no)
    setOtherNo(String(prev.length ? Math.max(...prev) + 1 : 1))
  }

  // FR-CVM-05: the lots this clinic may give for the chosen vaccine, earliest expiry first; the first is suggested.
  useEffect(() => {
    if (!code || !clinicId) { setLots(null); setLot(''); return }
    let stop = false
    setLots(null); setLot('')
    api<GiveLot[]>('clinic', `/clinics/${clinicId}/stock/give/${code}`).then(r => { if (!stop) { setLots(r); setLot(r[0]?.id ?? '') } }).catch(() => { if (!stop) setLots([]) })
    return () => { stop = true }
  }, [code, clinicId])

  const open = p ? p.doses.filter(x => !x.given && x.due_date) : []
  const name = p ? (lang === 'bn' ? p.name_bn : p.name_en) : row?.name[lang] ?? tikaId
  const doseNo = mode === 'schedule' ? Number(pick.split('|')[1]) : Number(otherNo)
  const ready = Boolean(p && code && date && doseNo >= (mode === 'schedule' ? 0 : 1) && doseNo <= 60)
  const save = async () => {
    setSaving(true)
    try {
      const r = await api<DosesOut>('clinic', '/doses', { method: 'POST', body: JSON.stringify({ tika_id: tikaId, source: 'clinic', doses: [{ vaccine_code: code, dose_no: doseNo, date, lot_id: lot || null, route: route || null, site: site || null }] }) })
      notify(r.saved ? t(s.cfDone, { name }, lang) : s.cfKept)
      onDone()
    } catch (e) { setErr(e instanceof ApiError ? e.message : s.offline); setSaving(false) }
  }

  return <Dialog onClose={onClose}><div className="modal-icon green-bg"><Syringe size={21}/></div><div className="eyebrow">{s.cfEyebrow}</div><h2>{s.cfTitle}</h2>
    <p>{t(s.cfSub, { name }, lang)} <small className="muted-copy">({tikaId})</small></p>
    {err && <div className="review-warning error" role="alert">{err}</div>}
    {!p && !err && <p className="muted-copy">{s.loading}</p>}
    {p && <>
      <div className="filter-chips" role="group" aria-label={s.cfDose}>
        <button className={mode === 'schedule' ? 'active' : ''} aria-pressed={mode === 'schedule'} onClick={() => setMode('schedule')}>{s.cfModeSchedule}</button>
        <button className={mode === 'other' ? 'active' : ''} aria-pressed={mode === 'other'} onClick={() => setMode('other')}>{s.cfModeOther}</button>
      </div>
      {mode === 'schedule' && (open.length === 0 ? <p className="muted-copy">{s.cfNone}</p> : <>
        <label className="field-label" htmlFor="cf-dose">{s.cfDose}</label>
        <select id="cf-dose" className="input" value={pick} onChange={e => setPick(e.target.value)}>{open.map(x => <option key={`${x.vaccine_code}|${x.dose_no}`} value={`${x.vaccine_code}|${x.dose_no}`}>{x.vaccine[lang]} · {x.label} · {x.status === 'overdue' ? s.cfOverdue : t(s.cfDue, { date: x.due_date ?? '' }, lang)}</option>)}</select>
      </>)}
      {mode === 'other' && <>
        <label className="field-label" htmlFor="cf-other">{s.cfOtherVaccine}</label>
        <select id="cf-other" className="input" value={other} disabled={!catalogue} onChange={e => pickOther(e.target.value)}>
          <option value="" disabled>{catalogue ? '—' : s.loading}</option>
          {choices.map(v => <option key={v.code} value={v.code}>{v.name[lang]}{v.offer?.active ? ` · ${s.cfOffered}` : ''}</option>)}</select>
        <small className="muted-copy">{s.cfOtherHint}</small>
        <label className="field-label" htmlFor="cf-otherno">{s.cfDoseNo}</label>
        <input id="cf-otherno" className="input" type="number" min={1} max={20} value={otherNo} onChange={e => setOtherNo(e.target.value)}/>
      </>}
      <label className="field-label" htmlFor="cf-date">{s.cfDate}</label>
      <input id="cf-date" className="input" type="date" max={p.today} value={date} onChange={e => setDate(e.target.value)}/>
      {code && <>
        <label className="field-label" htmlFor="cf-lot">{s.cfLot}</label>
        <select id="cf-lot" className="input" value={lot} disabled={lots === null} onChange={e => setLot(e.target.value)}>
          {(lots ?? []).map(l => <option key={l.id} value={l.id}>{l.brand} · {l.lot_no} · {t(s.cfLeft, { n: num(l.balance, lang), date: l.expires_on }, lang)}</option>)}
          <option value="">{s.cfNoStock}</option></select>
        <small className="muted-copy">{lots && lots.length === 0 ? s.cfNoLots : s.cfLotHint}</small>
      </>}
      <div className="grid grid-cols-2 gap-2">
        <div><label className="field-label" htmlFor="cf-route">{s.cfRoute}</label>
          <select id="cf-route" className="input" value={route} onChange={e => setRoute(e.target.value)}><option value="">—</option>
            {(Object.keys(s.routes) as (keyof typeof s.routes)[]).map(k => <option key={k} value={k}>{s.routes[k]}</option>)}</select></div>
        <div><label className="field-label" htmlFor="cf-site">{s.cfSite}</label>
          <select id="cf-site" className="input" value={site} onChange={e => setSite(e.target.value)}><option value="">—</option>
            {(Object.keys(s.sites) as (keyof typeof s.sites)[]).map(k => <option key={k} value={k}>{s.sites[k]}</option>)}</select></div>
      </div>
    </>}
    <div className="modal-actions"><button className="btn outline" onClick={onClose}>{s.cfCancel}</button>
      <button className="btn primary" disabled={!ready || saving} onClick={save}>{saving ? s.cfSaving : <>{s.cfConfirm} <Check size={15}/></>}</button></div>
  </Dialog>
}

/** FR-NEW-03: questions Ask Tika handed to this clinic; the answer goes to the family by SMS. */
function HandoffCard({ rows, live, onAnswered }: { rows: HandoffRow[]; live: boolean; onAnswered: () => void }) {
  const { d, lang, notify } = useApp()
  const s = d.clinicS
  const [draft, setDraft] = useState<Record<string, string>>({})
  const [busy, setBusy] = useState<string | null>(null)
  const open = rows.filter(r => r.status === 'open')
  const answer = async (id: string) => {
    setBusy(id)
    try {
      await api<HandoffAnswerOut>('clinic', `/handoffs/${id}/answer`, { method: 'POST', body: JSON.stringify({ answer: (draft[id] ?? '').trim() }) })
      notify(s.hoSent); setDraft(x => ({ ...x, [id]: '' })); onAnswered()
    } catch (e) { notify(e instanceof ApiError ? e.message : s.offline) } finally { setBusy(null) }
  }
  return <Card className="handoff-card"><div className="chart-heading"><div><div className="eyebrow">{s.hoEyebrow}</div><h3>{s.hoTitle}</h3></div>{open.length > 0 && <span className="status-tag soon">{t(s.hoOpen, { n: open.length }, lang)}</span>}</div>
    {live && rows.length === 0 && <p className="muted-copy">{s.hoEmpty}</p>}
    {rows.slice(0, 5).map(h => <div className="handoff-row" key={h.id}>
      <div className="handoff-q"><MessageCircleQuestion size={15}/><span><b>{h.name ? h.name[lang] : s.hoUnknown}</b><small>{h.question}</small></span></div>
      {h.status === 'open' ? <form onSubmit={e => { e.preventDefault(); answer(h.id) }}>
        <textarea className="input handoff-input" aria-label={s.hoAnswer} placeholder={s.hoAnswer} maxLength={320} value={draft[h.id] ?? ''} onChange={e => setDraft(x => ({ ...x, [h.id]: e.target.value }))}/>
        <div className="handoff-actions"><small className="muted-copy">{s.hoHint}</small><button className="btn primary" disabled={busy === h.id || (draft[h.id] ?? '').trim().length < 2}>{s.hoSend}</button></div>
      </form> : <small className="handoff-answer"><Check size={12}/> {s.hoAnswered}: {h.answer}</small>}
    </div>)}
  </Card>
}
