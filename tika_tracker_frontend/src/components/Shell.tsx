import { Bell, HeartPulse, House, UsersRound, ScanLine, CircleUserRound, ArrowLeft, Moon, Sun, LayoutDashboard, CreditCard, Contact , Syringe, Package, CalendarClock } from 'lucide-react'
import { AccountMenu, PanelSwitcher } from './panels/AccountMenu'
import type { PanelId } from '../app/ui'
import type { ReactNode } from 'react'
import type { Language } from '../i18n'
import { dictionary } from '../i18n'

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
  ({ 'profile-person': 'family', adult: 'family', digital: 'family', rabies: 'home', reminders: 'home', 'my-vaccinations': 'home', vaccines: 'home' } as Record<string, string>)[page] ?? page

export function Header({ theme, toggleTheme, lang, setLang, onHome, panel, familyNav, orgNav, page, navigate, alertCount = 0 }: {
  theme: 'light' | 'dark'; toggleTheme: () => void; lang: Language; setLang: (v: Language) => void; onHome: () => void
  panel: PanelId | null; familyNav: boolean; orgNav: boolean; page: string; navigate: (v: string) => void; alertCount?: number
}) {
  const d = dictionary[lang]
  const active = tabFor(page)
  const billing = panel ? `${panel}-billing` : ''
  // The employer dashboard is its employee list; clinics and agencies keep their list on its own page.
  const roster = panel === 'clinic' ? 'clinic-patients' : panel === 'agency' ? 'agency-clients' : null
  return <header className="topbar">
    <button className="brand" onClick={onHome} aria-label={d.authS.choose}><span className="brand-mark"><HeartPulse size={20}/></span><span>Tika <b>Tracker</b></span></button>
    {familyNav && <nav className="top-nav" aria-label={d.authS.panels.family}>
      {navItems(lang).map(({ id, label, Icon }) => <button key={id} className={active === id ? 'active' : ''} aria-current={active === id ? 'page' : undefined} onClick={() => navigate(id)}>
        <Icon size={17}/>{label}{id === 'alerts' && alertCount > 0 && <span className="nav-badge">{alertCount}</span>}
      </button>)}
    </nav>}
    {orgNav && panel && <nav className="top-nav" aria-label={d.authS.panels[panel]}>
      {([[panel, d.authS.dashboard, LayoutDashboard], ...(roster ? [[roster, panel === 'clinic' ? d.patientsS.nav : d.clientsS.nav, Contact] as const] : []),
        ...(panel === 'clinic' ? [['clinic-vaccines', d.offersS.nav, Syringe] as const, ['clinic-stock', d.stockS.nav, Package] as const, ['clinic-appointments', d.apptS.nav, CalendarClock] as const] : []),
        [billing, d.authS.billing, CreditCard]] as const).map(([id, label, Icon]) =>
        <button key={id} className={page === id ? 'active' : ''} aria-current={page === id ? 'page' : undefined} onClick={() => navigate(id)}><Icon size={17}/>{label}</button>)}
    </nav>}
    <div className="header-right">
      <PanelSwitcher current={panel}/>
      <button className="theme-toggle" onClick={toggleTheme} aria-label={theme === 'dark' ? 'Switch to light mode' : 'Switch to dark mode'} title={theme === 'dark' ? 'Light mode' : 'Dark mode'}>{theme === 'dark' ? <Sun size={17}/> : <Moon size={17}/>}</button>
      <div className="lang-toggle" role="group" aria-label="Language / ভাষা">
        <button className={lang === 'en' ? 'active' : ''} aria-pressed={lang === 'en'} onClick={() => setLang('en')}>EN</button>
        <button className={lang === 'bn' ? 'active' : ''} aria-pressed={lang === 'bn'} onClick={() => setLang('bn')}>বাংলা</button>
      </div>
      {panel && <AccountMenu panel={panel}/>}
    </div>
  </header>
}

export function BottomNav({ lang, page, navigate, alertCount = 0 }: { lang: Language; page: string; navigate: (v: string) => void; alertCount?: number }) {
  const active = tabFor(page)
  return <nav className="bottom-nav" aria-label="Main">{navItems(lang).map(({ id, label, Icon }) => <button key={id} className={active === id ? 'active' : ''} aria-current={active === id ? 'page' : undefined} onClick={() => navigate(id)} aria-label={label}><Icon size={20}/><span>{label}</span>{id === 'alerts' && alertCount > 0 && <i className="nav-badge">{alertCount}</i>}</button>)}</nav>
}

export function PageTitle({ eyebrow, title, subtitle, back }: { eyebrow?: string; title: string; subtitle?: string; back?: () => void }) { return <div className="page-title">{back && <button className="back-btn" onClick={back} aria-label="Go back"><ArrowLeft size={18}/></button>}<div>{eyebrow && <div className="eyebrow">{eyebrow}</div>}<h1>{title}</h1>{subtitle && <p>{subtitle}</p>}</div></div> }
export function Card({ children, className = '' }: { children: ReactNode; className?: string }) { return <section className={`card ${className}`}>{children}</section> }
