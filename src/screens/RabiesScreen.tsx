import { useCallback, useEffect, useState } from 'react'
import { ArrowRight, Bell, Check, Clock, FastForward, MapPin, MessageSquare, Phone, RotateCcw, ShieldCheck, AlertTriangle, Footprints, WifiOff } from 'lucide-react'
import { hospitals } from '../data/mock'
import { Card } from '../components/Shell'
import { initials, statusClass } from '../app/ui'
import { useApp } from '../app/AppContext'
import { useFamily } from '../app/FamilyData'
import { api, ApiError } from '../api/client'
import { relativeDay } from '../api/adapters'
import type { ClockOut, Facility, PepCourseOut, ProfileOut } from '../api/types'
import { doseLabel, fmtDate, num, t } from '../i18n'

/** UC-3 rabies mode (FR-RAB-01/02): first aid, nearest rabies facilities, the PEP course, who is alerted if a dose
 *  is missed, and (demo only) a clock fast-forward that makes the reminder job send the missed-dose SMS. */
export function RabiesScreen() {
  const { go, d, lang, notify, selected, setSelected } = useApp()
  const { people, live, reload } = useFamily()
  const s = d.rabiesS
  const person = people.find(p => p.id === selected.id) ?? selected
  const first = person.name.split(' ')[0]
  const [profile, setProfile] = useState<ProfileOut | null>(null)
  const [facilities, setFacilities] = useState<Facility[] | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [version, setVersion] = useState(0)

  useEffect(() => { api<Facility[]>('family', '/facilities?service=rabies').then(setFacilities).catch(() => setFacilities(null)) }, [])
  useEffect(() => {
    if (!live) return
    let cancelled = false
    setProfile(null)  // never act on the previous person's course while the new one loads
    api<ProfileOut>('family', `/persons/${person.id}`).then(p => { if (!cancelled) setProfile(p) }).catch(() => { if (!cancelled) setProfile(null) })
    return () => { cancelled = true }
  }, [person.id, live, version])

  const fail = (e: unknown) => setError(e instanceof ApiError && e.status ? e.message : d.regS.offline)
  const pep = profile?.doses.filter(x => x.vaccine_code === 'RABIES') ?? []
  const open = pep.find(x => !x.given)
  const escalation = profile?.alert_recipients.filter(r => r.role === 'escalation' && r.name_en) ?? []
  const firstOnes = profile?.alert_recipients.filter(r => r.role === 'first' && r.name_en) ?? []
  const nameOf = (r: { name_en: string | null; name_bn: string | null }) => ((lang === 'bn' ? r.name_bn : r.name_en) ?? '').split(' ')[0]

  async function start() {
    setBusy(true); setError('')
    try {
      const out = await api<PepCourseOut>('family', '/rabies/start', { method: 'POST', body: JSON.stringify({ tika_id: person.id, facility_id: facilities?.[0]?.id }) })
      notify(out.created ? t(s.started, { name: first }, lang) : t(s.running, { name: first }, lang))
      setVersion(v => v + 1); reload()
    } catch (e) { fail(e) } finally { setBusy(false) }
  }

  const advance = useCallback(async (minutes: number) => {
    setBusy(true); setError('')
    try {
      const c = await api<ClockOut>('family', '/demo/advance-clock', { method: 'POST', body: JSON.stringify({ minutes }) })
      notify(t(s.clockMoved, { n: c.sent }, lang))
      setVersion(v => v + 1); reload()
    } catch (e) { fail(e) } finally { setBusy(false) }
  }, [lang, notify, reload, s])

  /** Minutes from the server's (demo) now to 5 past midnight after the due day: the moment the dose counts as missed. */
  async function skipToMissed() {
    if (!open?.due_date || busy) return
    setBusy(true)
    const c = await api<ClockOut>('family', '/demo/clock').catch(e => { fail(e); return null })
    setBusy(false)
    if (!c) return
    const missedAt = Date.parse(`${open.due_date}T00:05:00+06:00`) + 86400000
    await advance(Math.max(1, Math.ceil((missedAt - Date.parse(c.now)) / 60000)))
  }

  async function resetClock() {
    setBusy(true)
    try { await api<ClockOut>('family', '/demo/reset-clock', { method: 'POST' }); setVersion(v => v + 1); reload(); notify(s.clockReset) }
    catch (e) { fail(e) } finally { setBusy(false) }
  }

  const list = facilities ?? hospitals.map((h, i) => ({ id: String(i), name: h.name, ward: '', services: ['rabies'], hours: h.open, phone: null, distance_km: parseFloat(h.distance) }))

  return <main className="content">
    {!live && <div className="review-warning offline" role="status"><WifiOff size={16}/> {d.offlineSample}</div>}
    <div className="rabies-header"><div className="rabies-icon"><AlertTriangle size={24}/></div><div><div className="eyebrow">{s.eyebrow}</div><h1>{d.rabies} · {person.name}</h1><p>{s.subtitle}</p></div></div>
    <div className="who-picker">{people.map(p => <button key={p.id} className={person.id === p.id ? 'selected' : ''} aria-pressed={person.id === p.id} onClick={() => setSelected(p)}><span className={`person-avatar ${statusClass[p.status]}`}>{initials(p.name)}</span>{p.name.split(' ')[0]}</button>)}</div>
    {error && <div className="review-warning error" role="alert"><AlertTriangle size={16}/> {error}</div>}
    <div className="rabies-layout"><div>
      <Card className="first-aid"><div className="first-aid-head"><span className="first-aid-icon"><Footprints size={19}/></span><div><div className="eyebrow">{s.doFirst}</div><h2>{s.wash}</h2></div></div><p>{s.washText}</p><div className="wash-timer"><div className="timer-circle">{num(15, lang)}<small>{s.min}</small></div><span><b>{s.everyMinute}</b><small>{s.everyMinuteText}</small></span></div></Card>
      <div className="section-row"><h2>{s.nearby}</h2><span className="location-chip"><MapPin size={13}/> {s.location}</span></div>
      <div className="hospital-list">{list.map((h, i) => <Card className="hospital-row" key={h.id}><div className="hospital-marker">{num(i + 1, lang)}</div><div><b>{h.name}</b><small><MapPin size={12}/>{h.distance_km != null ? t(s.away, { km: h.distance_km.toLocaleString(lang === 'bn' ? 'bn-BD' : 'en-GB') }, lang) : ''}{h.hours ? ` · ${h.hours}` : ''}</small></div>{h.phone ? <a className="call-button" href={`tel:${h.phone}`} aria-label={t(s.callPlace, { name: h.name }, lang)}><Phone size={16}/></a> : <button className="call-button" onClick={() => notify(s.noPhone)} aria-label={t(s.callPlace, { name: h.name }, lang)}><Phone size={16}/></button>}</Card>)}</div>
    </div>
    <aside>
      <Card className="dose-tracker"><div className="eyebrow">{t(s.course, { name: first.toUpperCase() }, lang)}</div><h2>{s.vaccine}</h2>
        {pep.length === 0 ? <>
          <p>{t(s.noCourse, { name: first }, lang)}</p>
          <button className="btn primary full" disabled={busy || !live} onClick={start}>{s.start} <ArrowRight size={15}/></button>
        </> : <>
          <p>{t(s.courseText, { n: pep.length }, lang)}</p>
          <div className="dose-track">{pep.map((x, i) => {
            const cls = x.given ? 'complete' : x === open ? 'next' : ''
            const when = x.given ? `${fmtDate(x.given.date, lang)} · ${s.done}` : x.due_date ? `${fmtDate(x.due_date, lang)} · ${relativeDay(x.due_date, profile!.today, d, lang)}` : ''
            return <div className={`dose-step ${cls} ${x.status === 'overdue' ? 'late' : ''}`} key={x.dose_no}><span>{x.given ? <Check size={14}/> : num(i + 1, lang)}</span><div><b>{doseLabel(x.label.split(' · ')[1] ?? x.label, lang)}</b><small>{when}{x.status === 'overdue' && ` · ${d.status.overdue}`}</small></div></div>
          })}</div>
          {open && <div className="escalation"><Bell size={15}/><span>{t(s.ifMissed, { n: open.dose_no }, lang)}<small>{escalation.length ? t(s.smsTo, { names: escalation.map(nameOf).join(', '), first: firstOnes.map(nameOf).join(', ') || first }, lang) : s.noEscalation}</small></span><ArrowRight size={14}/></div>}
        </>}
        <button className="btn soft full" onClick={() => go('reminders')}><MessageSquare size={15}/> {s.smsLog}</button>
      </Card>
      {live && pep.length > 0 && <Card className="demo-clock"><div className="eyebrow"><Clock size={12}/> {s.demoEyebrow}</div><p>{s.demoText}</p>
        <div className="demo-clock-actions">
          <button className="btn outline" disabled={busy} onClick={skipToMissed}><FastForward size={15}/> {s.skipMissed}</button>
          <button className="btn outline" disabled={busy} onClick={() => advance(12 * 60)}><FastForward size={15}/> {s.plus12}</button>
          <button className="btn soft" disabled={busy} onClick={resetClock}><RotateCcw size={15}/> {s.resetClock}</button>
        </div></Card>}
      <Card className="emergency-note"><ShieldCheck size={17}/><span>{s.note}</span></Card>
    </aside></div>
  </main>
}
