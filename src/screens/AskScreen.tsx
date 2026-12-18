import { useEffect, useRef, useState, type FormEvent } from 'react'
import { AlertTriangle, BellRing, Bot, ExternalLink, Phone, Send, UserRound, WifiOff } from 'lucide-react'
import { Card, PageTitle } from '../components/Shell'
import { initials, statusClass } from '../app/ui'
import { useApp } from '../app/AppContext'
import { useFamily } from '../app/FamilyData'
import { api, ApiError } from '../api/client'
import type { AskOut, EmergencyAlertOut, HandoffOut } from '../api/types'
import { num, t } from '../i18n'

/** UC-4 Ask Tika (FR-AST-01..04, FR-NEW-03). The API decides everything safety-related: emergency signs get a fixed
 *  message before any AI runs, answers come only from reviewed sources with citations. This screen adds the
 *  call buttons and the family alert: after an emergency it alerts the closest relative by SMS after a 10-second
 *  countdown the user can cancel or skip. */
type Msg = { id: number; who: 'me'; text: string } | { id: number; who: 'tika'; out: AskOut; subject: string; question: string }
type AlertState = { phase: 'counting'; until: number } | { phase: 'done'; text: string } | { phase: 'cancelled' }

export function AskScreen() {
  const { d, lang, go, back } = useApp()
  const { people, meId, live } = useFamily()
  const s = d.askS
  const [subject, setSubject] = useState(meId)
  const [question, setQuestion] = useState('')
  const [msgs, setMsgs] = useState<Msg[]>([])
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [alerts, setAlerts] = useState<Record<number, AlertState>>({})
  const [handoffs, setHandoffs] = useState<Record<number, string>>({})
  const nextId = useRef(1)
  const endRef = useRef<HTMLDivElement>(null)

  useEffect(() => { if (meId && !subject) setSubject(meId) }, [meId, subject])
  useEffect(() => { endRef.current?.scrollIntoView?.({ behavior: 'smooth', block: 'end' }) }, [msgs, alerts])

  // Family alert countdown: each alert has a deadline; one interval checks them, so typing or other re-renders never
  // delay it. Leaving the screen does not cancel a running countdown: the alert is sent at once instead.
  const [, setTick] = useState(0)
  const alertsRef = useRef(alerts); alertsRef.current = alerts
  const sendRef = useRef<(id: number) => Promise<void>>(async () => {})
  const fired = useRef(new Set<number>())
  const anyCounting = Object.values(alerts).some(a => a.phase === 'counting')
  const fireDue = (all: boolean) => Object.entries(alertsRef.current).forEach(([key, a]) => {
    const id = Number(key)
    if (a.phase === 'counting' && (all || a.until <= Date.now()) && !fired.current.has(id)) { fired.current.add(id); void sendRef.current(id) }
  })
  useEffect(() => {
    if (!anyCounting) return
    const iv = setInterval(() => { fireDue(false); setTick(n => n + 1) }, 250)
    return () => clearInterval(iv)
  }, [anyCounting])
  useEffect(() => () => fireDue(true), [])

  const fail = (e: unknown) => e instanceof ApiError && e.status ? e.message : d.regS.offline
  const msgFor = (id: number) => msgs.find((m): m is Extract<Msg, { who: 'tika' }> => m.id === id && m.who === 'tika')

  async function ask(text: string) {
    const q = text.trim()
    if (q.length < 2 || busy) return
    setError(''); setBusy(true); setQuestion('')
    const subjectNow = subject
    setMsgs(m => [...m, { id: nextId.current++, who: 'me', text: q }])
    try {
      const out = await api<AskOut>('family', '/assistant/ask', {
        method: 'POST', signal: AbortSignal.timeout(45000),
        body: JSON.stringify({ question: q, language: lang, ...(subjectNow && subjectNow !== meId ? { subject_tika_id: subjectNow } : {}) }),
      })
      const id = nextId.current++
      setMsgs(m => [...m, { id, who: 'tika', out, subject: subjectNow, question: q }])
      if (out.emergency?.notify) setAlerts(a => ({ ...a, [id]: { phase: 'counting', until: Date.now() + out.emergency!.countdown_seconds * 1000 } }))
    } catch (e) {
      setError(fail(e))
    } finally {
      setBusy(false)
    }
  }

  async function sendAlert(id: number) {
    const m = msgFor(id)
    if (!m) return
    setAlerts(a => ({ ...a, [id]: { phase: 'done', text: s.alertSending } }))
    try {
      const r = await api<EmergencyAlertOut>('family', '/assistant/emergency-alert', {
        method: 'POST', body: JSON.stringify({ log_id: m.out.log_id, ...(m.subject !== meId ? { subject_tika_id: m.subject } : {}) }),
      })
      const name = r.notified ? (lang === 'bn' ? r.notified.name_bn : r.notified.name_en) : ''
      const text = r.status === 'sent' ? t(s.alerted, { name }, lang) : r.status === 'already_sent' ? t(s.alreadyAlerted, { name }, lang) : s.noAlert
      setAlerts(a => ({ ...a, [id]: { phase: 'done', text } }))
    } catch (e) {
      setAlerts(a => ({ ...a, [id]: { phase: 'done', text: `${s.alertFailed}: ${fail(e)}` } }))
    }
  }

  sendRef.current = sendAlert

  async function handoff(id: number) {
    const m = msgFor(id)
    if (!m) return
    setHandoffs(h => ({ ...h, [id]: s.sending }))
    try {
      const r = await api<HandoffOut>('family', '/handoffs', {
        method: 'POST', body: JSON.stringify({ question: m.question, log_id: m.out.log_id, ...(m.subject !== meId ? { subject_tika_id: m.subject } : {}) }),
      })
      setHandoffs(h => ({ ...h, [id]: t(s.handoffSent, { clinic: r.clinic }, lang) }))
    } catch (e) {
      setHandoffs(h => ({ ...h, [id]: e instanceof ApiError && e.status === 409 ? s.handoffNone : fail(e) }))
    }
  }

  const submit = (e: FormEvent) => { e.preventDefault(); void ask(question) }
  const nameOf = (id: string) => (people.find(p => p.id === id)?.name ?? '').split(' ')[0]

  return <main className="content narrow">
    <PageTitle eyebrow={s.eyebrow} title={s.title} subtitle={s.subtitle} back={back('home')}/>
    {!live && <div className="review-warning offline" role="status"><WifiOff size={16}/> {d.offlineSample}</div>}
    <Card className="ask-card">
      <label className="field-label" style={{ marginTop: 0 }}>{s.about}</label>
      <div className="who-picker">{people.map(p => <button key={p.id} className={subject === p.id ? 'selected' : ''} aria-pressed={subject === p.id} onClick={() => setSubject(p.id)}><span className={`person-avatar ${statusClass[p.status]}`}>{initials(p.name)}</span>{p.name.split(' ')[0]}</button>)}</div>

      <div className="chat-log" aria-live="polite">
        {msgs.length === 0 && <div className="chat-empty"><Bot size={22}/><p>{s.intro}</p><div className="chat-examples">{s.examples.map(x => <button key={x} className="btn soft" onClick={() => void ask(x)}>{x}</button>)}</div></div>}
        {msgs.map(m => m.who === 'me'
          ? <div key={m.id} className="bubble me"><UserRound size={14}/><span>{m.text}</span></div>
          : <TikaReply key={m.id} m={m} alert={alerts[m.id]} handoff={handoffs[m.id]} subjectName={nameOf(m.subject)}
              onAlertNow={() => { fired.current.add(m.id); void sendAlert(m.id) }} onCancel={() => { fired.current.add(m.id); setAlerts(a => ({ ...a, [m.id]: { phase: 'cancelled' } })) }}
              onHandoff={() => void handoff(m.id)} onRabies={() => go('rabies')}/>)}
        {busy && <div className="bubble tika thinking"><Bot size={14}/><span>{s.thinking}</span></div>}
        <div ref={endRef}/>
      </div>
      {error && <div className="review-warning error" role="alert"><AlertTriangle size={16}/> {error}</div>}
      <form className="chat-input" onSubmit={submit}>
        <input className="input" value={question} maxLength={500} onChange={e => setQuestion(e.target.value)} placeholder={t(s.placeholder, { name: nameOf(subject) }, lang)} aria-label={s.title}/>
        <button className="btn primary" disabled={busy || question.trim().length < 2}><Send size={15}/> {s.send}</button>
      </form>
      <p className="muted-copy chat-disclaimer">{s.disclaimer}</p>
    </Card>
  </main>
}

