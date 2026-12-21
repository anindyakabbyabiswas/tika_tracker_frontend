import { useCallback, useEffect, useMemo, useState } from 'react'
import { CalendarClock, Check, CheckCircle2, Clock3, FileDown, Info, Plus, Syringe } from 'lucide-react'
import { Card, PageTitle } from '../components/Shell'
import { FindClinicDialog, fmtWhen } from '../components/FindClinicDialog'
import { useApp } from '../app/AppContext'
import { useFamily, useProfile } from '../app/FamilyData'
import { api, apiBlob } from '../api/client'
import type { AppointmentRow, PlanItemOut, ScheduleItem } from '../api/types'
import { num, t } from '../i18n'

type Row = { key: string; date: string; vaccine: string; code: string; label: string; status: ScheduleItem['status']; how: 'verified' | 'self' | 'scan' | null; place: string | null }

/** Family > My vaccinations (FR-MYV-04): doses completed, upcoming and overdue, progress per vaccine, a timeline of every
 *  dose with how each is known, what the national schedule recommends, the personal plan, bookings, the PDF download.
 *  "Recommended" comes only from the national schedule; the app never says what anyone should take. */
export function MyVaccinationsScreen() {
  const { d, lang, back, go, selected, setScanFor, notify } = useApp()
  const s = d.myvS
  const { people, meId } = useFamily()
  const [who, setWho] = useState(people.some(p => p.id === selected.id) ? selected.id : meId)
  const picked = people.find(p => p.id === who) ?? people[0]
  const { profile, loading } = useProfile(picked)
  const [plan, setPlan] = useState<PlanItemOut[]>([])
  const [appts, setAppts] = useState<AppointmentRow[]>([])
  const [book, setBook] = useState<string | null>(null)
  const [pdfBusy, setPdfBusy] = useState(false)
  const [pdfError, setPdfError] = useState(false)

  const loadSide = useCallback(() => {
    api<{ items: PlanItemOut[] }>('family', `/persons/${who}/vaccine-plan`).then(r => setPlan(r.items)).catch(() => setPlan([]))
    api<AppointmentRow[]>('family', '/me/appointments').then(r => setAppts(r.filter(a => a.tika_id === who))).catch(() => setAppts([]))
  }, [who])
  useEffect(loadSide, [loadSide])

  const doses = profile?.doses ?? []
  const name = (x: { en: string; bn: string }) => lang === 'bn' ? x.bn : x.en
  const how = (src: string | undefined): Row['how'] => src === 'clinic' ? 'verified' : src === 'scan' ? 'scan' : 'self'
  const counts = useMemo(() => ({
    done: doses.filter(x => x.status === 'given').length + (profile?.other_doses?.length ?? 0),
    upcoming: doses.filter(x => ['upcoming', 'due_soon', 'due'].includes(x.status)).length,
    overdue: doses.filter(x => ['overdue', 'missed'].includes(x.status)).length,
  }), [doses, profile])
  const series = useMemo(() => {
    const m = new Map<string, { code: string; name: string; given: number; total: number }>()
    for (const x of doses) {
      const e = m.get(x.vaccine_code) ?? { code: x.vaccine_code, name: name(x.vaccine), given: 0, total: 0 }
      e.total += 1; if (x.status === 'given') e.given += 1
      m.set(x.vaccine_code, e)
    }
    return [...m.values()]
  }, [doses, lang])   // eslint-disable-line react-hooks/exhaustive-deps
  const timeline: Row[] = useMemo(() => [
    ...doses.map((x, i) => ({ key: `s${i}`, date: x.given?.date ?? x.due_date ?? '', vaccine: name(x.vaccine), code: x.vaccine_code, label: x.label, status: x.status,
      how: x.given ? how(x.given.source) : null, place: x.given?.place ?? null })),
    ...(profile?.other_doses ?? []).map((o, i) => ({ key: `o${i}`, date: o.date, vaccine: name(o.vaccine), code: o.vaccine_code,
      label: t(d.profileS.doseN, { n: String(o.dose_no) }, lang), status: 'given' as const, how: how(o.source), place: null })),
  ].sort((a, b) => a.date.localeCompare(b.date)), [doses, profile, lang, d])   // eslint-disable-line react-hooks/exhaustive-deps
  const recommended = doses.filter(x => ['due', 'overdue', 'due_soon'].includes(x.status))
  const seen = new Set<string>()
  const upcomingAppts = appts.filter(a => a.status === 'booked')
  const recUnique = recommended.filter(x => !seen.has(x.vaccine_code) && !!seen.add(x.vaccine_code))

  const download = async () => {
    setPdfBusy(true); setPdfError(false)
    try {
      const blob = await apiBlob('family', `/persons/${who}/history.pdf`)
      const url = URL.createObjectURL(blob)
      const a = document.createElement('a'); a.href = url; a.download = `vaccination-history-${who}.pdf`; document.body.appendChild(a); a.click(); a.remove()
      setTimeout(() => URL.revokeObjectURL(url), 5000)
    } catch { setPdfError(true) } finally { setPdfBusy(false) }
  }
  const cancel = async (a: AppointmentRow) => {
    try { await api('family', `/appointments/${a.id}`, { method: 'DELETE' }); notify(d.apptS.cancelled); loadSide() } catch { notify(d.regS.offline) }
  }
  const tag = (st: ScheduleItem['status']) => st === 'given' ? 'good' : st === 'overdue' || st === 'missed' ? 'late' : st === 'due' ? 'soon' : st === 'due_soon' ? 'today' : 'muted'

  return <main className="content profile-content my-vax">
    <PageTitle eyebrow={s.eyebrow} title={s.title} subtitle={s.subtitle} back={back('home')}/>
    <div className="my-vax-top">
      <label className="field-label" htmlFor="mv-who">{s.person}</label>
      <select id="mv-who" className="input" value={who} onChange={e => setWho(e.target.value)}>{people.map(p => <option key={p.id} value={p.id}>{p.name}</option>)}</select>
      <div className="my-vax-actions">
        <button className="btn outline" onClick={download} disabled={pdfBusy}><FileDown size={14}/> {s.pdf}</button>
        <button className="btn soft" onClick={() => { setScanFor(picked); go('scan') }}><Plus size={14}/> {s.addPast}</button>
        <button className="btn soft" onClick={() => go('vaccines')}><Syringe size={14}/> {s.browse}</button>
      </div>
      {pdfError && <div className="review-warning error" role="alert">{s.pdfFailed}</div>}
    </div>
    {loading && !profile && <p className="muted-copy">{d.authS.loading}</p>}
    {profile && <>
      <div className="my-vax-tiles">
        <Card className="mv-tile good"><CheckCircle2 size={18}/><strong>{num(counts.done, lang)}</strong><span>{s.done}</span></Card>
        <Card className="mv-tile blue"><Clock3 size={18}/><strong>{num(counts.upcoming, lang)}</strong><span>{s.upcoming}</span></Card>
        <Card className="mv-tile late"><Clock3 size={18}/><strong>{num(counts.overdue, lang)}</strong><span>{s.overdue}</span></Card>
      </div>

      <div className="section-row"><h2>{s.recommended}</h2></div>
      <Card>
        {recUnique.length === 0 && <p className="muted-copy">{s.recNone}</p>}
        {recUnique.map(x => {
          const booked = upcomingAppts.find(a => a.vaccine_code === x.vaccine_code)
          return <div className="rec-row" key={x.vaccine_code}>
            <span><b>{name(x.vaccine)} · {x.label}</b><small>{booked ? `${d.apptS.status.booked}: ${booked.clinic_name}, ${fmtWhen(booked.slot_start, lang)}` : x.due_date ? t(s.dueOn, { date: x.due_date }, lang) : ''}</small></span>
            <span className={`status-tag ${tag(x.status)}`}>{d.doseStatus[x.status]}</span>
            {!booked && <button className="btn primary" onClick={() => setBook(x.vaccine_code)}><CalendarClock size={14}/> {s.book}</button>}</div>
        })}
        <p className="privacy-line"><Info size={14}/> {s.recNote}</p>
      </Card>

      {upcomingAppts.length > 0 && <><div className="section-row"><h2>{s.appts}</h2></div>
        <Card>{upcomingAppts.map(a => <div className="rec-row" key={a.id}>
          <span><b>{name(a.vaccine)}</b><small>{a.clinic_name} · {fmtWhen(a.slot_start, lang)}</small></span>
          <span className="status-tag good">{d.apptS.status[a.status]}</span>
          {a.can_cancel && <button className="btn outline" onClick={() => cancel(a)}>{d.apptS.cancel}</button>}</div>)}</Card></>}

      {series.length > 0 && <><div className="section-row"><h2>{s.series}</h2></div>
        <Card className="series-card">{series.map(x => <div className="series-row" key={x.code}>
          <span><b>{x.name}</b><small>{t(s.ofN, { a: num(x.given, lang), b: num(x.total, lang) }, lang)}</small></span>
          <div className="progress-line" role="progressbar" aria-label={x.name} aria-valuemin={0} aria-valuemax={x.total} aria-valuenow={x.given}><i style={{ width: `${x.total ? Math.round(100 * x.given / x.total) : 0}%` }}/></div></div>)}</Card></>}

      <div className="section-row"><h2>{s.timeline}</h2></div>
      <Card className="timeline-card">
        {timeline.length === 0 && <p className="muted-copy">{s.noDoses}</p>}
        {timeline.map(r => <div className={`timeline-row ${r.status === 'given' ? 'done' : r.status === 'missed' ? 'overdue' : r.status}`} key={r.key}>
          <div className="timeline-mark">{r.status === 'given' ? <Check size={13}/> : <Clock3 size={13}/>}</div>
          <div className="timeline-details"><div className="dose-head"><b>{r.vaccine}</b><span className={`status-tag ${tag(r.status)}`}>{d.doseStatus[r.status]}</span></div>
            <span>{r.label}{r.date ? ` · ${r.date}` : ''}</span>
            {(r.how || r.place) && <small>{[r.how ? s.how[r.how] : null, r.place].filter(Boolean).join(' · ')}</small>}</div></div>)}
      </Card>

      <div className="section-row"><h2>{s.plan}</h2></div>
      <Card>
        {plan.length === 0 && <p className="muted-copy">{s.planNone}</p>}
        {plan.map(x => <div className="rec-row" key={x.vaccine_code}>
          <span><b>{name(x.vaccine)}</b><small>{d.vaxS.plan[x.status as keyof typeof d.vaxS.plan] ?? x.status}</small></span>
          {x.status !== 'contraindicated' && x.status !== 'declined' && !upcomingAppts.some(a => a.vaccine_code === x.vaccine_code) && <button className="btn outline" onClick={() => setBook(x.vaccine_code)}><CalendarClock size={14}/> {s.book}</button>}</div>)}
        <p className="privacy-line"><Info size={14}/> {s.planNote}</p>
      </Card>
    </>}
    {book && <FindClinicDialog code={book} defaultWho={who} onClose={() => setBook(null)} onBooked={loadSide}/>}
  </main>
}
