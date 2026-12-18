import { Bell, HeartPulse, House, UsersRound, ScanLine, CircleUserRound, ArrowLeft, Stethoscope, ArrowRight, Moon, Sun } from 'lucide-react'
import type { ReactNode } from 'react'
import type { Language } from '../i18n'
import { dictionary } from '../i18n'

type Mode = 'landing' | 'family' | 'clinic'

const navItems = (lang: Language) => {
  const d = dictionary[lang]
  return [
    { id: 'home', label: d.home, Icon: House },
    { id: 'family', label: d.family, Icon: UsersRound },
    { id: 'scan', label: d.scan, Icon: ScanLine },
    { id: 'alerts', label: d.alerts, Icon: Bell },
    { id: 'profile', label: d.profile, Icon: CircleUserRound }
  ]
}

/** Which tab a screen belongs to, so sub-pages keep their parent tab highlighted. */
export const tabFor = (page: string) =>
  ({ 'profile-person': 'family', adult: 'family', digital: 'family', rabies: 'home', reminders: 'home' } as Record<string, string>)[page] ?? page

export function Header({ theme, toggleTheme, lang, setLang, onHome, mode, page, navigate, alertCount = 0 }: {
  theme: 'light' | 'dark'; toggleTheme: () => void; lang: Language; setLang: (v: Language) => void; onHome: () => void; mode: Mode; page: string; navigate: (v: string) => void; alertCount?: number
}) {
  const d = dictionary[lang]
  const active = tabFor(page)
  return <header className="topbar">
    <button className="brand" onClick={onHome} aria-label="Tika Tracker start page"><span className="brand-mark"><HeartPulse size={20}/></span><span>Tika <b>Tracker</b></span></button>
    {mode === 'family' && <nav className="top-nav" aria-label="Main">
      {navItems(lang).map(({ id, label, Icon }) => <button key={id} className={active === id ? 'active' : ''} aria-current={active === id ? 'page' : undefined} onClick={() => navigate(id)}>
        <Icon size={17}/>{label}{id === 'alerts' && alertCount > 0 && <span className="nav-badge">{alertCount}</span>}
      </button>)}
    </nav>}
    <div className="header-right">
      {mode === 'clinic' && page !== 'billing' && <span className="clinic-chip">{page === 'employer' ? 'Meghna Knitwear Ltd' : page === 'agency' ? 'Baitul Safar Hajj & Umrah' : page === 'admin' ? 'Tika Tracker admin' : 'Mugda Ward 7 Clinic'}</span>}
      {mode === 'family' && <button className="mode-switch" title={d.clinicView} aria-label={d.clinicView} onClick={() => navigate('clinic')}><Stethoscope size={15}/><span className="mode-long">{d.clinicView}</span><ArrowRight size={13}/></button>}
      {mode === 'clinic' && <button className="mode-switch" title={d.familyApp} aria-label={d.familyApp} onClick={() => navigate('home')}><House size={15}/><span className="mode-long">{d.familyApp}</span><ArrowRight size={13}/></button>}
      <button className="theme-toggle" onClick={toggleTheme} aria-label={theme === 'dark' ? 'Switch to light mode' : 'Switch to dark mode'} title={theme === 'dark' ? 'Light mode' : 'Dark mode'}>{theme === 'dark' ? <Sun size={17}/> : <Moon size={17}/>}</button>
      <div className="lang-toggle" role="group" aria-label="Language">
        <button className={lang === 'en' ? 'active' : ''} aria-pressed={lang === 'en'} onClick={() => setLang('en')}>EN</button>
        <button className={lang === 'bn' ? 'active' : ''} aria-pressed={lang === 'bn'} onClick={() => setLang('bn')}>বাংলা</button>
      </div>
      {mode !== 'clinic' && <button className="avatar" aria-label="Rina Akter — open account" onClick={() => navigate('profile')}>RA</button>}
    </div>
  </header>
}

export function BottomNav({ lang, page, navigate, alertCount = 0 }: { lang: Language; page: string; navigate: (v: string) => void; alertCount?: number }) {
  const active = tabFor(page)
  return <nav className="bottom-nav" aria-label="Main">{navItems(lang).map(({ id, label, Icon }) => <button key={id} className={active === id ? 'active' : ''} aria-current={active === id ? 'page' : undefined} onClick={() => navigate(id)} aria-label={label}><Icon size={20}/><span>{label}</span>{id === 'alerts' && alertCount > 0 && <i className="nav-badge">{alertCount}</i>}</button>)}</nav>
}

export function PageTitle({ eyebrow, title, subtitle, back }: { eyebrow?: string; title: string; subtitle?: string; back?: () => void }) { return <div className="page-title">{back && <button className="back-btn" onClick={back} aria-label="Go back"><ArrowLeft size={18}/></button>}<div>{eyebrow && <div className="eyebrow">{eyebrow}</div>}<h1>{title}</h1>{subtitle && <p>{subtitle}</p>}</div></div> }
export function Card({ children, className = '' }: { children: ReactNode; className?: string }) { return <section className={`card ${className}`}>{children}</section> }
