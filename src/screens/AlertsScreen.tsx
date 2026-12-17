import { Baby, CheckCircle2, ChevronRight, Syringe } from 'lucide-react'
import { household } from '../data/mock'
import { Card, PageTitle } from '../components/Shell'
import { useApp } from '../app/AppContext'

export function AlertsScreen() {
  const { go, showProfile } = useApp()
  return <main className="content narrow"><PageTitle eyebrow="NOTIFICATIONS" title="Alerts for your family" subtitle="The things that may need your attention today."/><Card className="alerts-list"><div className="alert-date">TODAY · 5 DECEMBER</div>{[{name:'Baby’s birth vaccines are due',text:'BCG and OPV-0 · Baby Akter · Mugda Ward 7 Clinic',time:'9:15 AM',color:'red-bg',icon:Baby},{name:'Rafi’s next dose is tomorrow',text:'Rabies dose 3 · Mugda Medical College Hospital',time:'Yesterday',color:'amber-bg',icon:Syringe},{name:'Nusrat’s HPV dose was recorded',text:'Dose 1 · Mugda Ward 7 Clinic',time:'03 Sep',color:'green-bg',icon:CheckCircle2}].map(({name,text,time,color,icon:Icon},i)=><button className="alert-row" key={name} onClick={() => i===1?go('rabies'):showProfile(household[i===0?5:4])}><span className={`alert-icon ${color}`}><Icon size={17}/></span><span><b>{name}</b><small>{text}</small></span><time>{time}</time><ChevronRight size={15}/></button>)}</Card></main>
}
