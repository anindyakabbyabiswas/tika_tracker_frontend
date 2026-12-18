import { ArrowRight, ChevronRight, ShieldCheck } from 'lucide-react'
import { Card, PageTitle } from '../components/Shell'
import { useApp } from '../app/AppContext'
import { useAuth } from '../app/AuthContext'
import { initials } from '../app/ui'

export function AccountScreen() {
  const { go, lang, setLang, theme, setTheme } = useApp()
  const me = useAuth().account('family')
  const name = me?.display_name ?? ''
  return <main className="content narrow"><PageTitle eyebrow="YOUR ACCOUNT" title={name} subtitle="Account owner"/><Card className="account-card"><div className="account-avatar">{initials(name)}</div><div><b>{name}</b><small>{me?.phone_masked ?? ''}</small></div>{me?.phone_verified && <span className="verified-pill"><ShieldCheck size={13}/> Verified</span>}</Card><Card className="settings-card">{[['Appearance', theme === 'dark' ? 'Dark mode' : 'Light mode'],['Language','English · বাংলা'],['Family sharing','4 people linked'],['Reminder preferences','SMS + voice'],['Privacy and consent','Review access']].map(([a,b])=><button key={a} onClick={() => a==='Appearance'?setTheme(theme==='dark'?'light':'dark'):a==='Language'?setLang(lang==='en'?'bn':'en'):a==='Family sharing'?go('family'):a==='Privacy and consent'?go('adult'):go('reminders')}><span><b>{a}</b><small>{b}</small></span><ChevronRight size={17}/></button>)}</Card><button className="btn outline full" onClick={() => go('digital')}>View my digital vaccine card <ArrowRight size={15}/></button></main>
}
