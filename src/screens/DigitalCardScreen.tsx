import { Check, HeartPulse, ShieldCheck, Printer } from 'lucide-react'
import { QRCodeSVG } from 'qrcode.react'
import { Card, PageTitle } from '../components/Shell'
import { useApp } from '../app/AppContext'
import { useProfile } from '../app/FamilyData'

export function DigitalCardScreen() {
  const { back, d, lang, selected } = useApp()
  const { person } = useProfile(selected)
  const done = person.doses.filter(x => x.status === 'done')
  const age = person.ageYears !== undefined && person.ageYears >= 1 ? `${person.age} ${d.ageYearsSuffix}` : person.age
  return <main className="content narrow printable"><PageTitle eyebrow={d.cardS.eyebrow} title={d.cardS.title} subtitle={d.cardS.subtitle} back={back('profile-person')}/><Card className="digital-card"><div className="digital-brand"><span className="brand-mark"><HeartPulse size={18}/></span><span>Tika <b>Tracker</b></span><span className="verified-pill"><ShieldCheck size={13}/> {d.cardS.verified}</span></div><div className="digital-person"><div><span className="tiny-label">{d.cardS.recordFor}</span><h2>{person.name}</h2><span>{age} · {person.relation}</span></div><div className="qr-box"><QRCodeSVG value={person.id} size={82} level="M" includeMargin/></div></div><div className="digital-id"><span>{d.profileS.tikaId}</span><b>{person.id}</b></div><h3>{d.cardS.recorded}</h3>{done.map((dose, i) => <div className="digital-dose" key={i}><span className="dose-check"><Check size={14}/></span><span><b>{dose.vaccine} · {dose.dose}</b><small>{dose.date}{dose.place ? ` · ${dose.place}` : ''}</small></span><span className="digital-source">{dose.source}</span></div>)}{done.length === 0 && <p className="muted-copy">{d.cardS.none}</p>}<div className="digital-disclaimer">{d.cardS.disclaimer}</div></Card><button className="btn primary full print-button" onClick={() => window.print()}><Printer size={16}/> {d.cardS.print}</button></main>
}
