import { ArrowRight, CalendarClock, Plus, ShieldCheck, WifiOff } from 'lucide-react'
import { Card, PageTitle } from '../components/Shell'
import { statusClass, initials } from '../app/ui'
import { useApp } from '../app/AppContext'
import { useFamily } from '../app/FamilyData'
import { t } from '../i18n'

export function FamilyScreen() {
  const { go, d, lang, showProfile } = useApp()
  const { people, live } = useFamily()
  return <main className="content">
    {!live && <div className="review-warning offline" role="status"><WifiOff size={16}/> {d.offlineSample}</div>}
    <PageTitle eyebrow={d.familyS.eyebrow} title={d.familyTitle} subtitle={t(d.familyS.subtitle, { n: people.length }, lang)}/>
    <div className="member-grid">{people.map(p => <button className="member-card" key={p.id} onClick={() => showProfile(p)}><div className="member-head"><div className={`person-avatar ${statusClass[p.status]}`}>{initials(p.name)}</div><span className={`status-tag ${statusClass[p.status]}`}>{d.status[p.status]}</span></div><b>{p.name}</b><small>{p.relation} · {p.age}</small><div className="member-next"><CalendarClock size={15}/>{p.next}</div><span className="member-open">{d.familyS.openRecord} <ArrowRight size={14}/></span></button>)}</div>
    <button className="add-member" onClick={() => go('register')}><span><Plus size={19}/></span><b>{d.familyS.add}</b><small>{d.familyS.addSub}</small></button>
    <Card className="privacy-card"><ShieldCheck size={19}/><span><b>{d.familyS.privacyTitle}</b><small>{d.familyS.privacyText}</small></span><button className="link-button" onClick={() => go('adult')}>{d.familyS.manageAccess} <ArrowRight size={14}/></button></Card>
  </main>
}
