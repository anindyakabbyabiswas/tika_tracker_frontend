import { Check, ShieldCheck } from 'lucide-react'
import { Card, PageTitle } from '../components/Shell'
import { useApp } from '../app/AppContext'

export function AdultScreen() {
  const { back, notify } = useApp()
  return <main className="content narrow"><PageTitle eyebrow="PRIVACY & CONSENT" title="Growing up, with control" subtitle="When Nusrat turns 18, she chooses who can see her record." back={back('family')}/><Card className="adult-card"><div className="adult-hero"><div className="person-avatar big lavender">NA</div><span><b>Nusrat Akter</b><small>14 years old · Turns 18 in 4 years</small></span><span className="adult-badge">Growing up</span></div><div className="adult-info"><ShieldCheck size={18}/><span><b>At 18, she’s in control</b><small>Nusrat can choose which family members keep access to her vaccine record. She can update this anytime.</small></span></div><h3>Current family access</h3>{[['Rina Akter','Mother · caregiver',true],['Karim Akter','Father',true],['Abdul Karim','Grandfather',false]].map(([name,role,on])=><label className="access-toggle" key={String(name)}><span><b>{name}</b><small>{role}</small></span><input type="checkbox" defaultChecked={Boolean(on)} aria-label={`Allow ${name} to view record`}/></label>)}<button className="btn primary full" onClick={() => notify('Access preferences saved for this demo.')}>Save preferences <Check size={15}/></button></Card></main>
}
