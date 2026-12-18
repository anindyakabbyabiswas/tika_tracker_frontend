import { useEffect, useState } from 'react'
import { ArrowRight, Bell, CalendarClock, HeartPulse, ShieldCheck, UsersRound, Volume2, WifiOff } from 'lucide-react'
import { Card, PageTitle } from '../components/Shell'
import { useApp } from '../app/AppContext'
import { useFamily } from '../app/FamilyData'
import { api } from '../api/client'
import type { SmsOut } from '../api/types'
import { t } from '../i18n'

/** The on-screen SMS log (SRS 6.3: every message also goes here). Shows the real messages the reminder job sent about
 *  this family, newest first, refreshed every few seconds; with the API offline it shows the Round 1 sample. */
export function RemindersScreen() {
  const { go, notify, d, lang } = useApp()
  const { live } = useFamily()
  const s = d.remindersS
  const [log, setLog] = useState<SmsOut[] | null>(null)

  useEffect(() => {
    if (!live) return
    let stop = false
    const load = () => api<SmsOut[]>('family', '/reminders/log?limit=30').then(l => { if (!stop) setLog(l) }).catch(() => { /* keep the last messages; never swap in the sample while live */ })
    load()
    const iv = setInterval(load, 5000)
    return () => { stop = true; clearInterval(iv) }
  }, [live])

  const time = (iso: string) => new Date(iso).toLocaleString(lang === 'bn' ? 'bn-BD' : 'en-GB', { day: '2-digit', month: 'short', hour: '2-digit', minute: '2-digit' })
  const first = (n: { en: string; bn: string }) => n[lang].split(' ')[0]

  return <main className="content"><PageTitle eyebrow={s.eyebrow} title={s.title} subtitle={s.subtitle}/>
    {!live && <div className="review-warning offline" role="status"><WifiOff size={16}/> {d.offlineSample}</div>}
    <div className="reminder-layout"><Card className="phone-card"><div className="phone-notch"/><div className="phone-status"><span>9:41</span><span>●●● ▰</span></div>
      <div className="sms-head"><span className="sms-avatar"><HeartPulse size={17}/></span><span><b>Tika Tracker</b><small>{s.smsLog}</small></span><span className="verified-sms"><ShieldCheck size={14}/></span></div>
      <div className="sms-scroll" aria-live="polite">
        {log && log.length === 0 && <p className="muted-copy sms-empty">{s.empty}</p>}
        {live && log === null && <p className="muted-copy sms-empty">{d.regS.offline}</p>}
        {log ? log.map(m => <div className={`sms-bubble ${m.kind === 'escalation' || m.kind === 'emergency' ? 'urgent' : ''}`} key={m.id}>
          <div className="bangla-text">{m.body_bn}</div><p>{m.body_en}</p>
          <small>{t(s.to, { name: first(m.to_name) }, lang)} · {time(m.send_at)} · {s.kind[m.kind as keyof typeof s.kind] ?? m.kind}{m.status !== 'sent' ? ` · ${s.failed}` : ''}</small>
        </div>) : !live && <div className="sms-bubble"><div className="bangla-text">রাফির জলাতঙ্ক টিকার ৩য় ডোজ আগামীকাল, মুগদা হাসপাতাল। – Tika Tracker</div><p>Rafi’s 3rd rabies dose is tomorrow at Mugda Hospital. – Tika Tracker</p><small>To: Rina · Karim gets an alert if missed</small></div>}
      </div>
      <div className="voice-bubble"><span className="play-icon"><Volume2 size={17}/></span><span><b>{s.voice}</b><small>{s.voiceText}</small></span><button onClick={() => notify(s.voiceDemo)} aria-label={s.voice}>▶</button></div><div className="phone-home-indicator"/></Card>
      <div className="reminder-info"><div className="eyebrow">{s.timingEyebrow}</div><h2>{s.timingTitle}</h2><p>{s.timingText}</p>
        <div className="reminder-timeline">{[{ day: s.threeDays, text: s.threeDaysText, icon: CalendarClock }, { day: s.oneDay, text: s.oneDayText, icon: Bell }, { day: s.afterMissed, text: s.afterMissedText, icon: UsersRound }].map(({ day, text, icon: Icon }, i) => <div className="reminder-step" key={day}><span className={`reminder-step-icon ${i === 2 ? 'red-bg' : 'blue-bg'}`}><Icon size={17}/></span><span><b>{day}</b><small>{text}</small></span></div>)}</div>
        <button className="btn outline" onClick={() => go('home')}>{s.back} <ArrowRight size={15}/></button></div></div></main>
}