function TikaReply({ m, alert, handoff, subjectName, onAlertNow, onCancel, onHandoff, onRabies }: {
  m: Extract<Msg, { who: 'tika' }>; alert?: AlertState; handoff?: string; subjectName: string
  onAlertNow: () => void; onCancel: () => void; onHandoff: () => void; onRabies: () => void
}) {
  const { d, lang } = useApp()
  const s = d.askS
  const { out } = m
  const e = out.emergency
  if (e) {
    const who = e.notify ? (lang === 'bn' ? e.notify.name_bn : e.notify.name_en).split(' ')[0] : ''
    return <div className="emergency-card" role="alert">
      <div className="emergency-head"><AlertTriangle size={20}/><b>{s.emergencyTitle}</b></div>
      <p>{out.text}</p>
      <div className="emergency-actions">
        <a className="btn danger" href={`tel:${e.number}`}><Phone size={16}/> {t(s.call, { n: e.number }, lang)}</a>
        <a className="btn soft" href={`tel:${e.helpline}`}><Phone size={16}/> {t(s.helpline, { n: e.helpline }, lang)}</a>
        {e.kind === 'bite' && <button className="btn soft" onClick={onRabies}>{s.rabiesGuide}</button>}
      </div>
      <div className="emergency-alert">
        <BellRing size={16}/>
        {!e.notify && <span>{s.noAlert}</span>}
        {e.notify && alert?.phase === 'counting' && <>
          <span>{t(s.alertIn, { name: who, subject: subjectName, s: num(Math.max(0, Math.ceil((alert.until - Date.now()) / 1000)), lang) }, lang)}</span>
          <span className="emergency-alert-actions"><button className="btn primary" onClick={onAlertNow}>{s.alertNow}</button><button className="btn soft" onClick={onCancel}>{s.cancel}</button></span>
        </>}
        {e.notify && alert?.phase === 'done' && <span>{alert.text}</span>}
        {e.notify && alert?.phase === 'cancelled' && <><span>{s.alertCancelled}</span><button className="btn soft" onClick={onAlertNow}>{t(s.alertManual, { name: who }, lang)}</button></>}
      </div>
    </div>
  }
  return <div className={`bubble tika ${out.kind}`}>
    <Bot size={14}/>
    <div>
      {out.cached && <small className="status-tag soon">{s.cached}</small>}
      <p>{out.text}</p>
      {out.citations.length > 0 && <div className="cite-list"><small>{s.sources}</small><ol>{out.citations.map(c => <li key={c.n}><b>[{c.n}]</b> {c.n === 'R' ? s.record : <>{c.url ? <a href={c.url} target="_blank" rel="noreferrer">{c.title} <ExternalLink size={11}/></a> : c.title}{c.publisher && <> · {c.publisher}</>}{c.version_date && <> · {c.version_date}</>}</>}</li>)}</ol></div>}
      {out.handoff_offered && (handoff
        ? <small className="handoff-note">{handoff}</small>
        : <button className="btn soft" onClick={onHandoff}>{s.handoff}</button>)}
    </div>
  </div>
}
