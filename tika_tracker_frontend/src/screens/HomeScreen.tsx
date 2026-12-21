import type { CSSProperties } from 'react'
import { ArrowRight, Bell, Bot, ChevronRight, CheckCircle2, HeartPulse, MessageCircle, Syringe, AlertTriangle, ScanLine, WifiOff } from 'lucide-react'
import { Card } from '../components/Shell'
import { ShareRequests } from '../components/roster/ShareRequests'
import { FamilyTree } from '../components/FamilyTree'
import { greeting, statusClass } from '../app/ui'
import { useApp } from '../app/AppContext'
import { useFamily } from '../app/FamilyData'
import { capitalise, nextWhen } from '../api/adapters'
import { doseLabel, fmtLongDay, num, t } from '../i18n'

const ICON_BG = { overdue: 'red-bg', due: 'red-bg', due_soon: 'amber-bg', up_to_date: 'blue-bg' } as const

export function HomeScreen() {
  const { go, d, lang, showProfile } = useApp()
  const { people, raw, live, meId, today } = useFamily()
  const me = people.find(p => p.id === meId) ?? people[0]
  const total = raw?.total ?? people.length
  const upToDate = raw?.up_to_date ?? people.filter(p => p.status === 'up_to_date').length
  const pct = total ? Math.round((upToDate / total) * 100) : 0
  const needing = total - upToDate
  // Up next: everyone with an open dose, soonest first. Offline, the sample household keeps its own text.
  const upNext = raw
    ? raw.members.filter(m => m.next).sort((a, b) => a.next!.due_date.localeCompare(b.next!.due_date)).slice(0, 3).map(m => {
        const n = m.next!, person = people.find(p => p.id === m.tika_id)!
        const when = capitalise(nextWhen(n, today, d, lang))
        return { person, status: m.status, title: `${person.name} · ${n.vaccine[lang]} ${doseLabel(n.label.split(' · ')[0], lang)}`, when, sub: `${when} · ${d.relation[m.relation]}` }
      })
    : people.filter(p => p.status !== 'up_to_date').slice(0, 3).map(p => ({ person: p, status: p.status, title: p.name, when: d.status[p.status], sub: p.next }))

  return <main className="content family-content">
    {!live && <div className="review-warning offline" role="status"><WifiOff size={16}/> {d.offlineSample}</div>}
    <div className="welcome-row"><div><div className="eyebrow">{fmtLongDay(today, lang).toUpperCase()}</div><h1>{greeting(d.greeting)}, {me.name.split(' ')[0]}</h1><p>{d.homeS.checkIn}</p></div><button className="icon-button" onClick={() => go('alerts')} aria-label={d.homeS.openAlerts}><Bell size={19}/><i className="notification-dot"/></button></div>
    {live && <ShareRequests/>}
    <div className="home-grid"><div className="main-column"><Card className="family-tree-card"><div className="card-heading"><div><div className="eyebrow">{d.homeS.household}</div><h2>{d.familyTitle}</h2><small className="muted-copy">{d.homeS.tapAnyone}</small></div><button className="link-button" onClick={() => go('family')}>{d.seeAll} <ArrowRight size={14}/></button></div><FamilyTree people={people} onOpen={showProfile} caregiverId={meId}/><div className="tree-legend"><span><i className="dot good"/> {d.status.up_to_date}</span><span><i className="dot today"/> {d.status.due_soon}</span><span><i className="dot soon"/> {d.status.due}</span><span><i className="dot late"/> {d.status.overdue}</span><span className="caregiver-note"><HeartPulse size={12}/> {d.mainCaregiver}</span></div></Card>
      <div className="section-row"><h2>{d.upNext}</h2><button className="link-button" onClick={() => go('alerts')}>{d.homeS.viewAll} <ArrowRight size={14}/></button></div>
      <Card className="upnext-card">
        {upNext.length === 0 && <div className="upnext-row"><span className="next-icon green-bg"><Syringe size={18}/></span><span className="next-copy"><b>{d.allCaught}</b><small>{d.homeS.nothingNext}</small></span></div>}
        {upNext.map(u => <button className="upnext-row" key={u.person.id} onClick={() => showProfile(u.person)}><span className={`next-icon ${ICON_BG[u.status]}`}><Syringe size={18}/></span><span className="next-copy"><b>{u.title}</b><small>{u.sub}</small></span><span className={`status-tag ${statusClass[u.status]}`}>{u.when}</span><ChevronRight size={16} className="muted-icon"/></button>)}
      </Card></div>
      <aside className="side-column"><Card className="summary-card"><div className="summary-title"><span className="summary-icon"><HeartPulse size={18}/></span><span><b>{d.homeS.familyHealth}</b><small>{d.homeS.updatedNow}</small></span></div><div className="summary-count"><strong>{num(upToDate, lang)}</strong><span style={{ whiteSpace: 'pre-line' }}>{t(d.homeS.ofUpToDate, { n: total }, lang)}</span><div className="progress-ring" style={{ '--pct': `${pct}%` } as CSSProperties}><div>{num(pct, lang)}%</div></div></div><div className="progress-line"><i style={{ width: `${pct}%` }}/></div><p>{needing === 0 ? d.homeS.allGood : needing === 1 ? d.homeS.oneNeedsAttention : t(d.homeS.needAttention, { n: needing }, lang)}</p><button className="btn soft full" onClick={() => go('family')}>{d.homeS.familyOverview} <ArrowRight size={15}/></button></Card><Card className="quick-card"><h3>{d.quickActions}</h3><button onClick={() => go('scan')}><span className="quick-icon blue-bg"><ScanLine size={17}/></span><span><b>{d.scanCard}</b><small>{d.homeS.addFromCard}</small></span><ChevronRight size={16}/></button><button onClick={() => go('ask')}><span className="quick-icon amber-bg"><Bot size={17}/></span><span><b>{d.askS.quick}</b><small>{d.askS.quickSub}</small></span><ChevronRight size={16}/></button><button onClick={() => go('my-vaccinations')}><span className="quick-icon green-bg"><CheckCircle2 size={17}/></span><span><b>{d.myvS.title}</b><small>{d.myvS.subtitle}</small></span><ChevronRight size={16}/></button><button onClick={() => go('vaccines')}><span className="quick-icon blue-bg"><Syringe size={17}/></span><span><b>{d.vaxS.title}</b><small>{d.vaxS.eyebrow}</small></span><ChevronRight size={16}/></button><button onClick={() => go('reminders')}><span className="quick-icon green-bg"><MessageCircle size={17}/></span><span><b>{d.reminders}</b><small>{d.homeS.seeWhatFamilyGets}</small></span><ChevronRight size={16}/></button></Card><button className="rabies-banner" onClick={() => go('rabies')}><span className="rabies-emblem"><AlertTriangle size={20}/></span><span><b>{d.homeS.animalBite}</b><small>{d.homeS.firstAidGuide}</small></span><ArrowRight size={17}/></button><Card className="little-tip"><span className="tip-bulb">✦</span><span><b>{d.homeS.tip}</b><small>{d.homeS.tipText}</small></span></Card></aside></div>
  </main>
}
