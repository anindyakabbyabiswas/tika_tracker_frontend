import { ArrowRight, Bell, Check, CheckCircle2, CircleHelp, Clock3, MapPin, Plus, ShieldCheck, Syringe } from 'lucide-react'
import { QRCodeSVG } from 'qrcode.react'
import { Card, PageTitle } from '../components/Shell'
import { statusClass, initials } from '../app/ui'
import { useApp } from '../app/AppContext'
import { useProfile } from '../app/FamilyData'
import { CertificatesCard } from '../components/CertificatesCard'
import type { Dose } from '../data/mock'

const TAG: Record<Dose['status'], string> = { done: 'good', overdue: 'late', missed: 'late', due: 'soon' }

export function PersonProfileScreen() {
  const { go, back, d, lang, selected, setScanFor } = useApp()
  const { person, profile, loading } = useProfile(selected)
  const nextDose = person.doses.find(x => x.status !== 'done' && x.status !== 'missed')
  const late = nextDose?.status === 'overdue'
  const isRabies = profile ? profile.next?.vaccine_code === 'RABIES' : person.name === 'Rafi Akter'
  const doseTag = (dose: Dose) => dose.apiStatus ? d.doseStatus[dose.apiStatus] : dose.status === 'done' ? d.doseStatus.given : dose.status === 'overdue' ? d.doseStatus.overdue : d.doseStatus.upcoming
  // Who gets alerts: from the record when live; the Round 1 sample otherwise.
  const recipients = profile
    ? profile.alert_recipients.map(r => ({ name: (lang === 'bn' ? r.name_bn : r.name_en) ?? '—', role: r.role }))
    : [{ name: 'Rina Akter', role: 'first' as const }, { name: 'Karim Akter', role: 'escalation' as const }]

  return <main className="content profile-content"><PageTitle eyebrow={`${person.relation.toUpperCase()} · ${d.profileS.ageEyebrow} ${person.age}`} title={person.name} subtitle={d.profileS.subtitle} back={back('family')}/><div className="profile-layout"><div className="profile-main">
    {nextDose ? <div className={`next-callout ${late ? 'late' : ''}`}><span className={`quick-icon ${late ? 'red-bg' : 'blue-bg'}`}><Syringe size={17}/></span><span><b>{d.profileS.next}: {nextDose.vaccine} · {nextDose.dose}</b><small>{nextDose.date}{nextDose.place ? ` · ${nextDose.place}` : ''}. {d.profileS.showQr}</small></span>{isRabies ? <button className="btn primary" onClick={() => go('rabies')}>{d.profileS.openRabies} <ArrowRight size={14}/></button> : <button className="btn soft" onClick={() => go('reminders')}>{d.profileS.seeReminder} <ArrowRight size={14}/></button>}</div>
      : <div className="next-callout good"><span className="quick-icon green-bg"><CheckCircle2 size={17}/></span><span><b>{d.profileS.caughtUp}</b><small>{d.profileS.caughtUpText}</small></span></div>}
    <Card className="id-card"><div className="id-card-top"><div><span className="tiny-label">{d.profileS.tikaId}</span><h2>{person.id}</h2><div className="id-status"><i className={`dot ${statusClass[person.status]}`}/>{d.status[person.status]}</div></div><div className="qr-box"><QRCodeSVG value={person.id} size={88} level="M" includeMargin/></div></div><div className="id-card-bottom"><span><ShieldCheck size={15}/> {d.profileS.verified}</span><button onClick={() => go('digital')}>{d.profileS.digitalCard} <ArrowRight size={14}/></button></div></Card>
    <div className="section-row"><h2>{d.profileS.timeline}</h2><button className="link-button" onClick={() => { setScanFor(person); go('scan') }}><Plus size={15}/> {d.profileS.addFromCard}</button></div>
    <Card className="timeline-card">
      {loading && person.doses.length === 0 && <p className="muted-copy">{d.profileS.loading}</p>}
      {!loading && person.doses.length === 0 && <p className="muted-copy">{d.profileS.noDoses}</p>}
      {person.doses.map((dose, i) => <div className={`timeline-row ${dose.status === 'missed' ? 'overdue' : dose.status}`} key={i}><div className="timeline-mark">{dose.status === 'done' ? <Check size={13}/> : <Clock3 size={13}/>}</div><div className="timeline-details"><div className="dose-head"><b>{dose.vaccine}</b><span className={`status-tag ${TAG[dose.status]}`}>{doseTag(dose)}</span></div><span>{dose.dose}{dose.date ? ` · ${dose.date}` : ''}</span>{dose.place && <small><MapPin size={12}/>{dose.place}</small>}</div></div>)}
    </Card>
    {profile?.other_doses && profile.other_doses.length > 0 && <>
      <div className="section-row"><h2>{d.profileS.otherVaccines}</h2></div>
      <Card className="timeline-card">{profile.other_doses.map((o, i) => <div className="timeline-row done" key={i}><div className="timeline-mark"><Check size={13}/></div><div className="timeline-details"><div className="dose-head"><b>{lang === 'bn' ? o.vaccine.bn : o.vaccine.en}</b><span className="status-tag good">{d.doseStatus.given}</span></div><span>{d.profileS.doseN.replace('{n}', String(o.dose_no))} · {o.date}</span>{(o.product || o.batch) && <small>{[o.product, o.batch].filter(Boolean).join(' · ')}</small>}</div></div>)}</Card>
    </>}
    {profile && <CertificatesCard tikaId={person.id} access={profile.access} doses={profile.doses}/>}</div>
    <aside className="profile-side"><Card className="alert-people"><div className="side-card-title"><span className="quick-icon blue-bg"><Bell size={16}/></span><b>{d.profileS.whoGetsAlerts}</b></div>
      {recipients.map((r, i) => <div className="alert-person" key={i}><span className={`person-avatar mini ${i ? 'lavender' : ''}`}>{initials(r.name)}</span><span><b>{r.name}</b><small>{r.role === 'first' ? d.profileS.firstReminder : d.profileS.ifMissed}</small></span><CheckCircle2 size={17} className="check-green"/></div>)}
      <button className="link-button" onClick={() => go('adult')}>{d.profileS.manageAlerts} <ArrowRight size={14}/></button></Card>
      <Card className="help-card"><CircleHelp size={18}/><div><b>{d.profileS.needHelp}</b><small>{d.profileS.clinicCanScan}</small></div></Card></aside></div></main>
}
