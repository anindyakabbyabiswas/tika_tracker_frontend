import { ArrowRight, ChevronRight, ShieldCheck } from 'lucide-react'
import { Card, PageTitle } from '../components/Shell'
import { useApp } from '../app/AppContext'

export function AccountScreen() {
  const { go, lang, setLang, theme, setTheme } = useApp()
  return <main className="content narrow"><PageTitle eyebrow="YOUR ACCOUNT" title="Rina Akter" subtitle="Account owner · Dhaka, Bangladesh"/><Card className="account-card"><div className="account-avatar">RA</div><div><b>Rina Akter</b><small>+880 17XX-XXX-482</small></div><span className="verified-pill"><ShieldCheck size={13}/> Verified</span></Card><Card className="settings-card">{[['Appearance', theme === 'dark' ? 'Dark mode' : 'Light mode'],['Language','English · বাংলা'],['Family sharing','4 people linked'],['Reminder preferences','SMS + voice'],['Privacy and consent','Review access']].map(([a,b])=><button key={a} onClick={() => a==='Appearance'?setTheme(theme==='dark'?'light':'dark'):a==='Language'?setLang(lang==='en'?'bn':'en'):a==='Family sharing'?go('family'):a==='Privacy and consent'?go('adult'):go('reminders')}><span><b>{a}</b><small>{b}</small></span><ChevronRight size={17}/></button>)}</Card><button className="btn outline full" onClick={() => go('digital')}>View my digital vaccine card <ArrowRight size={15}/></button></main>
}
