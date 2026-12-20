import { ArrowRight, ChevronRight, ShieldCheck } from 'lucide-react'
import { Card, PageTitle } from '../components/Shell'
import { useApp } from '../app/AppContext'
import { useAuth } from '../app/AuthContext'
import { initials } from '../app/ui'

export function AccountScreen() {
  const { d, go, lang, setLang, theme, setTheme } = useApp()
  const s = d.accountS
  const me = useAuth().account('family')
  const name = me?.display_name ?? ''
  const rows: [string, string, () => void][] = [
    [s.appearance, theme === 'dark' ? s.darkMode : s.lightMode, () => setTheme(theme === 'dark' ? 'light' : 'dark')],
    [s.language, s.langValue, () => setLang(lang === 'en' ? 'bn' : 'en')],
    [s.family, s.familySub, () => go('family')],
    [s.reminders, s.remindersSub, () => go('reminders')],
    [s.privacy, s.privacySub, () => go('adult')],
  ]
  return <main className="content narrow"><PageTitle eyebrow={s.eyebrow} title={name} subtitle={s.subtitle}/><Card className="account-card"><div className="account-avatar">{initials(name)}</div><div><b>{name}</b><small>{me?.phone_masked ?? ''}</small></div>{me?.phone_verified && <span className="verified-pill"><ShieldCheck size={13}/> {s.verified}</span>}</Card><Card className="settings-card">{rows.map(([a, b, act]) => <button key={a} onClick={act}><span><b>{a}</b><small>{b}</small></span><ChevronRight size={17}/></button>)}</Card><button className="btn outline full" onClick={() => go('digital')}>{s.viewCard} <ArrowRight size={15}/></button></main>
}
