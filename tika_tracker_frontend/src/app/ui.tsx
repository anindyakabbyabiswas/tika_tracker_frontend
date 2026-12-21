import type { Baby } from 'lucide-react'
import type { Person } from '../data/mock'
import { Card } from '../components/Shell'

export type Screen = 'landing' | 'vaccines' | 'register' | 'home' | 'family' | 'profile-person' | 'rabies' | 'scan' | 'ask' | 'reminders' | 'adult' | 'clinic' | 'digital' | 'alerts' | 'profile' | 'employer' | 'agency' | 'admin'
  | 'clinic-billing' | 'employer-billing' | 'agency-billing' | 'clinic-patients' | 'clinic-vaccines' | 'clinic-stock' | 'clinic-appointments' | 'agency-clients' | 'my-vaccinations'
export const screens: Screen[] = ['landing', 'vaccines', 'register', 'home', 'family', 'profile-person', 'rabies', 'scan', 'ask', 'reminders', 'adult', 'clinic', 'digital', 'alerts', 'profile', 'employer', 'agency', 'admin', 'clinic-billing', 'employer-billing', 'agency-billing', 'clinic-patients', 'clinic-vaccines', 'clinic-stock', 'clinic-appointments', 'agency-clients', 'my-vaccinations']
/** SRS 3.13: every screen except the landing page belongs to one panel, which has its own sign-in. */
export type PanelId = 'family' | 'clinic' | 'employer' | 'agency' | 'admin'
export const panelOf = (s: Screen): PanelId | null =>
  s === 'landing' ? null : s === 'clinic' || s === 'clinic-billing' || s === 'clinic-patients' || s === 'clinic-vaccines' || s === 'clinic-stock' || s === 'clinic-appointments' ? 'clinic' : s === 'employer' || s === 'employer-billing' ? 'employer'
    : s === 'agency' || s === 'agency-billing' || s === 'agency-clients' ? 'agency' : s === 'admin' ? 'admin' : 'family'
/** The first screen of each panel. */
export const panelHome: Record<PanelId, Screen> = { family: 'home', clinic: 'clinic', employer: 'employer', agency: 'agency', admin: 'admin' }
/** CSS classes from the Round 1 styles: .today is blue, .soon is amber. Colours follow CLAUDE.md:
 *  green = up to date, blue = due soon, amber = due today, red = overdue / missed. */
export const statusClass: Record<Person['status'], string> = { up_to_date: 'good', due_soon: 'today', due: 'soon', overdue: 'late' }
export const initials = (name: string) => name.split(' ').map(x => x[0]).slice(0, 2).join('')
export const greeting = (g: { morning: string; afternoon: string; evening: string }) => { const h = new Date().getHours(); return h < 12 ? g.morning : h < 17 ? g.afternoon : g.evening }
export const ALERT_COUNT = 2
export const days = (n: number) => `${n} day${n === 1 ? '' : 's'}`
export function ScanSteps({ at, labels = ['1 · Person', '2 · Photo', '3 · Check'] }: { at: number; labels?: readonly string[] }) { return <div className="step-dots" aria-label={`${at + 1} / ${labels.length}`}>{labels.map((x, i) => <span key={x} className={i <= at ? 'on' : ''}>{x}</span>)}</div> }
export function Kpi({label,value,delta,Icon,color}:{label:string;value:string;delta:string;Icon:typeof Baby;color:string}) { return <Card className="kpi-card"><span className={`kpi-icon ${color}`}><Icon size={18}/></span><span className="kpi-label">{label}</span><strong>{value}</strong><small>{delta}</small></Card> }
