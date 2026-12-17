import { ArrowRight, CalendarClock, Plus, ShieldCheck } from 'lucide-react'
import { household } from '../data/mock'
import { Card, PageTitle } from '../components/Shell'
import { statusLabel, statusClass, initials } from '../app/ui'
import { useApp } from '../app/AppContext'

export function FamilyScreen() {
  const { go, showProfile } = useApp()
  return <main className="content"><PageTitle eyebrow="HOUSEHOLD" title="Your family" subtitle="Six people, one shared view. Tap anyone to see their vaccine card."/><div className="member-grid">{household.map(p=><button className="member-card" key={p.id} onClick={() => showProfile(p)}><div className="member-head"><div className={`person-avatar ${statusClass[p.status]}`}>{initials(p.name)}</div><span className={`status-tag ${statusClass[p.status]}`}>{statusLabel[p.status]}</span></div><b>{p.name}</b><small>{p.relation} · {p.age}</small><div className="member-next"><CalendarClock size={15}/>{p.next}</div><span className="member-open">Open record <ArrowRight size={14}/></span></button>)}</div><button className="add-member" onClick={() => go('register')}><span><Plus size={19}/></span><b>Add a family member</b><small>Invite them or add a child</small></button><Card className="privacy-card"><ShieldCheck size={19}/><span><b>Family access stays in your hands</b><small>Choose who can see each person’s record, and change it anytime.</small></span><button className="link-button" onClick={() => go('adult')}>Manage access <ArrowRight size={14}/></button></Card></main>
}
