import { ArrowRight, CircleHelp, UsersRound, X } from 'lucide-react'
import { household } from '../data/mock'
import { useApp } from './AppContext'

/** App-wide dialogs: duplicate check and the demo guide (the clinic dialogs live in ClinicScreen). */
export function Modals() {
  const { d, go, notify, modal, setModal, setSelected } = useApp()
  const g = d.guideS
  if (!modal) return null
  return <div className="modal-backdrop" onMouseDown={e=>{if(e.target===e.currentTarget)setModal('')}}><div className="modal" role="dialog" aria-modal="true"><button className="modal-close" onClick={() => setModal('')} aria-label={g.close}><X size={18}/></button>{modal==='duplicate'?<><div className="modal-icon amber-bg"><UsersRound size={21}/></div><div className="eyebrow">POSSIBLE MATCH</div><h2>We found a similar record</h2><p>We found a person with a matching name and birth year. Check before continuing.</p><div className="duplicate-match"><span className="person-avatar">RA</span><span><b>Rafi Akter</b><small>Born 2017 · Mugda, Dhaka</small></span><span className="match-score">Possible match</span></div><button className="btn primary full" onClick={() => {setModal('');go('home');notify('Rafi’s existing record is linked.')}}>Link existing record</button><button className="btn text-only full" onClick={() => {setModal('');go('home');notify('New sample record created.')}}>Create a new record instead</button></>:modal==='guide'?<><div className="modal-icon blue-bg"><CircleHelp size={21}/></div><div className="eyebrow">{g.eyebrow}</div><h2>{g.title}</h2><p>{g.sub}</p><div className="guide-list">{g.steps.map((x,i)=><button key={x} onClick={() => { if (i===3) setSelected(household[3]); setModal(''); go(i===0?'landing':i===1?'register':i===2?'home':i===3?'profile-person':i===4?'rabies':i===5?'reminders':i===8?'employer':i===9?'agency':'clinic')}}><span>{String(i+1).padStart(2,'0')}</span>{x}<ArrowRight size={14}/></button>)}</div></>:null}</div></div>
}
